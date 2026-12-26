"""Check public Hub coverage, private record isolation and canonical policy."""
import json
import sys
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_download

OWNER = "edithatogo"


def validate(catalog, datasets):
    entries = catalog["datasets"]
    ids = {entry["repo_id"] for entry in entries}
    errors = []
    if len(ids) != len(entries):
        errors.append("duplicate registry IDs")
    live = {}
    for item in datasets:
        if item.private is not False or not item.id.startswith(OWNER + "/"):
            raise ValueError("Unexpected visibility or owner in public scan")
        if item.id in live or item.gated not in (False, True, "auto", "manual"):
            raise ValueError("Duplicate ID or unknown access state")
        live[item.id] = "gated" if item.gated else "public"
    public = {r["repo_id"]: r["access"] for r in entries if r["access"] != "private"}
    if not live or public != live:
        errors.append("public inventory or access mismatch")
    for entry in entries:
        target = entry["canonical_repo_id"]
        if target not in ids or (entry["access"] != "private" and target not in public):
            errors.append("invalid canonical reference")
        if entry["repo_id"] != target and entry["role"] not in catalog["policy"]["duplicates_allowed_only_for_roles"]:
            errors.append("unapproved duplicate role")
    return {
        "valid": not errors,
        "live_public_datasets": len(live),
        "registered_public_datasets": len(public),
        "unlisted": len(live.keys() - public.keys()),
        "unmatched": len(public.keys() - live.keys()),
        "errors": sorted(set(errors)),
    }


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(hf_hub_download(
        f"{OWNER}/dataset-estate-registry", "catalog.json", repo_type="dataset", token=False
    ))
    result = validate(json.loads(path.read_text(encoding="utf-8")),
                      HfApi(token=False).list_datasets(author=OWNER, expand=["private", "gated"]))
    print(json.dumps(result, indent=2))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
