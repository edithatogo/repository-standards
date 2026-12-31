#!/usr/bin/env python3
"""Rebuild reviewed local archives from verified sources; compare SHA256."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request

from audit_upstream_backport import checked_path, digest


MAX_SOURCE_BYTES = 32 * 1024 * 1024
SOURCE_PREFIXES = {
    "tar": "https://deb.debian.org/debian/pool/main/n/node-tar/node-tar_",
    "npm": "https://registry.npmjs.org/npm/-/npm-",
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def download(key, item):
    url = item["url"]
    if key not in SOURCE_PREFIXES or not url.startswith(SOURCE_PREFIXES[key]):
        raise ValueError("Unexpected reconstruction source: " + key)
    with urllib.request.build_opener(NoRedirect()).open(url, timeout=60) as response:
        data = response.read(MAX_SOURCE_BYTES + 1)
    if len(data) > MAX_SOURCE_BYTES:
        raise ValueError("Source archive too large: " + key)
    if digest(data) != item["sha256"]:
        raise ValueError("Source checksum mismatch: " + key)
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--npm-cli", type=Path, default=Path(__file__).parent / "node_modules/npm/bin/npm-cli.js")
    parser.add_argument("--output-dir", type=Path, help="Optional directory for rebuilt comparison archives")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    config = json.loads((root / "vendor/reconstruction.json").read_text())
    manifest = json.loads((root / "backport-manifest.json").read_text())
    for path, expected in manifest["evidence_files"].items():
        if digest(checked_path(root, path).read_bytes()) != expected:
            raise ValueError("Changed reconstruction evidence: " + path)
    node = shutil.which("node")
    if not node or subprocess.check_output([node, "--version"], text=True).strip() != config["node"]:
        raise ValueError("Reconstruction requires " + config["node"])
    cli = args.npm_cli.resolve()
    if subprocess.check_output([node, str(cli), "--version"], text=True).strip() != "12.2.3":
        raise ValueError("Reconstruction requires reviewed npm12.2.3")
    env = {**os.environ, "npm_config_ignore_scripts": "true", "npm_config_audit": "false", "npm_config_fund": "false"}

    def npm(*arguments, cwd):
        return subprocess.run([node, str(cli), *arguments], cwd=cwd, env=env, text=True, capture_output=True, check=True)

    with tempfile.TemporaryDirectory(prefix="repository-standards-rebuild-") as directory:
        work = Path(directory)
        downloads = {}
        for key, item in config["sources"].items():
            data = download(key, item)
            path = work / (key + ".archive")
            path.write_bytes(data)
            downloads[key] = path
        tar_source = work / "tar-source"
        with tarfile.open(downloads["tar"]) as archive:
            archive.extractall(tar_source, filter="data")
        directories = list(tar_source.iterdir())
        if len(directories) != 1 or not directories[0].is_dir():
            raise ValueError("Unexpected upstream source layout")
        source = directories[0]
        for patch in config["tar_patches"]:
            subprocess.run(["patch", "--batch", "--fuzz=0", "-p1", "-i", str(checked_path(root, patch))], cwd=source, check=True, capture_output=True)
        upstream_package = (source / "package.json").read_bytes()
        shutil.copyfile(root / "build-tools/package.json", source / "package.json")
        shutil.copyfile(root / "build-tools/package-lock.json", source / "package-lock.json")
        npm("ci", "--ignore-scripts", "--no-audit", "--no-fund", cwd=source)
        (source / "package.json").write_bytes(upstream_package)
        build_env = {**env, "PATH": str(source / "node_modules/.bin") + os.pathsep + env.get("PATH", "")}
        subprocess.run(["tshy"], cwd=source, env=build_env, check=True, capture_output=True)
        subprocess.run(["bash", "scripts/build.sh"], cwd=source, env=build_env, check=True, capture_output=True)
        shutil.copyfile(root / "vendor/tar-distribution-package.json", source / "package.json")
        for target, origin in config["tar_overlay"].items():
            output = checked_path(source, target)
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(checked_path(root, origin), output)
        out = work / "output"
        out.mkdir()
        npm("pack", "--ignore-scripts", "--json", "--pack-destination", str(out), cwd=source)
        npm_source = work / "npm-source"
        with tarfile.open(downloads["npm"]) as archive:
            members = [member for member in archive.getmembers() if "node_modules" not in Path(member.name).parts]
            archive.extractall(npm_source, members=members, filter="data")
        npm_source = npm_source / "package"
        provenance = json.loads((root / "vendor/npm-unbundled-provenance.json").read_text())
        for path, expected in provenance["unchanged_source_files"].items():
            if "sha256:" + digest(checked_path(npm_source, path).read_bytes()) != expected:
                raise ValueError("Unchanged npm source does not match: " + path)
        shutil.copyfile(root / "vendor/npm-distribution-package.json", npm_source / "package.json")
        npm("pack", "--ignore-scripts", "--json", "--pack-destination", str(out), cwd=npm_source)
        results = []
        for key in ["distribution", "npm_distribution"]:
            item = manifest[key]
            filename = item["name"].replace("@", "").replace("/", "-") + "-" + item["version"] + ".tgz"
            actual = digest((out / filename).read_bytes())
            if args.output_dir:
                args.output_dir.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(out / filename, args.output_dir / filename)
            if actual != item["sha256"]:
                def entries(path):
                    with tarfile.open(path) as archive:
                        return {m.name: {"sha256": digest(archive.extractfile(m).read()), "mode": m.mode}
                                for m in archive.getmembers() if m.isfile()}
                expected_entries = entries(checked_path(root, item["archive"]))
                actual_entries = entries(out / filename)
                changed = [name for name in set(expected_entries) | set(actual_entries)
                           if expected_entries.get(name) != actual_entries.get(name)]
                raise ValueError("Reconstructed archive differs: " + filename + " " + actual + " members=" + json.dumps(sorted(changed)))
            results.append({"archive": item["archive"], "sha256": actual})
        print(json.dumps({"reproducible": True, "artifacts": results}, indent=2))


if __name__ == "__main__":
    main()
