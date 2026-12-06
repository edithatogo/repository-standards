"""Fixed npm lockfile and independent frozen-install canary, no consumer dispatch."""

import argparse
import gzip
import hashlib
import io
import json
import re
import tarfile
from pathlib import Path

IMAGE = 'docker.io/library/node@sha256:0e2646ab57e77b7a384a0cb59b6815b182c77e1f9c3ba36bd8435bd9c4e6680e'
FILES = ('before.json', 'after.json', 'fixture-alpha-1.0.0.tgz', 'fixture-alpha-2.0.0.tgz', 'verify.cjs')
CHECKS = ('seed_lock_valid', 'stale_frozen_rejected', 'regeneration_succeeded',
          'regeneration_repeatable', 'missing_dependency_rejected', 'frozen_install_verified',
          'frozen_lock_unchanged', 'lifecycle_scripts_suppressed', 'independent_test_passed',
          'negative_test_rejected')
CONTROLS = ('node_runtime', 'nonroot', 'no_capabilities', 'no_new_privileges', 'seccomp',
            'private_pid_namespace', 'readonly_mounts', 'network_denied',
            'credential_environment_absent', 'memory_limit', 'swap_limit', 'pid_limit', 'cpu_limit')
ROOT = Path(__file__).resolve().parents[1]
CHECKER = 'scripts/merge_conflict_npm_probe.cjs'
TRAP = 'node -e "require(\'fs\').writeFileSync(\'lifecycle-ran\',\'unexpected\')"'
VERIFY = b"""const assert = require('node:assert/strict');
assert.equal(require('fixture-alpha'), process.argv[2]);
assert.equal(require('fixture-alpha/package.json').version, process.argv[2]);
"""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def git_oid(kind, raw):
    return hashlib.sha1(kind.encode('ascii') + b' ' + str(len(raw)).encode('ascii') + b'\0' + raw,
                        usedforsecurity=False).hexdigest()


def _package(version):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode='wb', mtime=0, filename='') as compressed:
        with tarfile.open(fileobj=compressed, mode='w', format=tarfile.USTAR_FORMAT) as archive:
            files = [('package/package.json', canonical({'name': 'fixture-alpha', 'version': version,
                      'main': 'index.cjs', 'scripts': {'install': TRAP}})),
                     ('package/index.cjs', f'module.exports = {json.dumps(version)};\n'.encode('ascii'))]
            for name, raw in files:
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(raw), 0o644, 0
                archive.addfile(info, io.BytesIO(raw))
    return buf.getvalue()


def build_snapshot():
    """Exactly one invented local tarball dependency, changed from v1 to v2."""
    contents = {'verify.cjs': VERIFY}
    for version, name in [('1.0.0', 'before.json'), ('2.0.0', 'after.json')]:
        package = f'fixture-alpha-{version}.tgz'
        contents[name] = canonical({'name': 'fixture-root', 'version': '1.0.0', 'private': True,
                                    'scripts': {'install': TRAP},
                                    'dependencies': {'fixture-alpha': 'file:' + package}})
        contents[package] = _package(version)
    tree, files = bytearray(), {}
    for name, raw in sorted(contents.items()):
        oid = git_oid('blob', raw)
        tree.extend(b'100644 ' + name.encode('ascii') + b'\0' + bytes.fromhex(oid))
        files[name] = {'blob': oid, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    return {'tree_sha': git_oid('tree', tree), 'files': files, 'contents': contents}


def toolchain_valid(value):
    return (type(value) is dict and set(value) == {'node', 'npm'}
            and type(value['node']) is str and re.fullmatch(r'v24\.\d+\.\d+', value['node']) is not None
            and type(value['npm']) is str and re.fullmatch(r'\d+\.\d+\.\d+', value['npm']) is not None)


def qualify_outcome(observed, tree_sha):
    """A coherent native fixture result, not a production execution receipt."""
    if (type(observed) is not dict or observed.get('tree_sha') != tree_sha
            or observed.get('runtime_image') != IMAGE
            or type(observed.get('runtime_image_id')) is not str
            or re.fullmatch(r'sha256:[0-9a-f]{64}', observed['runtime_image_id']) is None
            or observed.get('container_configuration_verified') is not True
            or observed.get('container_removed') is not True
            or not toolchain_valid(observed.get('toolchain'))
            or type(observed.get('lockfile_sha256')) is not str
            or re.fullmatch(r'[0-9a-f]{64}', observed['lockfile_sha256']) is None):
        return False
    for group, keys in [('checks', CHECKS), ('controls', CONTROLS)]:
        values = observed.get(group)
        if type(values) is not dict or set(values) != set(keys) or not all(v is True for v in values.values()):
            return False
    return True


def run(revision):
    # Reuse the existing F04 container supervisor, source binding and cleanup.
    import merge_conflict_external_check as external

    report = {'schema_version': 1, 'scope': 'fixed_synthetic_npm_lockfile', 'source_revision': revision,
              'passed': False, 'failure': None, 'consumer_suite_verified': False, 'sandbox_qualified': False,
              'evidence_authenticated': False, 'lockfile_regeneration_authorized': False,
              'write_authorized': False, 'merge_authorized': False, 'model_inference_executed': False}
    try:
        sources = external.source_binding(revision, profile='npm')
        checker = (ROOT / CHECKER).read_bytes()
        external.require(external.sha(checker) == sources[CHECKER], 'check_source_changed')
        snapshot = build_snapshot()
        result = external.execute(snapshot, checker, profile='npm')
        external.require(qualify_outcome(result, snapshot['tree_sha']), 'npm_fixture_failed')
        external.require(external.source_binding(revision, profile='npm') == sources, 'source_changed')
        report.update(passed=True, source_sha256=sources, source_binding_verified_before=True,
                      source_binding_verified_after=True, observation=result)
    except external.ExternalCheckError as error:
        report['failure'] = str(error)
    except (external.bounded_process.ProcessError, OSError, ValueError, KeyError, TypeError):
        report['failure'] = 'npm_synthetic_qualification_failed'
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args(argv)
    from merge_conflict_canary import save_report

    result = run(args.revision)
    save_report(args.output, result)
    print(json.dumps({'passed': result['passed'], 'scope': result['scope']}))
    return 0 if result['passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
