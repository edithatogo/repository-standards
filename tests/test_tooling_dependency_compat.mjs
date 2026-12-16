import assert from 'node:assert/strict';
import { access, mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

// NODE_PATH selects the frozen tooling/renovate-validation installation, as it
// does for test_skill_update_managers.mjs. Resolve through the real callers so
// an unrelated, fixed top-level glob cannot hide an old nested dependency.
const require = createRequire(import.meta.url);
const renovateRequire = createRequire(require.resolve('renovate/package.json'));
const cacacheRequire = createRequire(renovateRequire.resolve('cacache'));
const gaxiosRequire = createRequire(renovateRequire.resolve('gaxios'));
const rimrafRequire = createRequire(gaxiosRequire.resolve('rimraf'));
const cacache = renovateRequire('cacache');
const rimraf = gaxiosRequire('rimraf');

async function fixture(t, name) {
  const root = await mkdtemp(join(tmpdir(), `standards-${name}-`));
  t.after(() => rm(root, { recursive: true, force: true }));
  return root;
}

for (const [name, caller] of [['cacache', cacacheRequire], ['rimraf', rimrafRequire]]) {
  test(`${name}: absolute exclusions survive a literal brace root`, async (t) => {
    const root = join(await fixture(t, 'glob'), 'tree{left,right}');
    await mkdir(join(root, 'protected'), { recursive: true });
    await writeFile(join(root, 'included.txt'), 'include');
    await writeFile(join(root, 'protected', 'excluded.txt'), 'exclude');
    const { glob, globSync } = caller('glob');
    // GHSA-c6wh-w8c3-cv3g and the bundled-build follow-up GHSA-hp5p-9wvv-f553.
    // The absolute ignore is relative to glob's explicit root, not the host '/'.
    for (const windowsPathsNoEscape of [false, true]) {
      const options = {
        cwd: root,
        root,
        ignore: ['/protected/**'],
        windowsPathsNoEscape,
      };
      assert.deepEqual((await glob('**/*.txt', options)).sort(), ['included.txt']);
      assert.deepEqual(globSync('**/*.txt', options).sort(), ['included.txt']);
    }
  });

  test(`${name}: escaped literals cannot become negation or comments`, () => {
    const globRequire = createRequire(caller.resolve('glob'));
    const { escape, minimatch } = globRequire('minimatch');
    // GHSA-c859-jr93-m5j4: neither '!' nor '#' may turn escaped user text into
    // control syntax, and comma braces must remain literal in Windows mode.
    for (const windowsPathsNoEscape of [false, true]) {
      const options = { windowsPathsNoEscape, magicalBraces: true };
      for (const literal of ['!secret.txt', '#notes.md', 'name{left,right}']) {
        const pattern = escape(literal, options);
        assert.equal(minimatch(literal, pattern, options), true);
        assert.equal(minimatch('unrelated.txt', pattern, options), false);
      }
    }
  });
}

test('cacache retains real content, verification and removal behavior', async (t) => {
  const root = await fixture(t, 'cache');
  const cache = join(root, 'cache');
  await cacache.put(cache, 'first', 'one');
  await cacache.put(cache, 'second', 'two');
  assert.equal((await cacache.get(cache, 'first')).data.toString(), 'one');
  const verification = await cacache.verify(cache);
  assert.equal(verification.verifiedContent, 2);
  assert.deepEqual(Object.keys(await cacache.ls(cache)).sort(), ['first', 'second']);
  await cacache.rm.entry(cache, 'first');
  await assert.rejects(cacache.get(cache, 'first'), { code: 'ENOENT' });
  assert.equal((await cacache.get(cache, 'second')).data.toString(), 'two');
  await cacache.rm.all(cache);
  assert.deepEqual(await cacache.ls(cache), {});
  await assert.rejects(cacache.get(cache, 'second'), { code: 'ENOENT' });
});

test('rimraf retains asynchronous and synchronous glob deletion boundaries', async (t) => {
  const root = await fixture(t, 'rimraf');
  await mkdir(join(root, 'nested'));
  await writeFile(join(root, 'keep.txt'), 'preserve');
  await writeFile(join(root, 'remove.tmp'), 'remove');
  await writeFile(join(root, 'nested', 'remove.tmp'), 'remove');
  assert.equal(await rimraf.rimraf('**/*.tmp', { glob: { cwd: root } }), true);
  await assert.rejects(access(join(root, 'remove.tmp')), { code: 'ENOENT' });
  await assert.rejects(access(join(root, 'nested', 'remove.tmp')), { code: 'ENOENT' });
  assert.equal(await readFile(join(root, 'keep.txt'), 'utf8'), 'preserve');
  await writeFile(join(root, 'nested', 'sync.tmp'), 'remove');
  assert.equal(rimraf.rimrafSync('**/*.tmp', { glob: { cwd: root } }), true);
  await assert.rejects(access(join(root, 'nested', 'sync.tmp')), { code: 'ENOENT' });
  assert.equal(await readFile(join(root, 'keep.txt'), 'utf8'), 'preserve');
});
