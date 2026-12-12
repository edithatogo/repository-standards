"""Exercise only help/version from the hash-bound public CLI in an isolated fixture."""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

# Isolated Python excludes the script directory. This is the trusted, read-only
# directory containing this script and the existing inventory helper.
sys.path.append(str(Path(__file__).resolve().parent))
from nli_runtime_import_probe import (ProbeError, check_distributions, inventory,
                                      parse_lock, unique_pairs)

LOCK_SHA256 = '2af19707cf2b664792c6fe5366a45c81d2257c22ff096a74c864260f9eaaa8a5'
FLAGS = ('isolated', 'site_disabled', 'nonroot', 'root_readonly',
         'installed_readonly', 'network_isolated', 'credential_names_absent',
         'core_origin_verified', 'help_verified', 'version_verified')

HOLD_REASONS = frozenset((
    'probe_exception', 'lock_identity', 'lock_inventory', 'cli_output_budget',
    'cli_version_output_mismatch', 'cli_help_output_mismatch', 'cli_receipt_mismatch',
    'cli_origin_mismatch', 'invalid_lock_size', 'invalid_lock_line', 'duplicate_pin',
    'invalid_distribution', 'distribution_mismatch', 'distribution_inventory',
    'invalid_tree_root', 'inventory_unavailable', 'entry_budget', 'invalid_directory',
    'invalid_installed_file', 'byte_budget', 'empty_installation', 'report_budget',
    'duplicate_json_key', 'failure_receipt_mismatch',
    *(f'boundary_{flag}' for flag in FLAGS),
    *(f'cli_{command}_{reason}' for command in ('version', 'help')
      for reason in ('import_failed', 'permission_failed', 'command_failed', 'timeout')),
))


def failure_receipt(error):
    reason = str(error) if isinstance(error, ProbeError) else 'probe_exception'
    if reason not in HOLD_REASONS:
        reason = 'probe_exception'
    return {'qualification': 'held', 'reason': reason, 'runtime_qualified': False,
            'provider_allocation_authorized': False, 'write_authorized': False}


def verified_failure(report):
    if (not isinstance(report, dict) or not isinstance(report.get('reason'), str)
            or report['reason'] not in HOLD_REASONS
            or report != failure_receipt(ProbeError(report['reason']))
            or any(report[key] is not False for key in ('runtime_qualified',
                   'provider_allocation_authorized', 'write_authorized'))):
        raise ProbeError('failure_receipt_mismatch')
    return report


def lock_pins(raw):
    if hashlib.sha256(raw).hexdigest() != LOCK_SHA256:
        raise ProbeError('lock_identity')
    pins = parse_lock(raw)
    if (len(pins) != 59 or pins.get('google-colab-cli') != '0.8.1'
            or pins.get('jupyter-kernel-client') != '0.9.0'):
        raise ProbeError('lock_inventory')
    return pins


def validate_cli(version, help_text):
    if len(version) > 1024 or len(help_text) > 65536:
        raise ProbeError('cli_output_budget')
    plain = re.sub(rb'\x1b\[[0-?]*[ -/]*[@-~]', b'', help_text)
    if version.strip() != b'Version: 0.8.1':
        raise ProbeError('cli_version_output_mismatch')
    if not all(token in plain for token in (b'Colab CLI', b'--auth', b'sessions', b'stop', b'new')):
        raise ProbeError('cli_help_output_mismatch')
    return True


def make_receipt(raw, tree, flags):
    pins = lock_pins(raw)
    return {'schema_version': 1, 'scope': 'colab_offline_cli_smoke',
            'lock_sha256': LOCK_SHA256, 'distribution_count': len(pins),
            'cli_version': pins['google-colab-cli'], 'kernel_version': pins['jupyter-kernel-client'],
            'tree': tree, 'flags': flags, 'packages_installed': True,
            'cli_smoke_passed': True, 'runtime_qualified': False,
            'provider_allocation_authorized': False, 'write_authorized': False}


def verify_receipt(report, raw, tree):
    if (not isinstance(report, dict) or report != make_receipt(raw, tree, dict.fromkeys(FLAGS, True))
            or type(report['schema_version']) is not int or type(report['distribution_count']) is not int
            or any(type(value) is not bool for value in report['flags'].values())
            or any(type(report[key]) is not bool for key in ('packages_installed', 'cli_smoke_passed',
                   'runtime_qualified', 'provider_allocation_authorized', 'write_authorized'))
            or any(type(tree[key]) is not int or tree[key] < 1 for key in ('files', 'bytes'))
            or not re.fullmatch(r'[0-9a-f]{64}', tree['sha256'])):
        raise ProbeError('cli_receipt_mismatch')
    return True


