"""Measure three harness invariants in isolated, read-only CI jobs."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

CASES = (
    ("empty_and_ambiguous_plans_are_rejected", "if not checks:", "if False:"),
    ("failed_prerequisite_blocks_dependents_and_independent_checks_continue",
     'if results[name] != "pass"', 'if results[name] == "pass"'),
    ("zero_exit_without_required_receipt_fails", "if not path.is_file():", "if False:"),
)


def run_case(root, test):
    run = subprocess.run([sys.executable, "-I", "-B", "tests/test_verification_harness.py",
                          "VerificationHarnessTests.test_" + test],
                         cwd=root, timeout=45, capture_output=True)
    log = run.stderr
    if not re.search(rb"Ran 1 test in ", log):
        return "invalid"
    if run.returncode == 0 and log.rstrip().endswith(b"\nOK"):
        return "pass"
    if (run.returncode == 1 and b"AssertionError" in log
            and log.rstrip().endswith(b"FAILED (failures=1)")):
        return "assertion"
    return "invalid"


def measure(project):
    rows = {}
    for case, before, after in CASES:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path in ("tools/verify.py", "tests/test_verification_harness.py"):
                source = project / path
                if source.is_symlink() or source.parent.is_symlink() or not source.is_file() or source.stat().st_size > 262144:
                    raise ValueError("expected bounded regular source")
                (root / path).parent.mkdir()
                (root / path).write_bytes(source.read_bytes())
            target = root / "tools/verify.py"
            original = target.read_text()
            if original.count(before) != 1:
                rows[case] = "stale_mutation"
            elif run_case(root, case) != "pass":
                rows[case] = "failed_baseline"
            else:
                target.write_text(original.replace(before, after))
                rows[case] = {"pass": "survived", "assertion": "killed",
                              "invalid": "invalid"}[run_case(root, case)]
    return rows


if __name__ == "__main__":
    results = measure(Path(sys.argv[1]))
    print(json.dumps(results, sort_keys=True))
    raise SystemExit(int(not results or set(results.values()) != {"killed"}))
