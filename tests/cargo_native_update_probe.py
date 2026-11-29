"""Native Cargo qualification using fixed synthetic local vendor packages only."""

import argparse
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import tarfile
import tempfile
from pathlib import Path

from cargo_dependency_update import blob, review_lock

VERSIONS = ('1.2.3', '1.2.4', '1.2.5')
MAX_OUTPUT = 131072


class ProbeError(ValueError):
    """Fixed synthetic qualification reason."""


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def select_version(project, version):
    if version not in VERSIONS:
        raise ProbeError('unsupported_fixture_version')
    (project / 'Cargo.toml').write_text(
        '[package]\nname = "fixture-app"\nversion = "0.1.0"\nedition = "2021"\n'
        '[dependencies]\nfixture-widget = { version = "=' + version +
        '", default-features = false, features = ["checked"] }\n', encoding='ascii')


def _archive_digest(name, files):
    """Hash an actual deterministic synthetic archive, not a claimed registry asset."""
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode='wb', mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode='w') as archive:
            for path, content in sorted(files.items()):
                item = tarfile.TarInfo(name + '/' + path)
                item.size = len(content)
                item.mode = 0o644
                archive.addfile(item, io.BytesIO(content))
    return sha(buffer.getvalue())


def make_fixture(root):
    project, vendor = root / 'project', root / 'vendor'
    vendor.mkdir()
    for version in VERSIONS:
        name = 'fixture-widget-' + version
        package = vendor / name
        (package / 'src').mkdir(parents=True)
        value = 43 if version == '1.2.5' else 42
        files = {'Cargo.toml': ('[package]\nname = "fixture-widget"\nversion = "' + version +
                                 '"\nedition = "2021"\n[features]\ndefault = []\nchecked = []\n').encode('ascii'),
                 'src/lib.rs': (f'#[cfg(feature = "checked")]\npub fn answer() -> u32 {{ {value} }}\n').encode('ascii')}
        for path, data in files.items():
            (package / path).write_bytes(data)
        receipt = {'files': {path: sha(data) for path, data in files.items()},
                   'package': _archive_digest(name, files)}
        (package / '.cargo-checksum.json').write_text(json.dumps(receipt, sort_keys=True), encoding='ascii')
    (project / 'src').mkdir(parents=True)
    (project / '.cargo').mkdir()
    select_version(project, VERSIONS[0])
    (project / 'src/lib.rs').write_text(
        '#[cfg(test)]\nmod tests {\n#[test]\nfn preserves_answer() { '
        'assert_eq!(fixture_widget::answer(), 42); }\n}\n', encoding='ascii')
    (project / '.cargo/config.toml').write_text(
        '[source.crates-io]\nreplace-with = "fixture-vendor"\n[source.fixture-vendor]\ndirectory = '
        + json.dumps(str(vendor)) + '\n[net]\noffline = true\n', encoding='ascii')
    return project, vendor


def validate_delta(report):
    expected = {'version_changes': {'patch': 1, 'minor': 0, 'major': 0, 'zero_major': 0,
                                   'downgrade': 0, 'constraint_change': 0, 'other': 0},
                'before_package_count': 2, 'after_package_count': 2,
                'removed_package_identities': 1, 'added_package_identities': 1,
                'same_identity_checksum_changes': 0, 'removed_resolution_edges': 1,
                'added_resolution_edges': 1, 'holds': [], 'disposition': 'inspect_dependency_delta',
                'resolution_verified': False, 'compatibility_verified': False,
                'automerge_eligible': False, 'write_authorized': False}
    def equal(a, b):
        return type(a) is type(b) and (a.keys() == b.keys() and all(equal(a[k], b[k]) for k in a)
                                      if isinstance(a, dict) else a == b)
    if not isinstance(report, dict) or any(k not in report or not equal(report[k], v) for k, v in expected.items()):
        raise ProbeError('unexpected_native_delta')
    return True


def check_negative(code, output, kind):
    if code != 101 or not isinstance(output, str):
        raise ProbeError('negative_control_not_demonstrated')
    patterns = {'semantic': r'test result: FAILED\. 0 passed; 1 failed;',
                'checksum': r'the listed checksum of [^\n]*src/lib\.rs[^\n]* has changed',
                'stale_lock': r'(?:the lock file [^\n]* needs to be updated but|cannot update the lock file [^\n]* because) --locked was passed'}
    if kind not in patterns or not re.search(patterns[kind], output):
        raise ProbeError('negative_control_not_demonstrated_' + kind if kind in patterns else 'invalid_control')
    return True


def run(argv, *, cwd, env, timeout=90):
    """Only fixed trusted fixture commands; kill the process group on timeout."""
    try:
        with subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              start_new_session=True) as process:
            try:
                raw, _ = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate()
                raise ProbeError('native_timeout') from None
        if len(raw) > MAX_OUTPUT:
            raise ProbeError('native_output_budget')
        return process.returncode, raw.decode('utf-8', errors='replace')
    except OSError:
        raise ProbeError('native_command_unavailable') from None


