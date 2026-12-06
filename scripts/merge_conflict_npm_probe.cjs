/* Fixed synthetic npm fixture. No consumer-controlled command or network. */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const os = require('node:os');
const net = require('node:net');
const { spawnSync } = require('node:child_process');

const FILES = ['after.json', 'before.json', 'fixture-alpha-1.0.0.tgz', 'fixture-alpha-2.0.0.tgz', 'verify.cjs'];
const digest = (raw, algo = 'sha256') => crypto.createHash(algo).update(raw).digest('hex');
const oid = (kind, raw) => digest(Buffer.concat([Buffer.from(`${kind} ${raw.length}\0`), raw]), 'sha1');
const requireThat = (condition) => { if (!condition) throw new Error('fixture_refused'); };
const sameKeys = (object, keys) => object && typeof object === 'object' && !Array.isArray(object) &&
    JSON.stringify(Object.keys(object).sort()) === JSON.stringify([...keys].sort());

function readSnapshot(root) {
    const manifestRaw = fs.readFileSync(path.join(root, 'inputs.json'));
    requireThat(manifestRaw.length <= 8192);
    const manifest = JSON.parse(manifestRaw.toString('utf8'));
    requireThat(sameKeys(manifest, ['schema_version', 'tree_sha', 'files', 'check_source_sha256']) &&
        manifest.schema_version === 1 && sameKeys(manifest.files, FILES));
    requireThat(JSON.stringify(fs.readdirSync(root).sort()) === JSON.stringify([...FILES, 'inputs.json'].sort()));
    const contents = {}, tree = [];
    for (const name of FILES) {
        const file = path.join(root, name), meta = manifest.files[name];
        requireThat(fs.lstatSync(file).isFile() && sameKeys(meta, ['blob', 'bytes', 'sha256']));
        const raw = fs.readFileSync(file);
        requireThat(raw.length <= 4096 && meta.bytes === raw.length && meta.blob === oid('blob', raw) && meta.sha256 === digest(raw));
        contents[name] = raw;
        tree.push(Buffer.from(`100644 ${name}\0`), Buffer.from(meta.blob, 'hex'));
    }
    requireThat(manifest.tree_sha === oid('tree', Buffer.concat(tree)) &&
        manifest.check_source_sha256 === digest(fs.readFileSync(__filename)));
    return {contents, tree_sha: manifest.tree_sha, manifest_sha256: digest(manifestRaw),
        check_source_sha256: manifest.check_source_sha256};
}

