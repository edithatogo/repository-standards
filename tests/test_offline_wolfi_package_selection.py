"""Keep offline package selection pinned even when the vendor index changes."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1] / "security/offline-ai/provision"


class WolfiPackageSelectionTests(unittest.TestCase):
    def test_inventory_uses_the_reviewed_fixed_wolfi_packages(self):
        inventory = set((ROOT / "wolfi-inventory.txt").read_text().splitlines())
        self.assertTrue({
            "glibc-2.44-2.44-r32",
            "libexpat1-2.11.0-r0",
            "openssl-4.0-libcrypto-4.0.4-r0",
            "openssl-4.0-libssl-4.0.4-r0",
            "python-3.15-3.15.2_git20261204-r0",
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


if __name__ == "__main__":
    unittest.main()
