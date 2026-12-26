"""Check the vendor Python packages that replaced local stdlib backports."""

import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1] / "security/offline-ai/provision"
PYTHON = ("python-3.15", "python-3.15-base", "python-3.15-runtime")
VERSION = "3.15.3_git20261218-r0"


class PythonPackageIntegrityTests(unittest.TestCase):
    def test_exact_vendor_inventory_replaces_the_old_stdlib_patch_stage(self):
        names = [f"{part}-{VERSION}" for part in PYTHON]
        inventory = (ROOT / "wolfi-inventory.txt").read_text().splitlines()
        self.assertEqual([n for n in inventory if n.startswith("python-3.15-")], names)
        digests = (ROOT / "wolfi-packages.sha256").read_text().splitlines()
        # Some inventory entries come from the pinned Wolfi base. The three
        # Python packages must all be present in the explicit download lock.
        downloads = [line.split()[1] for line in digests]
        self.assertEqual(len(downloads), len(set(downloads)))
        self.assertTrue(set(downloads) <= {f"./{n}.apk" for n in inventory})
        self.assertEqual([n for n in downloads if n.startswith("./python-3.15-")],
                         [f"./{n}.apk" for n in names])
        for row in digests:
            self.assertRegex(row.split()[0], r"^[0-9a-f]{64}$")
        build = (ROOT / "Base.Dockerfile").read_text()
        self.assertNotIn("cpython_backports.py", build)
        self.assertIn("cmp /tmp/wolfi-inventory /opt/offline-os/inventory.txt", build)

    def test_a_bad_python_package_blocks_the_entire_set_before_receipting(self):
        script = (ROOT / "qualify_hosted.sh").read_text()
        stage = script.split("stage=os-package-preparation\n", 1)[1].split("stage=sqlite-source-preparation", 1)[0]
        self.assertNotIn("/usr/bin/curl", stage)
        # Exercise the actual preparation stage with a local shell fixture.
        # No Docker, package installation or external downloads are needed.
        fixture = """
set -euo pipefail
policy_root=$PWD
destination=$PWD/work
evidence=$PWD/receipts
function curl() {
  local output="${!#}"
  printf '%s' "${output##*/}" > "$output"
  if [[ "${output##*/}" = "$corrupt" ]]; then printf 'changed' >> "$output"; fi
}
corrupt="$1"
"""
        for damaged in (*PYTHON, None):
            with self.subTest(damaged=damaged), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                provision = root / "security/offline-ai/provision"
                provision.mkdir(parents=True)
                evidence = root / "receipts"
                evidence.mkdir()
                names = [f"{role}-{VERSION}.apk" for role in PYTHON]
                pins = "".join(f"{hashlib.sha256(n.encode()).hexdigest()}  ./{n}\n" for n in names)
                (provision / "wolfi-packages.sha256").write_text(pins)
                (provision / "wolfi-inventory.txt").write_text("\n".join(names))
                bad = f"{damaged}-{VERSION}.apk" if damaged else ""
                result = subprocess.run(["bash", "-c", fixture + stage, "fixture", bad],
                                        cwd=root, capture_output=True, text=True, timeout=15)
                if damaged:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(bad, result.stdout)
                    self.assertEqual(list(evidence.iterdir()), [])
                else:
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual((evidence / "wolfi-package-hashes.txt").read_text(), pins)
                    self.assertTrue((evidence / "wolfi-index.txt").is_file())


if __name__ == "__main__":
    unittest.main()
