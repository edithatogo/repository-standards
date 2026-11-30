#!/usr/bin/env bash
# Prepare the published Scout model and the Archive runtime for the isolated job.
set -euo pipefail
[[ "$#" = 2 ]] || exit 2
archive_root="$1"
destination="$2"
[[ "$archive_root" = /* && "$destination" = /* && ! -e "$destination" && ! -L "$destination" ]] || exit 2
(
  cd -- "$archive_root"
  sha256sum --check <<'SUMS'
2b0dcf7d3148e710a7661a929441d2e563ced671187917d02a49dc3d5beb51b1  portable/model-lock.json
ddfc8c809ab83859a0bebf8b39926e9ab3060014d0aed79cef12412febb68ddc  portable/provision_models.py
SUMS
  python -I portable/provision_models.py --output "$destination" --roles scout --attempts 2
  python -I portable/provision_models.py --output "$destination" --roles scout --audit
)
download="$(mktemp -d)"
trap 'rm -rf -- "$download"' EXIT
curl --proto '=https' --proto-redir '=https' --retry 2 --max-time 180 --fail --silent --show-error \
  --location --output "$download/llama.tar.gz" \
  https://github.com/ggml-org/llama.cpp/releases/download/b10819/llama-b10819-bin-ubuntu-x64.tar.gz
(
  cd -- "$download"
  echo 'bff96585dfa126d2bc915367b3735982a5e67ddf887138a7c6e9d7cc9b438146  llama.tar.gz' | sha256sum --check
)
python -I - "$destination" "$download/llama.tar.gz" <<'PY'
import hashlib
import json
from pathlib import Path
import sys
import tarfile

destination, archive = map(Path, sys.argv[1:])
with tarfile.open(archive) as opened:
    opened.extractall(destination, filter="data")
paths = {"llama": "llama-b10819/llama-cli", "scout": "scout/qwen2.5-1.5b-instruct-q4_k_m.gguf"}
assets = {}
for name, relative in paths.items():
    path = destination / relative
    if not path.is_file() or not path.resolve().is_relative_to(destination):
        raise SystemExit(2)
    with path.open("rb") as stream:
        assets[name] = {"path": relative, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}
if assets["scout"]["sha256"] != "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e":
    raise SystemExit(2)
with (destination / "manifest.json").open("x", encoding="utf-8") as output:
    json.dump({"assets": assets}, output, indent=2)
    output.write("\n")
PY
chmod -R a+rX -- "$destination"
