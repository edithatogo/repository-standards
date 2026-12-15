import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';

// Exercise the actual managers, including their replacement verification.
// CI selects Renovate 45.38.0; NODE_PATH can select the same local installation.
const require = createRequire(import.meta.url);
const renovate = dirname(require.resolve('renovate/package.json'));
const native = (path) => import(pathToFileURL(join(renovate, 'dist', path)));
const { init } = await native('logger/index.js');
await init();
const { extractPackageFile: extractRelease } = await native('modules/manager/custom/regex/index.js');
const { extractPackageFile: extractApm } = await native('modules/manager/apm/extract.js');
const { doAutoReplace } = await native('workers/repository/update/branch/auto-replace.js');
const { GlobalConfig } = await native('config/global.js');
const { regexEngineStatus } = await native('util/regex.js');
const config = JSON.parse(await readFile(new URL('../renovate.json', import.meta.url), 'utf8'));
const lockText = await readFile(new URL('../tooling/conductor-lock.json', import.meta.url), 'utf8');
const apmText = await readFile(new URL('../tooling/agent-skills-apm/apm.yml', import.meta.url), 'utf8');

async function replace(upgrade, content) {
  const scratch = await mkdtemp(join(tmpdir(), 'skill-manager-'));
  GlobalConfig.set({ localDir: scratch });
  try {
    return await doAutoReplace(upgrade, content, false);
  } finally {
    GlobalConfig.reset();
    await rm(scratch, { recursive: true, force: true });
  }
}

test('Conductor discovery and replacement change only the desired stable release', async () => {
  assert.equal(regexEngineStatus.type, 'available', 'Install Renovate with native RE2');
  const manager = config.customManagers.find((item) => item.depNameTemplate === 'gemini-cli-extensions/conductor');
  const packageFile = 'tooling/conductor-lock.json';
  const extracted = extractRelease(lockText, packageFile, manager);
  assert.equal(extracted.deps.length, 1);
  const dependency = extracted.deps[0];
  const original = JSON.parse(lockText);
  assert.equal(dependency.currentValue, original.version);
  assert.equal(dependency.datasource, 'github-releases');
  assert.equal(dependency.skipReason, undefined);
  assert.equal(new RegExp(dependency.extractVersion).exec('conductor-v0.5.0')?.groups.version, '0.5.0');
  assert.equal(new RegExp(dependency.extractVersion).test('conductor-v0.5.0-rc.1'), false);
  const changed = await replace({
    ...manager, ...extracted, ...dependency,
    manager: 'regex', packageFile, depIndex: 0, newValue: '99.0.0',
  }, lockText);
  assert.deepEqual(JSON.parse(changed), { ...original, release: 'conductor-v99.0.0' });
});

test('native APM discovery follows both branches with immutable commit digests', () => {
  const extracted = extractApm(apmText);
  assert.equal(extracted.deps.length, 2);
  const names = new Set();
  for (const dependency of extracted.deps) {
    names.add(dependency.depName);
    assert.equal(dependency.datasource, 'github-digest');
    assert.equal(dependency.versioning, 'exact');
    assert.equal(dependency.currentValue, 'main');
    assert.match(dependency.currentDigest, /^[0-9a-f]{40}$/);
    assert.equal(dependency.skipReason, undefined);
  }
  assert.deepEqual(names, new Set(['edithatogo/authentext', 'DietrichGebert/ponytail/skills/ponytail']));
});

test('native APM replacement keeps the branch comment, package subpath and other dependency', async () => {
  const extracted = extractApm(apmText);
  const depIndex = extracted.deps.findIndex((item) => item.depName === 'DietrichGebert/ponytail/skills/ponytail');
  const dependency = extracted.deps[depIndex];
  const newDigest = '1234567890abcdef1234567890abcdef12345678';
  const changed = await replace({
    ...dependency, manager: 'apm', packageFile: 'tooling/agent-skills-apm/apm.yml',
    depIndex, newValue: 'main', newDigest,
  }, apmText);
  assert.equal(changed, apmText.replace(dependency.currentDigest, newDigest));
  assert.equal(extractApm(changed).deps[depIndex].currentDigest, newDigest);
});
