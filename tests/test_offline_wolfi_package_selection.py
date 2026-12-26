"""Keep offline package selection pinned even when the vendor index changes."""
import hashlib
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1] / "security/offline-ai/provision"


class WolfiPackageSelectionTests(unittest.TestCase):
    def test_inventory_uses_the_reviewed_fixed_wolfi_packages(self):
        inventory = set((ROOT / "wolfi-inventory.txt").read_text().splitlines())
        self.assertTrue({
            "glibc-2.44-2.44-r39",
            "libexpat1-2.11.0-r0",
            "openssl-4.0-libcrypto-4.0.4-r0",
            "openssl-4.0-libssl-4.0.4-r0",
            "python-3.15-3.15.3_git20261218-r0",
            "sqlite-libs-3.55.0-r0",
        } <= inventory)

    def test_install_pins_every_package_and_authenticates_vendor_index(self):
        recipe = (ROOT / "Base.Dockerfile").read_text()
        preparation = (ROOT / "qualify_hosted.sh").read_text()
        self.assertIn("while IFS= read -r entry", recipe)
        self.assertIn('"$package=$version"', recipe)
        self.assertIn("/opt/offline-os/inventory.txt", recipe)
        self.assertIn("apk --no-network --no-cache --repositories-file /dev/null", recipe)
        self.assertIn('--repository /opt/offline-os add "$@"', recipe)
        self.assertNotIn("--allow-untrusted", recipe)
        self.assertIn("cmp /tmp/wolfi-inventory /opt/offline-os/inventory.txt", recipe)
        self.assertIn('sha256sum --check "$provision/wolfi-packages.sha256"', preparation)

    def test_sqlite_tools_are_pinned_and_excluded_from_the_runtime(self):
        inventory = (ROOT / "sqlite-build-inventory.txt").read_text().splitlines()
        pins = (ROOT / "sqlite-build-packages.sha256").read_text().splitlines()
        self.assertEqual(len(inventory), 24)
        self.assertIn("patch-2.8.1-r2", inventory)
        self.assertEqual(len(set(inventory)), len(inventory))
        self.assertEqual(len(pins), len(inventory))
        for line, package in zip(pins, inventory, strict=True):
            digest, filename = line.split()
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
            self.assertEqual(filename, f"./{package}.apk")
        self.assertTrue(set(inventory).isdisjoint((ROOT / "wolfi-inventory.txt").read_text().splitlines()))
        recipe = (ROOT / "Base.Dockerfile").read_text()
        self.assertIn("FROM wolfi-os AS runtime-files", recipe)
        files = [line.split()[2] for line in recipe.splitlines() if line.startswith("COPY --from=sqlite-build ")]
        self.assertEqual(files, ["/work/fixed/libsqlite3.so.3.55.0", "/work/sqlite-local.sha256"])
        build = (ROOT / "build-sqlite.sh").read_text()
        self.assertIn("apk --no-network --no-cache --repositories-file /dev/null", build)
        self.assertIn("cmp actual expected", build)
        self.assertNotIn("--allow-untrusted", build)
        vendor = (ROOT / "sqlite-vendor.patch").read_bytes()
        self.assertIn(b"CsrFlagTest(pCsr, FTS5CSR_EOF)", vendor)
        proof = json.loads((ROOT / "sqlite-backports.json").read_bytes())
        self.assertEqual(hashlib.sha256(vendor).hexdigest(), proof["patch_sha256"])
        self.assertIn(proof["patch_sha256"] + " /in/sqlite-vendor.patch", build)
        self.assertIn(proof["patched_source_sha256"] + " source/sqlite3.c", build)
        self.assertIn("patch --batch --fuzz=0 source/sqlite3.c /in/sqlite-vendor.patch", build)
        self.assertIn("/in/sqlite-build-packages.sha256 /in/sqlite-vendor.patch", build)
        self.assertIn("build-sqlite.sh,sqlite-vendor.patch,sqlite-build-inventory.txt",
                      (ROOT / "qualify_hosted.sh").read_text())
        self.assertIn('sha256sum --check "$provision/sqlite-build-packages.sha256"',
                      (ROOT / "qualify_hosted.sh").read_text())


if __name__ == "__main__":
    unittest.main()