def check_package_origin(spec, root, name):
    """Accept regular and namespace packages only in one owned install path."""
    package = root / name
    if (spec is None or spec.name != name or not package.is_dir()
            or package.resolve() != package or spec.submodule_search_locations is None
            or [Path(path).resolve() for path in spec.submodule_search_locations] != [package]):
        raise ProbeError('cli_origin_mismatch')
    # PEP 420 namespaces have no origin file. Their only allowed search path
    # is the same hash-verified, read-only installed package directory.
    if spec.origin is not None:
        origin = Path(spec.origin).resolve()
        if not origin.is_file() or not origin.is_relative_to(package):
            raise ProbeError('cli_origin_mismatch')
    return True


def probe(root, raw):
    pins = lock_pins(raw)
    flags = {'isolated': sys.flags.isolated == 1 and sys.flags.ignore_environment == 1,
             'site_disabled': sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1,
             'nonroot': os.getuid() == os.geteuid() == os.getgid() == 65534,
             'root_readonly': bool(os.statvfs('/').f_flag & os.ST_RDONLY),
             'installed_readonly': root == Path('/installed') and bool(os.statvfs(root).f_flag & os.ST_RDONLY),
             'network_isolated': {name for _, name in socket.if_nameindex()} == {'lo'},
             'credential_names_absent': os.environ.get('HOME') == '/tmp' and not any(
                 any(marker in key.upper() for marker in ('TOKEN', 'SECRET', 'PASSWORD', 'API_KEY',
                     'CREDENTIAL', 'COLAB_', 'GOOGLE_')) for key in os.environ)}
    for flag, passed in flags.items():
        if not passed:
            raise ProbeError(f'boundary_{flag}')
    tree = inventory(root)
    rows = [(d.metadata['Name'], d.version) for d in importlib.metadata.distributions(path=[str(root)])]
    check_distributions(pins, rows)
    sys.path.append(str(root))
    for name in ('colab_cli', 'jupyter_kernel_client'):
        check_package_origin(importlib.util.find_spec(name), root, name)
    flags['core_origin_verified'] = True
    # Only fixed informational commands. No auth, runtime creation or arbitrary
    # caller arguments. Separate processes avoid shared CLI callback state.
    command = [sys.executable, '-I', '-S', '-B', '-c',
               'import sys; sys.path.append("/installed"); from colab_cli.cli import main; main()']
    outputs = []
    for label, argument in (('version', 'version'), ('help', '--help')):
        try:
            completed = subprocess.run([*command, argument], capture_output=True, timeout=25,
                                       env={'PATH': os.defpath, 'HOME': '/tmp', 'NO_COLOR': '1',
                                            'TERM': 'dumb', 'COLUMNS': '120'}, check=False)
        except subprocess.TimeoutExpired:
            raise ProbeError(f'cli_{label}_timeout') from None
        if completed.returncode or len(completed.stderr) > 65536:
            # Only fixed diagnostic categories; never publish exception text.
            reason = 'command_failed'
            if b'ModuleNotFoundError:' in completed.stderr or b'ImportError:' in completed.stderr:
                reason = 'import_failed'
            elif b'PermissionError:' in completed.stderr:
                reason = 'permission_failed'
            raise ProbeError(f'cli_{label}_{reason}')
        outputs.append(completed.stdout)
    validate_cli(*outputs)
    flags.update(help_verified=True, version_verified=True)
    result = make_receipt(raw, tree, flags)
    verify_receipt(result, raw, tree)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('inventory', 'probe', 'verify', 'verify-hold'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--lock', type=Path, required=True)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    try:
        raw = args.lock.read_bytes()
        lock_pins(raw)
        if args.mode == 'inventory':
            result = inventory(args.root)
        elif args.mode == 'probe':
            result = probe(args.root, raw)
        else:
            with args.report.open('rb') as stream:
                payload = stream.read(8193)
            if len(payload) > 8192:
                raise ProbeError('report_budget')
            result = json.loads(payload, object_pairs_hook=unique_pairs)
            if args.mode == 'verify-hold':
                result = verified_failure(result)
            else:
                verify_receipt(result, raw, inventory(args.root))
        print(json.dumps(result, sort_keys=True, indent=2))
        return 0
    except Exception as error:
        # Package output and provider-controlled diagnostics are not receipts.
        print(json.dumps(failure_receipt(error), sort_keys=True))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
