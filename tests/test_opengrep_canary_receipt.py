"""Exercise canary receipt publication with synthetic helper output only."""
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import textwrap
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/opengrep-explicit-targets-canary.yml"


class CanaryReceiptTests(unittest.TestCase):
    def test_preserves_transform_identities_and_qualification_limits(self):
        workflow = WORKFLOW.read_text(encoding="utf-8").splitlines()
        step = next(i for i, line in enumerate(workflow)
                    if line.strip() == "- name: Qualify both entry points on benign tracked Python only")
        script_start = next(i for i in range(step + 1, len(workflow))
                            if workflow[i].strip() == "python - <<'PY'")
        script_end = next(i for i in range(script_start + 1, len(workflow))
                          if workflow[i].strip() == "PY")
        lines = workflow[script_start + 1:script_end]
        start = next(i for i, line in enumerate(lines)
                     if line.strip() == "receipt = json.loads(result.stdout)")
        # Run only validation/publication, never acquisition, Git or the scanner.
        code = compile(textwrap.dedent("\n".join(lines[start:])), str(WORKFLOW), "exec")
        transform = {"name": "synthetic-transform", "rule_id": "synthetic-rule",
                     "original_sha256": "a" * 64, "derived_sha256": "b" * 64,
                     "original_git_blob_sha1": "c" * 40, "derived_git_blob_sha1": "d" * 40}
        for helper, tracked_key, scanned_key, manifest in (
            ("scan_qodana.py", "tracked_python_files", "scanned_python_files", "manifest.json"),
            ("scan_qodana_profiles.py", "tracked_files", "scanned_files", "all-manifest.json"),
        ):
            with self.subTest(helper=helper):
                receipt = {
                    tracked_key: 2, scanned_key: 2, "rules_loaded": 68,
                    "advisory_findings": 0, "analysis_errors": 0,
                    "engine_version": "1.33.1", "engine_sha256": "e" * 64,
                    "manifest_sha256": hashlib.sha256(
                        (ROOT / "opengrep/qodana" / manifest).read_bytes()).hexdigest(),
                    "accepted_option_notices": 1, "historical_registry_parity": "unavailable",
                    "semantic_detection_coverage": "not_established",
                }
                details = {"compatibility_transforms": [transform], "accepted_option_notices": 1}
                receipt.update(details if helper == "scan_qodana.py"
                               else {"profiles": {"python": details}})
                namespace = {"repo": ROOT, "hashlib": hashlib, "json": json, "helper": helper,
                             "tracked_key": tracked_key, "scanned_key": scanned_key,
                             "manifest": manifest, "version": "1.33.1", "digest": "e" * 64}
                namespace["result"] = SimpleNamespace(stdout=json.dumps(receipt))
                output = io.StringIO()
                with redirect_stdout(output):
                    exec(code, namespace)
                self.assertEqual(json.loads(output.getvalue()),
                                 {**receipt, "entry_point": helper, "scope": "benign-tracked-only"})

                namespace["result"] = SimpleNamespace(stdout=json.dumps({**receipt, "rules_loaded": 67}))
                output = io.StringIO()
                with self.assertRaises(SystemExit), redirect_stdout(output):
                    exec(code, namespace)
                self.assertEqual(output.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