function runFixture(contents, scratch) {
    requireThat(sameKeys(contents, FILES));
    const npm = path.resolve(path.dirname(process.execPath), '../lib/node_modules/npm/bin/npm-cli.js');
    requireThat(fs.statSync(npm).isFile());
    const env = {PATH: `${path.dirname(process.execPath)}:/usr/bin:/bin`, HOME: scratch, TMPDIR: scratch, LC_ALL: 'C'};
    const userConfig = path.join(scratch, 'empty-user'), globalConfig = path.join(scratch, 'empty-global');
    fs.writeFileSync(userConfig, '', {flag: 'wx'}); fs.writeFileSync(globalConfig, '', {flag: 'wx'});
    const common = ['--offline', '--ignore-scripts', '--no-audit', '--no-fund', '--no-bin-links',
        '--no-update-notifier', '--userconfig', userConfig, '--globalconfig', globalConfig, '--fetch-retries=0'];
    const run = (cwd, args) => {
        const result = spawnSync(process.execPath, args, {cwd, env, encoding: 'utf8', timeout: 10000, maxBuffer: 65536});
        requireThat(!result.error && !result.signal && Number.isInteger(result.status));
        return result;
    };
    const version = run(scratch, [npm, '--version', '--userconfig', userConfig, '--globalconfig', globalConfig]);
    requireThat(version.status === 0 && /^\d+\.\d+\.\d+$/.test(version.stdout.trim()));
    const toolchain = {node: process.version, npm: version.stdout.trim()};
    const workspaces = [];
    function workspace(name, manifest, lock, missing = false) {
        const dir = path.join(scratch, name); fs.mkdirSync(dir, {mode: 0o700}); workspaces.push(dir);
        fs.writeFileSync(path.join(dir, 'package.json'), contents[manifest]);
        for (const file of FILES.filter(x => x.endsWith('.tgz') || x === 'verify.cjs')) {
            if (missing && file === 'fixture-alpha-2.0.0.tgz') continue;
            fs.writeFileSync(path.join(dir, file), contents[file]);
        }
        if (lock) fs.writeFileSync(path.join(dir, 'package-lock.json'), lock);
        return dir;
    }
    const command = (dir, args) => run(dir, [npm, ...args, ...common, '--cache', path.join(dir, 'cache')]);
    const readLock = dir => {
        const filename = path.join(dir, 'package-lock.json');
        requireThat(fs.lstatSync(filename).isFile() && fs.statSync(filename).size <= 16384);
        return fs.readFileSync(filename);
    };
    const validLock = (raw, version) => {
        const lock = JSON.parse(raw.toString('utf8')), tar = `fixture-alpha-${version}.tgz`;
        const root = lock.packages?.[''], dep = lock.packages?.['node_modules/fixture-alpha'];
        return lock.name === 'fixture-root' && lock.version === '1.0.0' && lock.lockfileVersion === 3 &&
            sameKeys(lock.packages, ['', 'node_modules/fixture-alpha']) && root?.name === 'fixture-root' &&
            sameKeys(root.dependencies, ['fixture-alpha']) && root.dependencies['fixture-alpha'] === `file:${tar}` &&
            dep?.version === version && dep.resolved === `file:${tar}` && dep.hasInstallScript === true &&
            dep.integrity === 'sha512-' + crypto.createHash('sha512').update(contents[tar]).digest('base64');
    };
    const seed = workspace('seed', 'before.json');
    requireThat(command(seed, ['install', '--package-lock-only']).status === 0);
    const old = readLock(seed);
    const seed_lock_valid = validLock(old, '1.0.0') && !fs.existsSync(path.join(seed, 'node_modules'));
    const stale = workspace('stale', 'after.json', old);
    const rejected = command(stale, ['ci']);
    const stale_frozen_rejected = rejected.status === 1 && /EUSAGE/.test(rejected.stderr) &&
        /fixture-alpha@1\.0\.0 does not satisfy fixture-alpha@2\.0\.0/.test(rejected.stderr);
    const regenerated = [];
    let regeneration_succeeded = true;
    for (const name of ['regenerate-a', 'regenerate-b']) {
        const dir = workspace(name, 'after.json', old);
        const result = command(dir, ['install', '--package-lock-only']);
        const raw = readLock(dir); regenerated.push(raw);
        regeneration_succeeded = regeneration_succeeded && result.status === 0 && validLock(raw, '2.0.0') &&
            !fs.existsSync(path.join(dir, 'node_modules')) && fs.readFileSync(path.join(dir, 'package.json')).equals(contents['after.json']);
    }
    const next = regenerated[0];
    const regeneration_repeatable = !next.equals(old) && next.equals(regenerated[1]);
    const missing = workspace('missing', 'after.json', old, true);
    const miss = command(missing, ['install', '--package-lock-only']);
    const missing_dependency_rejected = miss.status !== 0 && /ENOENT|ENOTCACHED/.test(miss.stderr);
    const frozen = workspace('frozen', 'after.json', next);
    const installed = command(frozen, ['ci']);
    const pkg = path.join(frozen, 'node_modules', 'fixture-alpha');
    const frozen_install_verified = installed.status === 0 && JSON.parse(fs.readFileSync(path.join(pkg, 'package.json'))).version === '2.0.0';
    const frozen_lock_unchanged = readLock(frozen).equals(next) && fs.readFileSync(path.join(frozen, 'package.json')).equals(contents['after.json']);
    const positive = run(frozen, [path.join(frozen, 'verify.cjs'), '2.0.0']);
    const negative = run(frozen, [path.join(frozen, 'verify.cjs'), '1.0.0']);
    const lifecycle_scripts_suppressed = workspaces.every(dir => !fs.existsSync(path.join(dir, 'lifecycle-ran')) &&
        !fs.existsSync(path.join(dir, 'node_modules/fixture-alpha/lifecycle-ran')));
    return {toolchain, lockfile_sha256: digest(next), checks: {seed_lock_valid, stale_frozen_rejected,
        regeneration_succeeded, regeneration_repeatable, missing_dependency_rejected, frozen_install_verified,
        frozen_lock_unchanged, lifecycle_scripts_suppressed, independent_test_passed: positive.status === 0,
        negative_test_rejected: negative.status === 1 && /AssertionError/.test(negative.stderr)}};
}

