import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

// Exercise the actual managers, including their replacement verification.
// NODE_PATH selects CI's locked tooling/renovate-validation installation.
const require = createRequire(import.meta.url);
const renovate = dirname(require.resolve('renovate/package.json'));
const native = (path) => import(pathToFileURL(join(renovate, 'dist', path)));
const { init } = await native('logger/index.js');
await init();
const { extractPackageFile: extractRelease } = await native('modules/manager/custom/regex/index.js');
const { extractPackageFile: extractApm } = await native('modules/manager/apm/extract.js');
const { extractPackageFile: extractRenovateConfig } = await native('modules/manager/renovate-config/extract.js');
const { getConfig } = await native('config/defaults.js');
const { getManagerConfig, mergeChildConfig } = await native('config/index.js');
const { resolveConfigPresets } = await native('config/presets/index.js');
const { getMatchingFiles } = await native('workers/repository/extract/file-match.js');
const { getManagerPackageFiles } = await native('workers/repository/extract/manager-files.js');
const { applyPackageRules } = await native('util/package-rules/index.js');
const { doAutoReplace } = await native('workers/repository/update/branch/auto-replace.js');
const { GlobalConfig } = await native('config/global.js');
const { regexEngineStatus } = await native('util/regex.js');
const config = JSON.parse(await readFile(new URL('../renovate.json', import.meta.url), 'utf8'));
const lockText = await readFile(new URL('../tooling/conductor-lock.json', import.meta.url), 'utf8');
const apmText = await readFile(new URL('../tooling/agent-skills-apm/apm.yml', import.meta.url), 'utf8');
const cliInputPath = 'tooling/agent-skills-apm/requirements.in';
const cliLockPath = 'tooling/agent-skills-apm/requirements.txt';
const localAgentLock = 'tooling/local-agent/requirements.txt';
const localAgentInput = 'tooling/local-agent/requirements.in';
// Model the inherited shared grouping contract before the receiver's rules.
// This caught the live regrouping/closure of the first native APM PR (#625).
const sharedNonMajorGroup = {
  matchUpdateTypes: ['minor', 'patch', 'pin', 'digest'],
  groupName: 'all non-major dependencies',
  groupSlug: 'all-non-major',
};

async function cliDeclarations() {
  const localDir = fileURLToPath(new URL('../', import.meta.url));
  const trackedFiles = execFileSync('git', ['ls-files', '-z'], { cwd: localDir, encoding: 'utf8' })
    .split('\0').filter(Boolean);
  // The shared preset extends config:recommended without changing Python file
  // discovery. Resolve that native baseline locally so this test needs no API.
  const { config: recommended } = await resolveConfigPresets({ extends: ['config:recommended'] });
  const baseline = mergeChildConfig(getConfig(), recommended);
  const resolved = mergeChildConfig(baseline, config);
  const compileConfig = getManagerConfig(resolved, 'pip-compile');
  const requirementsConfig = getManagerConfig(resolved, 'pip_requirements');
  assert.deepEqual(getMatchingFiles(getManagerConfig(baseline, 'pip-compile'), trackedFiles), [],
    'Native pip-compile needs an explicit file pattern');
  const matchedFiles = getMatchingFiles(compileConfig, trackedFiles);
  assert.deepEqual(matchedFiles, [cliLockPath, localAgentLock]);
  const direct = getMatchingFiles(requirementsConfig, trackedFiles);
  for (const lock of matchedFiles) assert.ok(!direct.includes(lock), 'One writer per generated lock');
  // Manager ignorePaths replaces, rather than extends, the inherited list.
  assert.deepEqual(requirementsConfig.ignorePaths, [...recommended.ignorePaths, cliLockPath, localAgentLock]);
  const probeFiles = [
    cliLockPath, `${cliLockPath}.bak`, cliInputPath,
    'other/requirements.txt', 'requirements.txt', 'tests/requirements.txt',
    'vendor/requirements.txt', 'node_modules/example/requirements.txt',
  ];
  assert.deepEqual(getMatchingFiles(compileConfig, probeFiles), [cliLockPath]);
  assert.deepEqual(getMatchingFiles(requirementsConfig, probeFiles),
    ['other/requirements.txt', 'requirements.txt']);
  GlobalConfig.set({ localDir });
  try {
    const files = await getManagerPackageFiles({ ...compileConfig, fileList: matchedFiles });
    assert.equal(files?.length, 2, 'Renovate must recognize both uv compile headers');
    const agent = files.find((file) => file.packageFile === localAgentInput);
    assert.deepEqual(agent?.lockFiles, [localAgentLock]);
    const inputs = agent.deps.filter((d) => d.depType !== 'indirect');
    assert.deepEqual(inputs.map((d) => d.depName).sort(), ['mini-swe-agent', 'pyyaml']);
    assert.ok(inputs.every((d) => d.skipReason === undefined));
    assert.ok(agent.deps.some((d) => d.depType === 'indirect' && d.depName === 'litellm'));
    const pilot = files.find((file) => file.packageFile === cliInputPath);
    assert.deepEqual(pilot?.lockFiles, [cliLockPath]);
    const cli = pilot.deps.find((item) => item.depName === 'apm-cli');
    assert.equal(cli?.enabled, undefined, 'The CLI must be a direct input dependency');
    assert.equal(cli?.skipReason, undefined);
    const constraint = extractRenovateConfig(JSON.stringify(config), 'renovate.json')
      .deps.find((item) => item.depName === 'apm' && item.depType === 'tool-constraint');
    assert.equal(constraint?.packageName, 'microsoft/apm');
    assert.equal(constraint?.skipReason, undefined);
    assert.equal(cli.currentVersion, constraint.currentValue);
    return [
      { ...cli, manager: 'pip-compile', packageFile: cliInputPath },
      { ...constraint, manager: 'renovate-config', packageFile: 'renovate.json' },
    ];
  } finally {
    GlobalConfig.reset();
  }
}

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

