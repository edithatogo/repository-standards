#!/usr/bin/env python3
"""Admit trusted scheduled issue coordination on a persistent private runner.

The enrolled coordinator owns execution, durable state and receiving evidence.
This entry point supplies Actions identity, immutable tooling and host-path
checks; it never discovers enrollment from issue text or publishes private data.
"""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = 'edithatogo/repository-standards'
REPOSITORY_ID = 1318044577
QUALIFIED_PYTHON = (3, 15, 3)
MAX_EVENT_BYTES = 1024 * 1024
MAX_CYCLE_SECONDS = 3000  # Retain five minutes within the 55-minute Actions job.
OUTCOME_REASONS = {
    'held': 'coordinator_held',
    'awaiting_publisher': 'candidate_awaiting_existing_writer',
    'awaiting_receiving': 'candidate_awaiting_receiving_verification',
    'awaiting_declaration': 'issue_awaiting_reviewed_declaration',
    'closure_unknown': 'closure_requires_reconciliation',
    'closed': 'issue_completion_verified',
}
STATES = frozenset({
    'ready', 'implementing', 'reviewing', 'awaiting_pr', 'awaiting_receiving',
    'closure_ready', 'closing', 'closure_unknown', 'closed', 'held',
})
FLAGS = ('execution_attempted', 'closure_request_attempted', 'completion_verified', 'retired')


class WorkflowError(ValueError):
    """A fixed public admission failure, without private source text."""


def _path(value, *, directory=False, private=False):
    if (type(value) is not str or not value or len(value) > 4096
            or any(char in value for char in '\0\r\n')):
        raise WorkflowError('invalid_host_path')
    path = Path(value)
    if not path.is_absolute() or '..' in path.parts or str(path) != value:
        raise WorkflowError('invalid_host_path')
    for entry in (*reversed(path.parents), path):
        if entry.is_symlink():
            raise WorkflowError('linked_host_path')
    details = path.stat(follow_symlinks=False)
    if (directory and not stat.S_ISDIR(details.st_mode)
            or not directory and (not stat.S_ISREG(details.st_mode) or details.st_nlink != 1)):
        raise WorkflowError('invalid_host_path')
    if private and (details.st_uid != os.geteuid() or details.st_mode & 0o077
                    or directory and details.st_mode & 0o700 != 0o700
                    or not directory and not details.st_mode & 0o400):
        raise WorkflowError('private_enrollment_required')
    return path


