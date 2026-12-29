import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import { access, mkdir, mkdtemp, readFile, rm, symlink, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, parse } from 'node:path';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';
import { promisify } from 'node:util';

const require = createRequire(new URL('../tooling/renovate-validation/package.json', import.meta.url));
const renovate = dirname(require.resolve('renovate/package.json'));
const mvRequire = createRequire(require.resolve('mv/package.json'));
// Never run adapter-specific negative controls on the old rimraf implementation.
assert.equal(mvRequire('rimraf/package.json').name, '@repository-standards/literal-rimraf');
const removeLiteral = mvRequire('rimraf');
const remove = promisify(removeLiteral);
const native = (name) => import(pathToFileURL(join(renovate, 'dist', name)));
const { init } = await native('logger/index.js');
await init();

async function temporary(t, prefix = 'dependency-security-') {
  const directory = await mkdtemp(join(tmpdir(), prefix));
  t.after(() => rm(directory, { recursive: true, force: true }));
  return directory;
}

test('the replacement is limited to the reviewed literal-only mv caller', async () => {
  assert.equal(require('mv/package.json').version, '2.1.1');
  const source = await readFile(require.resolve('mv'));
  assert.equal(createHash('sha256').update(source).digest('hex'),
    'd318ae0488967769a318ebcfcd3934f793ae391ea51397e9dbfef8e454f7fb5a',
    'Changed mover source needs a fresh call-site review');
  assert.equal(mvRequire('rimraf/package.json').name, '@repository-standards/literal-rimraf');
  assert.equal((source.toString().match(/rimraf\([^\n]+disableGlob: true/g) || []).length, 2);
  const lock = JSON.parse(await readFile(new URL('../tooling/renovate-validation/package-lock.json', import.meta.url)));
  const consumers = Object.entries(lock.packages)
    .filter(([path, pkg]) => path && pkg.dependencies?.rimraf)
    .map(([path]) => path).sort();
  assert.deepEqual(consumers, ['node_modules/mv'],
    'A new consumer needs a separate API review before using this literal-only adapter');
});

test('literal deletion preserves metacharacter siblings and symlink targets', async (t) => {
  const directory = await temporary(t);
  const selected = join(directory, 'log[1]{a,b}*');
  const sibling = join(directory, 'log1a-keep');
  const outside = join(directory, 'outside');
  await mkdir(selected);
  await writeFile(sibling, 'keep');
  await mkdir(outside);
  await writeFile(join(outside, 'keep'), 'external content');
  await symlink(outside, join(selected, 'linked-directory'), process.platform === 'win32' ? 'junction' : 'dir');
  await remove(selected, { disableGlob: true });
  await assert.rejects(access(selected), { code: 'ENOENT' });
  assert.equal(await readFile(sibling, 'utf8'), 'keep');
  assert.equal(await readFile(join(outside, 'keep'), 'utf8'), 'external content');
  await remove(selected, { disableGlob: true });
});

test('unsupported deletion modes and roots fail without deleting their target', async (t) => {
  const directory = await temporary(t);
  const selected = join(directory, 'keep');
  await writeFile(selected, 'keep');
  for (const options of [{}, { disableGlob: false }, { disableGlob: true, glob: true }]) {
    await assert.rejects(remove(selected, options), /literal path/);
    assert.equal(await readFile(selected, 'utf8'), 'keep');
  }
  await assert.rejects(remove(parse(directory).root, { disableGlob: true }), /filesystem root/);
  assert.throws(() => removeLiteral(selected, { disableGlob: true }), /callback API/);
});

test('actual mv cross-device directory fallback exercises both literal deletions', async (t) => {
  const directory = await temporary(t);
  const source = join(directory, 'source[1]');
  const target = join(directory, 'target{literal}');
  const sibling = join(directory, 'source1');
  await mkdir(source);
  await mkdir(join(source, 'nested'));
  await writeFile(join(source, 'nested', 'payload'), 'moved');
  await writeFile(sibling, 'keep');
  const originalRename = fs.rename;
  fs.rename = function rename(from, to, callback) {
    if (from === source) {
      queueMicrotask(() => callback(Object.assign(new Error('test cross-device boundary'), { code: 'EXDEV' })));
      return;
    }
    return originalRename(from, to, callback);
  };
  try {
    await promisify(require('mv'))(source, target);
  } finally {
    fs.rename = originalRename;
  }
  assert.equal(await readFile(join(target, 'nested', 'payload'), 'utf8'), 'moved');
  assert.equal(await readFile(sibling, 'utf8'), 'keep');
  await assert.rejects(access(source), { code: 'ENOENT' });
});

test('Renovate file-cache writes, expiry, removal and integrity collection remain functional', async (t) => {
  const directory = await temporary(t, 'renovate-cache-{literal}-');
  const { PackageCacheFile } = await native('util/cache/package/impl/file.js');
  const cache = PackageCacheFile.create(directory);
  await cache.writeRaw('npm', 'kept', Buffer.from('verified content'), 3600);
  await cache.writeRaw('npm', 'expired', Buffer.from('expired content'), -60);
  await cache.writeRaw('npm', 'removed', Buffer.from('remove me'), 3600);
  assert.equal((await cache.readRaw('npm', 'kept')).toString(), 'verified content');
  assert.equal(await cache.readRaw('npm', 'expired'), undefined);
  await cache.rm('npm', 'removed');
  assert.equal(await cache.readRaw('npm', 'removed'), undefined);
  await cache.destroy();
  const entries = await require('cacache').ls(cache.cacheFileName);
  assert.deepEqual(Object.keys(entries), ['npm-kept']);
  assert.equal((await cache.readRaw('npm', 'kept')).toString(), 'verified content');
});

test('cache glob honors absolute ignores in a directory containing braces', async (t) => {
  const directory = await temporary(t, 'glob-{a,b}-');
  await mkdir(join(directory, 'hidden'));
  await writeFile(join(directory, 'hidden', 'secret'), 'hidden');
  await writeFile(join(directory, 'visible'), 'visible');
  const cacheRequire = createRequire(require.resolve('cacache/package.json'));
  const { glob } = cacheRequire('glob');
  const found = await glob('**/*', {
    cwd: directory, root: directory, nodir: true, ignore: ['/hidden/**'],
  });
  assert.deepEqual(found, ['visible']);
});

test('metadata client retains JSON response and HTTP failure behavior', async () => {
  const metadataRequire = createRequire(require.resolve('gcp-metadata/package.json'));
  const authRequire = createRequire(require.resolve('google-auth-library/package.json'));
  const authMetadataRequire = createRequire(authRequire.resolve('gcp-metadata/package.json'));
  assert.equal(require('gcp-metadata/package.json').version, '9.3.0');
  assert.equal(authRequire('gcp-metadata/package.json').version, '9.3.0');
  assert.equal(require.resolve('gcp-metadata'), authRequire.resolve('gcp-metadata'),
    'Both maintained consumers must resolve the reviewed metadata implementation');
  assert.equal(metadataRequire.resolve('gaxios'), authMetadataRequire.resolve('gaxios'));
  const lock = JSON.parse(await readFile(new URL('../tooling/renovate-validation/package-lock.json', import.meta.url)));
  const metadataVersions = Object.entries(lock.packages)
    .filter(([path]) => /(?:^|\/)node_modules\/gcp-metadata$/.test(path))
    .map(([, pkg]) => pkg.version);
  const clientVersions = Object.entries(lock.packages)
    .filter(([path]) => /(?:^|\/)node_modules\/gaxios$/.test(path))
    .map(([, pkg]) => pkg.version);
  assert.deepEqual(metadataVersions, ['9.3.0'], 'The retired metadata 8 path must not remain installed');
  assert.deepEqual(clientVersions, ['8.4.0'], 'The retired gaxios 7 path must not remain installed');
  for (const selectedRequire of [metadataRequire, authMetadataRequire]) {
    const manifest = JSON.parse(await readFile(join(dirname(selectedRequire.resolve('gaxios')), '../../../package.json')));
    assert.equal(manifest.version, '8.4.0', 'Preserve the maintained client for both callers');
    const { Gaxios } = selectedRequire('gaxios');
    let requests = 0;
    const client = new Gaxios({
      fetchImplementation: async (url, options) => {
        requests += 1;
        assert.equal(options.method, 'GET');
        return new Response(JSON.stringify({ project: 'qualification-fixture' }), {
          status: url.pathname === '/missing' ? 404 : 200,
          headers: { 'content-type': 'application/json' },
        });
      },
    });
    const response = await client.request({ url: 'https://metadata.invalid/project', method: 'GET', responseType: 'json', retry: false });
    assert.deepEqual(response.data, { project: 'qualification-fixture' });
    await assert.rejects(client.request({ url: 'https://metadata.invalid/missing', method: 'GET', retry: false }),
      (error) => error.response.status === 404);
    assert.equal(requests, 2);
  }
});