test('native submodule discovery uses the root manifest and preserves source ownership', async () => {
  const localDir = fileURLToPath(new URL('../', import.meta.url));
  const trackedFiles = execFileSync('git', ['ls-files', '-z'], { cwd: localDir, encoding: 'utf8' })
    .split('\0').filter(Boolean);
  const donorPath = 'publishing/arxiv/.gitmodules';
  const donorBytes = await readFile(join(localDir, donorPath));
  const donorSource = JSON.parse(await readFile(join(localDir, 'publishing/arxiv/source-manifest.json'), 'utf8'));
  const donorEntry = donorSource.entries.find((entry) => entry.path === '.gitmodules');
  assert.ok(trackedFiles.includes(donorPath), 'Retain the imported donor manifest as provenance');
  assert.equal(donorEntry?.type, 'blob');
  assert.equal(execFileSync('git', ['hash-object', '--stdin'], {
    cwd: localDir, input: donorBytes, encoding: 'utf8',
  }).trim(), donorEntry.sha, 'The donor manifest must retain its admitted source bytes');

  const { config: recommended } = await resolveConfigPresets({ extends: ['config:recommended'] });
  // The shared preset enables this native manager. Its root manifest owns the
  // gitlinks; the copied donor manifest is not a separate Git repository.
  const baseline = mergeChildConfig(mergeChildConfig(getConfig(), recommended), {
    'git-submodules': { enabled: true },
  });
  const inherited = getManagerConfig(baseline, 'git-submodules');
  const manager = getManagerConfig(mergeChildConfig(baseline, config), 'git-submodules');
  assert.deepEqual(manager.ignorePaths, inherited.ignorePaths,
    'Scoping the manifest must preserve inherited directory exclusions');
  assert.equal(manager.enabled, true, 'Keep native submodule discovery enabled');
  const matchedFiles = getMatchingFiles(manager, trackedFiles);
  assert.deepEqual(matchedFiles, ['.gitmodules'], 'Discover only the authoritative root manifest');
  assert.deepEqual(getMatchingFiles(manager, [
    '.gitmodules', donorPath, 'other/.gitmodules', '.gitmodules.bak',
    'node_modules/example/.gitmodules', 'vendor/example/.gitmodules',
  ]), ['.gitmodules']);

  const gitlinks = new Map(execFileSync('git', ['ls-files', '--stage', '-z'], {
    cwd: localDir, encoding: 'utf8',
  }).split('\0').filter((entry) => entry.startsWith('160000 ')).map((entry) => {
    const separator = entry.indexOf('\t');
    return [entry.slice(separator + 1), entry.slice(0, separator).split(' ')[1]];
  }));
  const conductor = JSON.parse(lockText);
  assert.equal(gitlinks.get(conductor.path), conductor.commit);
  for (const source of ['sourceright', 'authentext']) {
    assert.ok(gitlinks.has('publishing/arxiv/.repo-tools/' + source));
  }
  GlobalConfig.set({ localDir });
  try {
    const files = await getManagerPackageFiles({ ...manager, fileList: matchedFiles });
    assert.equal(files?.length, 1);
    assert.equal(files[0].packageFile, '.gitmodules');
    assert.equal(files[0].datasource, 'git-refs');
    assert.deepEqual(new Map(files[0].deps.map((dependency) => [dependency.depName, dependency.currentDigest])),
      gitlinks, 'Retain every actual root gitlink at its current immutable pin');
    for (const dependency of files[0].deps) {
      assert.equal(dependency.skipReason, undefined);
      const result = await applyPackageRules({
        ...manager, ...dependency, packageFile: '.gitmodules', updateType: 'digest',
      });
      if (dependency.depName === conductor.path) {
        assert.equal(result.enabled, false, 'Conductor updates remain owned by its stable-release lock');
        assert.equal(result.automerge, false);
        assert.equal(result.platformAutomerge, false);
      } else {
        assert.equal(result.enabled, true, 'Publication submodule updates must remain eligible');
      }
    }
  } finally {
    GlobalConfig.reset();
  }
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

test('local npm distribution retains native upstream release discovery with a qualification hold', async () => {
  const manager = config.customManagers.find((item) => item.depNameTemplate === 'npm');
  assert.ok(manager, 'A local distribution must retain upstream npm release discovery');
  const packageFile = 'tooling/npm-cli/upstream-release.json';
  assert.deepEqual(getMatchingFiles(manager, [packageFile, 'other/upstream-release.json',
    'tooling/npm-cli/backport-manifest.json', `${packageFile}.bak`]), [packageFile]);
  const content = await readFile(new URL('../tooling/npm-cli/upstream-release.json', import.meta.url), 'utf8');
  const nativeConfig = mergeChildConfig(getManagerConfig(mergeChildConfig(getConfig(), config), 'regex'), manager);
  GlobalConfig.set({ localDir: fileURLToPath(new URL('../', import.meta.url)) });
  let extracted;
  try {
    const files = await getManagerPackageFiles({ ...nativeConfig, fileList: [packageFile] });
    assert.equal(files.length, 1);
    extracted = files[0];
  } finally {
    GlobalConfig.reset();
  }
  assert.equal(extracted.deps.length, 1);
  const dependency = extracted.deps[0];
  assert.equal(dependency.depName, 'npm');
  assert.equal(dependency.datasource, 'npm');
  assert.equal(dependency.currentValue, JSON.parse(content).npm);
  assert.equal(dependency.skipReason, undefined);
  const changed = await replace({ ...manager, ...extracted, ...dependency,
    manager: 'regex', packageFile, depIndex: 0, newValue: '99.0.0' }, content);
  assert.deepEqual(JSON.parse(changed), { ...JSON.parse(content), npm: '99.0.0' });
  const held = await applyPackageRules({ ...dependency, manager: 'regex', packageFile,
    packageRules: config.packageRules, automerge: true, platformAutomerge: true });
  assert.equal(held.automerge, false);
  assert.equal(held.platformAutomerge, false);
  for (const packageFile of ['tooling/npm-cli/package.json', 'tooling/npm-cli/build-tools/package.json',
    'tooling/renovate-validation/package.json']) {
    const result = await applyPackageRules({ manager: 'npm', packageFile,
      depName: 'esbuild', packageName: 'esbuild', packageRules: config.packageRules,
      automerge: true, platformAutomerge: true });
    assert.equal(result.automerge, false);
    assert.equal(result.platformAutomerge, false);
  }
  for (const unrelated of [{ ...dependency, manager: 'npm', packageFile },
    { ...dependency, manager: 'regex', packageFile: 'other/upstream-release.json' }]) {
    const result = await applyPackageRules({ ...unrelated, packageRules: config.packageRules,
      automerge: true, platformAutomerge: true });
    assert.equal(result.automerge, true);
    assert.equal(result.platformAutomerge, true);
  }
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

test('native CLI and tool-constraint discovery shares one qualified update group', async () => {
  for (const dependency of await cliDeclarations()) {
    const result = await applyPackageRules({
      ...dependency, packageRules: config.packageRules,
      automerge: true, platformAutomerge: true,
    });
    assert.equal(result.groupName, 'apm-cli');
    assert.equal(result.minimumGroupSize, 2);
    assert.equal(result.automerge, false);
    assert.equal(result.platformAutomerge, false);
  }
  const unrelated = [
    { depName: 'apm-cli', packageName: 'apm-cli', manager: 'pip-compile', packageFile: 'requirements.in' },
    { depName: 'apm-cli', packageName: 'apm-cli', manager: 'pip_requirements', packageFile: cliLockPath },
    { depName: 'apm-cli', packageName: 'apm-cli', manager: 'pip-compile', packageFile: cliLockPath },
    { depName: 'requests', packageName: 'requests', manager: 'pip-compile', packageFile: cliInputPath },
    { depName: 'apm', packageName: 'apm', manager: 'pip-compile', packageFile: cliInputPath },
    { depName: 'apm', packageName: 'microsoft/apm', depType: 'tool-constraint', manager: 'renovate-config', packageFile: 'other/renovate.json' },
    ...extractApm(apmText).deps.map((item) => ({ ...item, manager: 'apm', packageFile: 'tooling/agent-skills-apm/apm.yml' })),
  ];
  for (const dependency of unrelated) {
    const result = await applyPackageRules({ ...dependency, packageRules: config.packageRules });
    assert.equal(result.groupName ?? null, null, `Unexpected CLI grouping: ${dependency.depName} in ${dependency.packageFile}`);
  }
});

test('inherited non-major grouping keeps native skill source proposals separate', async () => {
  const { packageRules } = mergeChildConfig({ packageRules: [sharedNonMajorGroup] }, config);
  const apmSources = extractApm(apmText).deps.map((item) => ({
    ...item, manager: 'apm', packageFile: 'tooling/agent-skills-apm/apm.yml', updateType: 'digest',
  }));
  const releaseManager = config.customManagers.find((item) => item.depNameTemplate === 'gemini-cli-extensions/conductor');
  const releaseConfig = mergeChildConfig(getManagerConfig(mergeChildConfig(getConfig(), config), 'regex'), releaseManager);
  GlobalConfig.set({ localDir: fileURLToPath(new URL('../', import.meta.url)) });
  let release;
  try {
    const files = await getManagerPackageFiles({ ...releaseConfig, fileList: ['tooling/conductor-lock.json'] });
    assert.equal(files?.length, 1);
    assert.equal(files[0].deps.length, 1);
    release = files[0].deps[0];
  } finally {
    GlobalConfig.reset();
  }
  const sources = [
    ...apmSources,
    ...['minor', 'patch'].map((updateType) => ({
      ...release, manager: 'regex', packageFile: 'tooling/conductor-lock.json', updateType,
    })),
  ];
  for (const dependency of sources) {
    const result = await applyPackageRules({
      ...dependency, packageRules, automerge: true, platformAutomerge: true,
    });
    assert.equal(result.groupName ?? null, null, `Unexpected source group: ${dependency.depName}`);
    assert.equal(result.groupSlug ?? null, null, `Unexpected source branch group: ${dependency.depName}`);
    assert.equal(result.automerge, false);
    assert.equal(result.platformAutomerge, false);
  }
  const ordinary = await applyPackageRules({
    manager: 'npm', depName: 'ordinary-dependency', packageName: 'ordinary-dependency',
    packageFile: 'other/package.json', updateType: 'patch', packageRules,
    automerge: true, platformAutomerge: true,
  });
  assert.equal(ordinary.groupName, sharedNonMajorGroup.groupName);
  assert.equal(ordinary.groupSlug, sharedNonMajorGroup.groupSlug);
  assert.equal(ordinary.automerge, true);
  assert.equal(ordinary.platformAutomerge, true);
});

test('inherited non-major grouping preserves the native CLI pair and its branch', async () => {
  const { packageRules } = mergeChildConfig({ packageRules: [sharedNonMajorGroup] }, config);
  for (const dependency of await cliDeclarations()) {
    for (const updateType of ['minor', 'patch']) {
      const result = await applyPackageRules({
        ...dependency, updateType, packageRules,
        automerge: true, platformAutomerge: true,
      });
      assert.equal(result.groupName, 'apm-cli');
      assert.equal(result.groupSlug, 'apm-cli');
      assert.equal(result.minimumGroupSize, 2);
      assert.equal(result.automerge, false);
      assert.equal(result.platformAutomerge, false);
    }
  }
});
