import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdtemp, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, relative } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

const require = createRequire(import.meta.url);
const root = fileURLToPath(new URL('../', import.meta.url));
const adapter = join(root, 'tooling/renovate-validation/compat/yarn-parser');
const provenance = JSON.parse(await readFile(join(adapter, 'UPSTREAM.json'), 'utf8'));
const renovate = dirname(require.resolve('renovate/package.json'));
const consumer = provenance.consumer;
const caller = join(renovate, consumer.caller);
const callerRequire = createRequire(pathToFileURL(caller));
const resolvedParser = callerRequire.resolve('@yarnpkg/core');
const installed = await import(pathToFileURL(resolvedParser));
const native = (path) => import(pathToFileURL(join(renovate, 'dist', path)));
const { init } = await native('logger/index.js');
await init();
const { GlobalConfig } = await native('config/global.js');
const { getYarnLock, getZeroInstallPaths } = await native('modules/manager/npm/extract/yarn.js');

const sha256 = (value) => createHash('sha256').update(value).digest('hex');

function observation(fn, args) {
  try {
    const value = fn(...args);
    return value === undefined
      ? { kind: 'undefined' }
      : { kind: 'return', value: JSON.parse(JSON.stringify(value)) };
  } catch (error) {
    return { kind: 'throw', name: error.name, message: error.message };
  }
}

async function runtimeImporters(directory) {
  const result = [];
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const path = join(directory, entry.name);
    if (entry.isDirectory()) {
      result.push(...await runtimeImporters(path));
    } else if (entry.isFile() && /\.(?:js|mjs|cjs)$/.test(entry.name)) {
      if ((await readFile(path, 'utf8')).includes('@yarnpkg/core')) {
        result.push(relative(renovate, path).replaceAll('\\', '/'));
      }
    }
  }
  return result.sort();
}

async function withLock(content, callback) {
  const scratch = await mkdtemp(join(tmpdir(), 'renovate-yarn-parser-'));
  GlobalConfig.set({ localDir: scratch });
  try {
    await writeFile(join(scratch, 'yarn.lock'), content);
    return await callback('yarn.lock');
  } finally {
    GlobalConfig.reset();
    await rm(scratch, { recursive: true, force: true });
  }
}

function lockEntries(entries) {
  return entries.map(([key, version]) =>
    `${JSON.stringify(key)}:\n  version: ${JSON.stringify(version)}\n`).join('\n');
}

test('Renovate resolves the private parser package with no archive dependencies', async () => {
  assert.equal(sha256(await readFile(resolvedParser)), sha256(await readFile(join(adapter, 'index.js'))),
    'Install the scoped private parser override before qualifying this dependency boundary');
  const manifest = JSON.parse(await readFile(join(dirname(resolvedParser), 'package.json'), 'utf8'));
  assert.equal(manifest.name, '@repository-standards/renovate-yarn-parser');
  assert.equal(manifest.version, '0.1.0');
  assert.equal(manifest.private, true);
  assert.equal(manifest.license, 'BSD-2-Clause');
  for (const field of ['dependencies', 'optionalDependencies', 'peerDependencies', 'scripts']) {
    assert.deepEqual(manifest[field] ?? {}, {}, `The pure parser must not acquire ${field}`);
  }
  assert.deepEqual(Object.keys(installed).sort(), ['miscUtils', 'structUtils']);
  assert.deepEqual(Object.keys(installed.structUtils).sort(), ['parseDescriptor', 'parseRange']);
  assert.deepEqual(Object.keys(installed.miscUtils), ['tryParseOptionalBoolean']);
  assert.equal(Object.isFrozen(installed.structUtils), true);
  assert.equal(Object.isFrozen(installed.miscUtils), true);
});

test('a changed Renovate release or Yarn call surface requires a fresh review', async () => {
  const manifest = JSON.parse(await readFile(join(renovate, 'package.json'), 'utf8'));
  assert.equal(manifest.version, consumer.version, 'Review the new Renovate version before changing this contract');
  assert.equal(manifest.dependencies['@yarnpkg/core'], consumer.upstream_requirement);
  assert.equal(sha256(await readFile(caller)), consumer.caller_sha256,
    'Review changed native caller bytes before admitting the parser replacement');
  assert.deepEqual(await runtimeImporters(join(renovate, 'dist')), consumer.all_runtime_importers);
});