function networkDenied() {
    return new Promise(resolve => {
        const connection = net.createConnection({host: '192.0.2.1', port: 9});
        const finish = result => { connection.destroy(); resolve(result); };
        connection.setTimeout(500, () => finish(false));
        connection.on('connect', () => finish(false));
        connection.on('error', error => finish(['ENETUNREACH', 'EHOSTUNREACH'].includes(error.code)));
    });
}

async function controls() {
    const status = Object.fromEntries(fs.readFileSync('/proc/self/status', 'utf8').split('\n').filter(x => x.includes(':')).map(x => {
        const i = x.indexOf(':'); return [x.slice(0, i), x.slice(i + 1).trim()];
    }));
    const mounts = Object.fromEntries(fs.readFileSync('/proc/self/mountinfo', 'utf8').trim().split('\n').map(x => {
        const fields = x.split(' '); return [fields[4], fields[5].split(',')];
    }));
    const cgroup = file => fs.readFileSync('/sys/fs/cgroup/' + file, 'utf8').trim();
    const [quota, period] = cgroup('cpu.max').split(' ');
    return {node_runtime: /^v24\.\d+\.\d+$/.test(process.version),
        nonroot: process.getuid() === 65534 && process.getgid() === 65534,
        no_capabilities: ['CapEff', 'CapPrm', 'CapBnd', 'CapAmb'].every(k => /^0+$/.test(status[k])),
        no_new_privileges: status.NoNewPrivs === '1', seccomp: status.Seccomp === '2', private_pid_namespace: process.pid === 1,
        readonly_mounts: ['/', '/candidate', '/check.cjs'].every(x => mounts[x]?.includes('ro') === true),
        network_denied: Object.keys(os.networkInterfaces()).every(x => x === 'lo') && await networkDenied(),
        credential_environment_absent: !Object.keys(process.env).some(x => /TOKEN|SECRET|PASSWORD|API_KEY|CREDENTIAL|NODE_OPTIONS/i.test(x)),
        memory_limit: cgroup('memory.max') === '268435456', swap_limit: cgroup('memory.swap.max') === '0',
        pid_limit: cgroup('pids.max') === '32', cpu_limit: /^\d+$/.test(quota) && quota === period && Number(period) > 0};
}

async function main() {
    const snapshot = readSnapshot('/candidate');
    const scratch = fs.mkdtempSync('/tmp/npm-fixture-');
    try {
        const boundary = await controls(); requireThat(Object.values(boundary).every(v => v === true));
        const result = runFixture(snapshot.contents, scratch);
        const {contents, ...identity} = snapshot;
        console.log(JSON.stringify({schema_version: 1, ...identity, ...result, controls: boundary}));
        return 0;
    } finally { fs.rmSync(scratch, {recursive: true, force: true}); }
}

module.exports = {readSnapshot, runFixture};
if (require.main === module) main().then(code => { process.exitCode = code; }).catch(() => {
    console.error('Fixed npm fixture failed'); process.exitCode = 2;
});
