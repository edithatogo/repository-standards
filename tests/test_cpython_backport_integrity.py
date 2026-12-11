"""Exercise the pinned CPython backport checks with synthetic inputs."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "cpython_backports", ROOT / "security/offline-ai/provision/cpython_backports.py"
)
BACKPORTS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BACKPORTS)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


class CpythonBackportIntegrityTests(unittest.TestCase):
    def test_patches_are_applied_only_when_all_outputs_match(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            stdlib, patches = root / "stdlib", root / "patches"
            stdlib.mkdir()
            patches.mkdir()
            fixes = {}
            for name in ("first", "second"):
                original = f"{name} before\n".encode()
                expected = f"{name} after\n".encode()
                (stdlib / f"{name}.py").write_bytes(original)
                patch = (
                    f"diff --git a/Lib/{name}.py b/Lib/{name}.py\n"
                    f"--- a/Lib/{name}.py\n+++ b/Lib/{name}.py\n"
                    f"@@ -1 +1 @@\n-{name} before\n+{name} after\n"
                ).encode()
                (patches / f"{name}.patch").write_bytes(patch)
                fixes[name] = {
                    "commit": name,
                    "input_sha256": sha256(original),
                    "patch_sha256": sha256(patch),
                    "files": {f"{name}.py": sha256(expected)},
                }
            catalog = {"findings": fixes}
            patch_digest = fixes["second"]["patch_sha256"]
            fixes["second"]["patch_sha256"] = "0" * 64
            with self.assertRaises(ValueError):
                BACKPORTS.apply_backports(catalog, patches, stdlib)
            self.assertEqual((stdlib / "first.py").read_bytes(), b"first before\n")
            fixes["second"]["patch_sha256"] = patch_digest
            fixes["second"]["files"]["second.py"] = "0" * 64
            with self.assertRaises(ValueError):
                BACKPORTS.apply_backports(catalog, patches, stdlib)
            self.assertEqual((stdlib / "first.py").read_bytes(), b"first before\n")
            self.assertEqual((stdlib / "second.py").read_bytes(), b"second before\n")

            fixes["second"]["files"]["second.py"] = sha256(b"second after\n")
            BACKPORTS.apply_backports(catalog, patches, stdlib)
            self.assertEqual((stdlib / "first.py").read_bytes(), b"first after\n")
            self.assertEqual((stdlib / "second.py").read_bytes(), b"second after\n")


if __name__ == "__main__":
    unittest.main()