def _event(path):
    path = _path(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= MAX_EVENT_BYTES:
            raise WorkflowError('invalid_event')
        raw = stream.read(MAX_EVENT_BYTES + 1)
        after = os.fstat(stream.fileno())
        if (len(raw) != before.st_size or before.st_mtime_ns != after.st_mtime_ns
                or before.st_size != after.st_size):
            raise WorkflowError('invalid_event')

    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise WorkflowError('invalid_event')
            value[key] = item
        return value

    result = json.loads(raw, object_pairs_hook=unique,
                        parse_constant=lambda _: (_ for _ in ()).throw(WorkflowError('invalid_event')))
    if type(result) is not dict:
        raise WorkflowError('invalid_event')
    return result


def _git(root, *args):
    env = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
    env.update(GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0')
    return subprocess.check_output(['git', '-C', str(root), *args], env=env,
                                   text=True, stderr=subprocess.DEVNULL, timeout=15).strip()


def _selected_issue(value):
    if value in ('', None):
        return None
    if type(value) is not str or not re.fullmatch(r'[1-9][0-9]{0,18}', value):
        raise WorkflowError('invalid_issue_selection')
    selected = int(value)
    if selected >= 2**63:
        raise WorkflowError('invalid_issue_selection')
    return selected


def prepare(env, tooling_root=ROOT):
    """Read host/event metadata and return a fixed, private coordinator request."""
    if (env.get('GITHUB_ACTIONS') != 'true' or env.get('ISSUE_LIFECYCLE_ENABLED') != 'true'
            or env.get('GITHUB_EVENT_NAME') not in {'schedule', 'workflow_dispatch'}):
        raise WorkflowError('caller_not_enabled')
    if (os.name != 'posix' or env.get('RUNNER_ENVIRONMENT') != 'self-hosted'
            or env.get('RUNNER_OS') != 'Linux'):
        raise WorkflowError('persistent_linux_runner_required')
    if (env.get('GITHUB_REPOSITORY') != REPOSITORY
            or env.get('GITHUB_REPOSITORY_ID') != str(REPOSITORY_ID)
            or env.get('GITHUB_REF') != 'refs/heads/main'):
        raise WorkflowError('untrusted_caller')
    event = _event(env.get('GITHUB_EVENT_PATH', ''))
    repository = event.get('repository')
    if (type(repository) is not dict or repository.get('full_name') != REPOSITORY
            or type(repository.get('id')) is not int or repository['id'] != REPOSITORY_ID
            or repository.get('default_branch') != 'main' or repository.get('fork') is not False):
        raise WorkflowError('untrusted_caller')
    selected = _selected_issue(env.get('ISSUE_NUMBER', ''))
    if env['GITHUB_EVENT_NAME'] == 'workflow_dispatch':
        inputs = event.get('inputs')
        if (env.get('ISSUE_LIFECYCLE_MODE') != 'issue_execute' or type(inputs) is not dict
                or inputs.get('mode') != 'issue_execute'
                or _selected_issue(inputs.get('issue_number', '')) != selected):
            raise WorkflowError('untrusted_dispatch_selection')
    elif env.get('ISSUE_LIFECYCLE_MODE', '') != '' or selected is not None:
        raise WorkflowError('untrusted_schedule_selection')

    root = _path(str(tooling_root), directory=True)
    revision = env.get('GITHUB_SHA', '')
    if (not re.fullmatch(r'[0-9a-f]{40}', revision)
            or env.get('ISSUE_LIFECYCLE_EXPECTED_STANDARDS_REF') != revision
            or _git(root, 'rev-parse', '--show-toplevel') != str(root)
            or _git(root, 'rev-parse', 'HEAD') != revision
            or _git(root, 'status', '--porcelain', '--untracked-files=all')):
        raise WorkflowError('unqualified_tooling_source')
    workspace = _path(env.get('GITHUB_WORKSPACE', ''), directory=True)
    temporary = _path(env.get('RUNNER_TEMP', ''), directory=True)
    if not root.is_relative_to(workspace):
        raise WorkflowError('tooling_outside_actions_workspace')
    config = _path(env.get('ISSUE_LIFECYCLE_CONFIG_PATH', ''), private=True)
    private_root = _path(str(config.parent), directory=True, private=True)
    forbidden_roots = tuple(dict.fromkeys((workspace, temporary)))
    if (root.is_relative_to(private_root) or private_root.is_relative_to(root)
            or any(private_root.is_relative_to(path) or path.is_relative_to(private_root)
                   for path in forbidden_roots)):
        raise WorkflowError('persistent_enrollment_required')
    return {'config_path': config, 'root': root, 'expected_issue': selected,
            'forbidden_roots': forbidden_roots}


def _held(reason):
    return {'schema_version': 1, 'outcome': 'held', 'reason': reason,
            'repository_id': REPOSITORY_ID, 'issue_id': None, 'issue_number': None,
            'state': None, 'attempts': None, 'candidate_pr': None,
            **dict.fromkeys(FLAGS, False)}


def public_summary(value):
    """Project typed public fields; never echo arbitrary result or reason text."""
    if (type(value) is not dict or type(value.get('schema_version')) is not int
            or value['schema_version'] != 1 or type(value.get('outcome')) is not str
            or value['outcome'] not in OUTCOME_REASONS
            or value.get('repository_id') is not None and
               (type(value['repository_id']) is not int or value['repository_id'] != REPOSITORY_ID)):
        return _held('invalid_coordinator_summary')
    result = _held(OUTCOME_REASONS[value['outcome']])
    result['outcome'] = value['outcome']
    for key in ('issue_id', 'issue_number', 'candidate_pr'):
        item = value.get(key)
        if item is not None and (type(item) is not int or not 0 < item < 2**63):
            return _held('invalid_coordinator_summary')
        result[key] = item
    state, attempts = value.get('state'), value.get('attempts')
    if (state is not None and (type(state) is not str or state not in STATES)
            or attempts is not None and (type(attempts) is not int or not 0 <= attempts <= 2)
            or any(type(value.get(key)) is not bool for key in FLAGS)):
        return _held('invalid_coordinator_summary')
    result.update(state=state, attempts=attempts, **{key: value[key] for key in FLAGS})
    if result['outcome'] == 'closed' and not result['completion_verified']:
        return _held('invalid_coordinator_summary')
    return result


class _PrivateOutput(io.TextIOBase):
    """Discard unexpected coordinator prints without buffering private data."""

    def write(self, text):
        return len(text)

    def flush(self):
        pass


def run(env=None, tooling_root=ROOT, *, coordinator=None):
    try:
        request = prepare(dict(os.environ) if env is None else env, tooling_root)
    except WorkflowError as error:
        return _held(str(error))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        return _held('workflow_preflight_failed')
    try:
        with redirect_stdout(_PrivateOutput()), redirect_stderr(_PrivateOutput()):
            if coordinator is None:
                # Isolated Python (-I) omits the script directory. Add only
                # the checkout whose identity and current bytes passed above.
                scripts = _path(str(request['root'] / 'scripts'), directory=True)
                sys.path.insert(0, str(scripts))
                from issue_lifecycle_coordinator import coordinate
                coordinator = coordinate
            result = coordinator(**request, max_cycle_seconds=MAX_CYCLE_SECONDS)
        return public_summary(result)
    except Exception:
        # Private provider/configuration details never become Actions output.
        return _held('coordinator_unavailable')


def received_policy(observation, contract, now, *, stage="repair"):
    """Only the central, reviewed target contract plus live receiving proof can enroll."""
    import issue_lifecycle as lifecycle
    import maintenance_adoption as adoption
    import maintenance_capabilities as mc
    import maintenance_rollout as rollout

    target, config = observation["target"], rollout.policy(observation["config"])
    rule = rollout.target_rule(config, target)
    policy = lifecycle.validate_policy(contract["policy"])
    raw = target.files[mc.managed_path("received_declaration")]
    lifecycle.require(rule and policy["repository"] == target.repository
                      and policy["repository_id"] == target.repository_id != REPOSITORY_ID
                      and target.repository != REPOSITORY and target.branch == contract["branch"]
                      and mc.digest(raw) == contract["declaration_sha256"], "target_policy_mismatch")
    binding = adoption.bind(observation["entry"], target.items, target.files, raw,
                            approved={r["commit"] for r in config["revisions"]},
                            required=rule["required"], disabled=rule["disabled"], local=rule["local"])
    rollout.pin_modules(config, binding)
    import maintenance_completion as completion
    oracle = completion.receiving_target(target, contract)
    checks = adoption.check_names(binding)
    for name, spec in binding.modules.items():
        if name in checks:
            path, jobs = mc.managed_path("managed_caller"), checks[name]
        elif "local" in spec:
            path, jobs = spec["local"]["path"], spec["local"]["jobs"]
        else:
            continue
        lifecycle.require(any(w["path"] == path and ("local" not in spec or w["id"] == spec["local"]["id"])
                              and all(set(jobs) <= set(w["jobs"].get(event, ()))
                              for event in set(spec["events"]) & {"pull_request", "push"})
                              for w in oracle.workflows.values()), "missing_target_check")
    stages = rollout.stages(config, target, binding, eligible=observation["state"] == "eligible",
                            now=now, observation=observation["observation"])
    name = "verified-closure" if stage == "close" else "conductor-repair"
    lifecycle.require(stage in ("maintain", "repair", "close") and name in stages
                      and rollout.STAGES.index(stages[name]) >= rollout.STAGES.index(stage)
                      and all(rollout.STAGES.index(s) >= rollout.STAGES.index("maintain") for s in stages.values())
                      and (stage != "close" or policy["closure_enabled"]), "issue_stage_not_received")
    return policy


def prepare_enrollment(root, snapshot, policy, unit):
    """Re-resolve the audited package from Git. A missing unit is not an empty scope."""
    import conductor_cycle as cycle
    import issue_lifecycle as lifecycle
    import issue_lifecycle_cycle as bridge

    item = lifecycle.enroll(snapshot, policy, unit)
    selection = unit["execution"]
    config = cycle.load_config(root, selection["config_path"])
    lifecycle.require(config["enabled"] and config["runtime"] == cycle.HOSTED_RUNTIME and config["checks"]
                      and config["limits"]["max_seconds"] <= MAX_CYCLE_SECONDS
                      and config["limits"]["max_repair_rounds"] < policy["max_attempts"]
                      and config["skills"]["mode"] == "repository", "unapproved_hosted_config")
    prepared = bridge.prepare_cycle(root, item, policy, selection["config_path"])
    lifecycle.require(prepared["execution"] == selection
                      and set(selection["owned_paths"]) == set(item["owned_paths"]) | {selection["plan_path"]}
                      and all((root / path).is_file() and (root / path).stat().st_mode & 0o111 == 0
                              for path in selection["owned_paths"]), "unapproved_unit")
    return prepared


def enroll_received(session, current, contract, root):
    """One audited selection per target. No issue text, runner file or label grants eligibility."""
    import issue_lifecycle as lifecycle
    import issue_lifecycle_github as github
    import work_packages

    policy = received_policy(current, contract, session.now())
    unit = contract["unit"]
    target = current["target"]
    lifecycle.require(target.revision == unit["source_sha"] and not contract.get("bootstrap"),
                      "unreceived_package")
    snapshot = github.observe_issue(session.get, policy, unit["issue_number"], branch=target.branch)
    item = prepare_enrollment(root, snapshot, policy, unit)
    package, = (p for p in current["packages"] if p["id"] == item["package_id"])
    import conductor_cycle
    config = conductor_cycle.load_config(root, item["execution"]["config_path"])
    manifest = work_packages.load_manifest(root, config["package_manifest"])
    lifecycle.require(package in manifest["packages"] and package["pull_request"] is None
                      and not github.conflicting_candidates(session.get, policy, item), "package_conflict")
    return item


def scheduled_repair(session):
    """At most one isolated unit per agent job. State App only, no publisher."""
    import tempfile
    import conductor_cycle
    import conductor_hosted
    import issue_lifecycle as lifecycle
    import issue_lifecycle_github as github
    import maintenance_candidate as candidate
    import maintenance_delivery as delivery

    for rule in session.targets:
        contract = session.record.get("issues", {}).get(str(rule["repository_id"]))
        if not rule["enabled"] or not contract or contract.get("bootstrap"):
            continue
        current = delivery.observe(session, rule)
        policy = received_policy(current, contract, session.now())
        target, unit = current["target"], contract["unit"]
        if target.revision != unit["source_sha"]:
            continue
        # A published repair intentionally links this issue and overlaps its
        # package. Consult the exact fenced claim before checking NEW work.
        item = candidate.resume(session.get, contract)
        with session.ledger(target.repository_id, work_item=item) as database:
            from remediation_ledger import get_issue
            status = get_issue(database, repository_id=target.repository_id, issue_id=item["issue_id"])
            if status["outcome"] == "found":
                record = status["record"]
                lifecycle.require(record["work_item"] == item, "claim_changed")
                if record["state"] != "ready" or record["receipt"] is not None or record["retired_at"] is not None:
                    continue
            else:
                lifecycle.require(status["outcome"] == "not_found", "unavailable_claim")
            with tempfile.TemporaryDirectory() as work:
                base = Path(work).resolve()
                root = base / "target"
                candidate.checkout(root, target, unit["execution"])
                lifecycle.require(enroll_received(session, current, contract, root) == item, "claim_changed")
                config = conductor_cycle.load_config(root, unit["execution"]["config_path"])
                adapter = conductor_hosted.qualified(session, root, config, contract["runtime"])

                def observe():
                    fresh = delivery.observe(session, rule)
                    lifecycle.require(fresh["target"].revision == item["source_sha"]
                                      and received_policy(fresh, contract, session.now()) == policy, "stale_source")
                    return github.observe_issue(session.get, policy, item["issue_number"], branch=target.branch)

                candidate.execute(root, base / "state", database, item, policy, adapter,
                                  observe=observe, conflicts=lambda it: github.conflicting_candidates(
                                      session.get, policy, it), now=lambda: candidate.timestamp(session.now()))
                return


def main():
    result = (_held('qualified_python_required') if sys.version_info[:3] != QUALIFIED_PYTHON
              else run())
    print(json.dumps(result, sort_keys=True, ensure_ascii=True))
    return 2 if result['outcome'] in {'held', 'closure_unknown'} else 0


if __name__ == '__main__':
    raise SystemExit(main())
