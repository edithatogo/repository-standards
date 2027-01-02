#!/bin/bash
set -euo pipefail
cd "$SRC/repository-standards"

# Record the bytes actually packaged, plus the native fuzz runtime identity.
python3 - <<'PY' > "$OUT/receipt-fuzz-toolchain.json"
import hashlib
import importlib.metadata
import json
import platform
import subprocess
from pathlib import Path
paths = [
    "scripts/verify_receipt.py",
    "scripts/_schema_validation.py",
    "schemas/verification-receipt.schema.json",
    "tooling/estate-evidence-requirements.txt",
    "tests/fuzz/receipt_boundary.py",
    "tests/fuzz/receipt_boundary_fuzzer.py",
    ".clusterfuzzlite/Dockerfile",
    ".clusterfuzzlite/build.sh",
]
files = {}
for path in paths:
    raw = Path(path).read_bytes()
    files[path] = {
        "sha256": hashlib.sha256(raw).hexdigest(),
        "git_blob_sha1": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
    }
head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False)
print(json.dumps({
    "python": platform.python_version(),
    "platform": platform.platform(),
    "packages": {name: importlib.metadata.version(name)
                 for name in ("atheris", "pyinstaller", "fastjsonschema")},
    "source_commit": head.stdout.strip() if head.returncode == 0 else None,
    "source_commit_observed": head.returncode == 0,
    "source_files": files,
    "scope": "synthetic_python_logic_not_native_memory_safety",
}, indent=2, sort_keys=True))
PY
cat "$OUT/receipt-fuzz-toolchain.json"

PYTHONPATH=. python3 tests/fuzz/receipt_boundary.py \
  --write-corpus-zip "$OUT/receipt_boundary_seed_corpus.zip" \
  > "$OUT/receipt-fuzz-self-test.json"
cat "$OUT/receipt-fuzz-self-test.json"

pyinstaller --noconfirm --clean --onefile \
  --distpath "$OUT" --workpath "$WORK/receipt-pyinstaller" --specpath "$WORK" \
  --name receipt_boundary.pkg \
  --paths "$SRC/repository-standards" \
  --paths "$SRC/repository-standards/tests/fuzz" \
  --add-data "$SRC/repository-standards/schemas/verification-receipt.schema.json:schemas" \
  tests/fuzz/receipt_boundary_fuzzer.py

# Only the wrapper is a discoverable fuzz target. Pure Python needs no sanitizer
# LD_PRELOAD; this campaign makes no native-memory-safety claim.
chmod -x "$OUT/receipt_boundary.pkg"
cat > "$OUT/receipt_boundary" <<'SH'
#!/bin/sh
# LLVMFuzzerTestOneInput for fuzzer detection.
set -eu
this_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
chmod +x "$this_dir/receipt_boundary.pkg"
exec "$this_dir/receipt_boundary.pkg" "$@"
SH
chmod +x "$OUT/receipt_boundary"

cat > "$OUT/receipt_boundary.options" <<'OPTIONS'
[libfuzzer]
max_len = 16384
timeout = 10
rss_limit_mb = 1024
OPTIONS