def positive(code, output, *, kind):
    if code != 0 or (kind == 'test' and 'test result: ok. 1 passed; 0 failed;' not in output):
        raise ProbeError('positive_control_failed_' + kind)


def native_probe(root):
    rustup = shutil.which('rustup')
    if rustup is None:
        raise ProbeError('native_toolchain_unavailable')
    # Discover preinstalled native executables; no install/update operation.
    trusted_env = {k: os.environ[k] for k in ('PATH', 'HOME', 'RUSTUP_HOME') if k in os.environ}
    commands = {}
    for tool in ('cargo', 'rustc', 'rustdoc'):
        code, output = run([rustup, 'which', tool], cwd=root, env=trusted_env, timeout=10)
        path = Path(output.strip())
        if code or not path.is_absolute() or not path.is_file():
            raise ProbeError('native_toolchain_unavailable')
        commands[tool] = str(path)
    if len({str(Path(path).parent) for path in commands.values()}) != 1:
        raise ProbeError('toolchain_identity_mismatch')
    home = root / 'home'
    home.mkdir()
    env = {'PATH': str(Path(commands['cargo']).parent) + ':' + os.defpath, 'HOME': str(home),
           'CARGO_HOME': str(home / 'cargo'), 'CARGO_NET_OFFLINE': 'true', 'CARGO_TERM_COLOR': 'never',
           'CARGO_BUILD_JOBS': '1', 'RUSTC': commands['rustc'], 'RUSTDOC': commands['rustdoc'], 'LC_ALL': 'C.UTF-8'}
    versions = {}
    for tool in ('cargo', 'rustc'):
        code, output = run([commands[tool], '--version'], cwd=root, env=env, timeout=10)
        version = output.strip()
        if code or not re.fullmatch(tool + r' [0-9]+\.[0-9]+\.[0-9]+(?:[-A-Za-z0-9.]+)? \([a-z0-9-]+ [0-9-]+\)', version):
            raise ProbeError('toolchain_version_unverified')
        versions[tool] = version
    project, vendor = make_fixture(root)
    lock = project / 'Cargo.lock'

    def cargo(*args, target):
        return run([commands['cargo'], *args, '--offline'], cwd=project,
                   env=dict(env, CARGO_TARGET_DIR=str(root / target)))

    positive(*cargo('generate-lockfile', target='base'), kind='resolve')
    before = lock.read_bytes()
    positive(*cargo('test', '--locked', target='base'), kind='test')
    if lock.read_bytes() != before:
        raise ProbeError('locked_base_mutated')
    select_version(project, VERSIONS[1])
    check_negative(*cargo('test', '--locked', target='stale'), 'stale_lock')
    if lock.read_bytes() != before:
        raise ProbeError('stale_lock_mutated')
    positive(*cargo('generate-lockfile', target='patch'), kind='resolve')
    after = lock.read_bytes()
    delta = review_lock(before, after, before_blob=blob(before), after_blob=blob(after))
    validate_delta(delta)
    positive(*cargo('test', '--locked', target='patch'), kind='test')
    if lock.read_bytes() != after:
        raise ProbeError('locked_patch_mutated')
    # A patch can be semantically breaking; a fixed consumer test must catch it.
    select_version(project, VERSIONS[2])
    positive(*cargo('generate-lockfile', target='breaking'), kind='resolve')
    broken = lock.read_bytes()
    validate_delta(review_lock(after, broken, before_blob=blob(after), after_blob=blob(broken)))
    check_negative(*cargo('test', '--locked', target='breaking'), 'semantic')
    if lock.read_bytes() != broken:
        raise ProbeError('locked_negative_mutated')
    # Return to the passing lock and tamper with one vendored file; fresh target.
    select_version(project, VERSIONS[1])
    lock.write_bytes(after)
    source = vendor / 'fixture-widget-1.2.4/src/lib.rs'
    source.write_bytes(source.read_bytes() + b'\n// modified after checksum\n')
    check_negative(*cargo('test', '--locked', target='checksum'), 'checksum')
    if lock.read_bytes() != after:
        raise ProbeError('locked_checksum_mutated')
    return {'schema_version': 1, 'scope': 'synthetic_local_vendor', 'toolchain': versions,
            'base_lock_sha256': sha(before), 'patch_lock_sha256': sha(after), 'breaking_lock_sha256': sha(broken),
            'base_test_passed': True, 'patch_test_passed': True, 'native_delta_verified': True,
            'stale_lock_refused': True, 'breaking_patch_refused': True, 'modified_vendor_refused': True,
            'locked_files_unchanged': True, 'production_resolution_verified': False,
            'network_namespace_verified': False, 'compatibility_verified': False,
            'automerge_eligible': False, 'write_authorized': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix='cargo-synthetic-') as directory:
            print(json.dumps(native_probe(Path(directory)), sort_keys=True, indent=2))
        return 0
    except (ProbeError, OSError, ValueError) as error:
        reason = str(error) if type(error) is ProbeError else 'native_fixture_unqualified'
        print(json.dumps({'scope': 'synthetic_local_vendor', 'status': 'held', 'reason': reason,
                          'write_authorized': False, 'automerge_eligible': False}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