test('the installed parsers preserve all captured Yarn 4.9.3 results and rejections', async () => {
  const bytes = await readFile(join(adapter, provenance.golden_results.file));
  assert.equal(sha256(bytes), provenance.golden_results.sha256);
  const fixture = JSON.parse(bytes);
  assert.equal(fixture.upstream, '@yarnpkg/core@4.9.3');
  assert.equal(fixture.cases.length, provenance.golden_results.cases);
  for (const example of fixture.cases) {
    const [namespace, name] = example.api.split('.');
    assert.deepEqual(observation(installed[namespace][name], example.args), example.expected,
      `${example.api}(${JSON.stringify(example.args)})`);
  }
  // Query-string results must retain Yarn's null-prototype records, not only
  // their JSON values. Untrusted parameter names cannot become prototypes.
  const parsed = installed.structUtils.parseRange('x#a=1&__proto__=value::b=2', { parseSelector: true });
  assert.equal(Object.getPrototypeOf(parsed.selector), null);
  assert.equal(Object.getPrototypeOf(parsed.params), null);
  assert.equal(parsed.selector.__proto__, 'value');
});

test('the actual npm manager reads scoped, alias, patch, workspace and Git descriptors', async () => {
  const text = '__metadata:\n  version: 8\n  cacheKey: 10c0\n\n' + lockEntries([
    ['@unit/core@npm:^1.0.0, @unit/core@npm:~1.1.0', '1.1.2'],
    ['alias@npm:actual@^2.0.0', '2.1.0'],
    ['files@patch:files@npm%3A3.0.0#builtin<compat/files>::version=3.0.0&hash=abc', '3.0.0'],
    ['local@workspace:packages/local', '0.0.0-use.local'],
    ['archive@https://example.invalid/archive.tgz#commit123::hash=abc', '4.0.0'],
    ['ssh@git@example.invalid:a/repo.git#tag=v1', '5.0.0'],
    ['encoded@npm:%5E1.2.0', '1.2.3'],
    ['bound@npm:version::first=1::second=2', '6.0.0'],
    ['plain', '7.0.0'],
    ['multi@source#a#b', '8.0.0'],
  ]);
  const result = await withLock(text, getYarnLock);
  assert.deepEqual(result, {
    isYarn1: false,
    lockfileVersion: 10,
    lockedVersions: {
      '@unit/core@^1.0.0': '1.1.2',
      '@unit/core@~1.1.0': '1.1.2',
      'alias@actual@^2.0.0': '2.1.0',
      'files@builtin<compat/files>': '3.0.0',
      'local@packages/local': '0.0.0-use.local',
      'archive@commit123': '4.0.0',
      'ssh@tag=v1': '5.0.0',
      'encoded@^1.2.0': '1.2.3',
      'bound@version': '6.0.0',
      'plain@unknown': '7.0.0',
      'multi@a#b': '8.0.0',
    },
  });
});

test('the actual npm manager preserves invalid-descriptor and malformed-lock handling', async () => {
  const text = lockEntries([
    ['@@scope/pkg@^1.0.0', '1.0.0'],
    ['bad@unknown', '2.0.0'],
    ['invalid/name@^1.0.0', '3.0.0'],
    ['uri@npm:%E0%A4%A', '4.0.0'],
    ['newline@source#a\nb', '5.0.0'],
    ['good@^1.0.0', '1.0.1'],
  ]);
  assert.deepEqual(await withLock(text, getYarnLock), {
    isYarn1: true,
    lockfileVersion: undefined,
    lockedVersions: { 'good@^1.0.0': '1.0.1' },
  });
  assert.deepEqual(await withLock('"unclosed\n', getYarnLock), {
    isYarn1: true,
    lockedVersions: {},
  });
});

test('the actual npm manager preserves optional boolean and custom zero-install paths', () => {
  const base = ['./.yarn/cache/', '.pnp.cjs', '.pnp.js', '.pnp.loader.mjs'];
  for (const value of ['false', '0', '"false"', '"0"']) {
    assert.deepEqual(getZeroInstallPaths(`pnpEnableInlining: ${value}`), [...base, './.pnp.data.json']);
  }
  for (const value of ['true', '1', 'no', 'FALSE', 'null']) {
    assert.deepEqual(getZeroInstallPaths(`pnpEnableInlining: ${value}`), base);
  }
  assert.deepEqual(getZeroInstallPaths('cacheFolder: cache/custom\npnpEnableInlining: false\npnpDataPath: custom/pnp.json'),
    ['cache/custom/', '.pnp.cjs', '.pnp.js', '.pnp.loader.mjs', 'custom/pnp.json']);
  assert.deepEqual(getZeroInstallPaths('enableTelemetry: false'), base);
});
