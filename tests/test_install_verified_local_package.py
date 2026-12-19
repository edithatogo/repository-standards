"""Pure-stdlib unit tests for verified local package installation and policy-gate hash pinning."""

from __future__ import annotations

import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

import install_verified_local_package as installer


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "install_verified_local_package.py"
POLICY_GATE_WORKFLOW = ROOT / ".github" / "workflows" / "policy-gate.yml"

PINNED_COMMIT = "ae72bcc2c39e2ea91319af5b11e29d69547ec987"
PINNED_TREE = "4adecb12e4d7957de24d6479dd5b721c35e892a0"
PINNED_PACKAGE_SHA256 = "eca6c7fecab654ffbcbdf0784b75be6768709c1d5f1ec86f319c52ebf9f948fa"

PIP_INSTALL_RE = re.compile(r"(?:^|\s)(?:pip3?(?:\.\d+)*|-m\s+pip)\s+install\b")
RUN_KEY_RE = re.compile(r"^(?P<indent>\s*)(?:-\s+)?run:\s*(?P<rest>.*)$")


def _extract_run_blocks(workflow_text: str) -> list[str]:
    """Extract YAML step `run:` scripts using only the Python standard library."""
    lines = workflow_text.splitlines()
    blocks: list[str] = []
    idx = 0
    while idx < len(lines):
        match = RUN_KEY_RE.match(lines[idx])
        if not match:
            idx += 1
            continue
        base_indent = len(match.group("indent"))
        rest = match.group("rest").strip()
        if rest in {"|", "|-", "|+", ">", ">-", ">+"}:
            idx += 1
            body: list[str] = []
            block_indent: int | None = None
            while idx < len(lines):
                line = lines[idx]
                if not line.strip():
                    body.append("")
                    idx += 1
                    continue
                cur_indent = len(line) - len(line.lstrip(" "))
                if cur_indent <= base_indent:
                    break
                if block_indent is None:
                    block_indent = cur_indent
                body.append(line[min(block_indent, cur_indent):])
                idx += 1
            blocks.append("\n".join(body))
        else:
            blocks.append(rest)
            idx += 1
    return blocks


def _find_unhashed_pip_installs(workflow_text: str) -> list[str]:
    """Return shell commands invoking `pip install` without `--require-hashes`."""
    unhashed: list[str] = []
    for block in _extract_run_blocks(workflow_text):
        joined = re.sub(r"\\\n\s*", " ", block)
        for line in joined.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            for segment in re.split(r"(?:&&|\|\||;)", stripped):
                cmd = segment.strip()
                if PIP_INSTALL_RE.search(cmd) and "--require-hashes" not in cmd:
                    unhashed.append(cmd)
    return unhashed


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    return proc.stdout.strip()


def _create_fixture_package_repo(
    root: Path,
    *,
    dependencies_line: str = "dependencies = []",
) -> tuple[Path, str, str, str]:
    repo = root / "pkg-repo"
    pkg_dir = repo / "src" / "sample_contract"
    pkg_dir.mkdir(parents=True)
    pyproject = (
        '[build-system]\n'
        'requires = ["setuptools>=68"]\n'
        'build-backend = "setuptools.build_meta"\n\n'
        '[project]\n'
        'name = "sample-contract"\n'
        'version = "0.2.0"\n'
        'description = "Fixture pure-stdlib contract package"\n'
        'requires-python = ">=3.11"\n'
        f'{dependencies_line}\n\n'
        '[project.scripts]\n'
        'sample-contract-cli = "sample_contract.core:main"\n\n'
        '[tool.setuptools.packages.find]\n'
        'where = ["src"]\n'
    )
    (repo / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    (pkg_dir / "__init__.py").write_text('__version__ = "0.2.0"\n', encoding="utf-8")
    (pkg_dir / "core.py").write_text(
        "def answer() -> int:\n    return 42\n\ndef main() -> int:\n    return 0\n",
        encoding="utf-8",
    )
    (pkg_dir / "py.typed").write_bytes(b"")

    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "ci-fixture")
    _git(repo, "config", "user.email", "fixture@example.invalid")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "Add fixture package")

    commit_sha = _git(repo, "rev-parse", "--verify", "HEAD^{commit}")
    tree_sha = _git(repo, "rev-parse", "--verify", "HEAD^{tree}")
    pyproject_bytes = (repo / "pyproject.toml").read_bytes()
    pkg_files = [
        (p.relative_to(repo), p.read_bytes())
        for p in sorted(pkg_dir.rglob("*"))
        if p.is_file()
    ]
    pkg_sha256 = installer.compute_canonical_package_sha256(pyproject_bytes, pkg_files)
    return repo, commit_sha, tree_sha, pkg_sha256


class InstallVerifiedLocalPackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="verified-local-pkg-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.target = self.root / "site-packages"
        self.target.mkdir()

    def _run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(SCRIPT), *args],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def test_installs_verified_pure_python_package_with_dist_info_and_record(self):
        repo, commit_sha, tree_sha, pkg_sha256 = _create_fixture_package_repo(self.root)
        proc = self._run_cli(
            "--source", str(repo),
            "--expected-commit", commit_sha,
            "--expected-tree", tree_sha,
            "--expected-package-sha256", pkg_sha256,
            "--target", str(self.target),
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        receipt = json.loads(proc.stdout)
        self.assertEqual(receipt["status"], "installed")
        self.assertEqual(receipt["distribution"], "sample-contract")
        self.assertEqual(receipt["version"], "0.2.0")
        self.assertEqual(receipt["packages"], ["sample_contract"])
        self.assertEqual(receipt["commit"], commit_sha)
        self.assertEqual(receipt["tree"], tree_sha)
        self.assertEqual(receipt["package_sha256"], pkg_sha256)
        self.assertEqual(receipt["verified_files"], 7)

        dists = list(importlib.metadata.distributions(path=[str(self.target)]))
        self.assertEqual([(d.metadata["Name"], d.version) for d in dists], [("sample-contract", "0.2.0")])
        self.assertTrue((self.target / "sample_contract" / "core.py").is_file())
        self.assertTrue((self.target / "sample_contract-0.2.0.dist-info" / "RECORD").is_file())

        probe = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                "-c",
                "import sys; sys.path.insert(0, sys.argv[1]); "
                "from sample_contract.core import answer; assert answer() == 42",
                str(self.target),
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(probe.returncode, 0, probe.stderr)

    def test_rejects_commit_tree_and_package_digest_mismatches_fail_closed(self):
        repo, commit_sha, tree_sha, pkg_sha256 = _create_fixture_package_repo(self.root)
        cases = [
            ("commit_mismatch", "0" * 40, tree_sha, pkg_sha256),
            ("tree_mismatch", commit_sha, "0" * 40, pkg_sha256),
            ("package_sha256_mismatch", commit_sha, tree_sha, "0" * 64),
        ]
        for expected_reason, commit_arg, tree_arg, sha_arg in cases:
            with self.subTest(case=expected_reason):
                proc = self._run_cli(
                    "--source", str(repo),
                    "--expected-commit", commit_arg,
                    "--expected-tree", tree_arg,
                    "--expected-package-sha256", sha_arg,
                    "--target", str(self.target),
                )
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                receipt = json.loads(proc.stdout)
                self.assertEqual(receipt["status"], "held")
                self.assertEqual(receipt["reason"], expected_reason)
                self.assertEqual(list(self.target.iterdir()), [])

    def test_rejects_dirty_working_tree_untracked_files_and_symlinks(self):
        repo, commit_sha, tree_sha, pkg_sha256 = _create_fixture_package_repo(self.root)

        # Untracked file fails closed.
        extra = repo / "src" / "sample_contract" / "injected.py"
        extra.write_text("X = 1\n", encoding="utf-8")
        proc = self._run_cli(
            "--source", str(repo),
            "--expected-commit", commit_sha,
            "--expected-tree", tree_sha,
            "--expected-package-sha256", pkg_sha256,
            "--target", str(self.target),
        )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout)["reason"], "dirty_working_tree")
        self.assertEqual(list(self.target.iterdir()), [])
        extra.unlink()

        # Symlink source directory fails closed.
        linked_repo = self.root / "linked-repo"
        linked_repo.symlink_to(repo, target_is_directory=True)
        proc = self._run_cli(
            "--source", str(linked_repo),
            "--expected-commit", commit_sha,
            "--expected-tree", tree_sha,
            "--expected-package-sha256", pkg_sha256,
            "--target", str(self.target),
        )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout)["reason"], "invalid_source_directory")
        self.assertEqual(list(self.target.iterdir()), [])

    def test_rejects_external_dependencies_and_duplicate_install(self):
        dep_root = self.root / "dep-case"
        dep_root.mkdir()
        repo, commit_sha, tree_sha, pkg_sha256 = _create_fixture_package_repo(
            dep_root,
            dependencies_line='dependencies = ["requests>=2.0"]',
        )
        proc = self._run_cli(
            "--source", str(repo),
            "--expected-commit", commit_sha,
            "--expected-tree", tree_sha,
            "--expected-package-sha256", pkg_sha256,
            "--target", str(self.target),
        )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout)["reason"], "external_dependencies_not_allowed")
        self.assertEqual(list(self.target.iterdir()), [])

        clean_root = self.root / "clean-case"
        clean_root.mkdir()
        clean_repo, c_sha, t_sha, p_sha = _create_fixture_package_repo(clean_root)
        first = self._run_cli(
            "--source", str(clean_repo),
            "--expected-commit", c_sha,
            "--expected-tree", t_sha,
            "--expected-package-sha256", p_sha,
            "--target", str(self.target),
        )
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        second = self._run_cli(
            "--source", str(clean_repo),
            "--expected-commit", c_sha,
            "--expected-tree", t_sha,
            "--expected-package-sha256", p_sha,
            "--target", str(self.target),
        )
        self.assertEqual(second.returncode, 2)
        self.assertEqual(json.loads(second.stdout)["reason"], "destination_already_exists")

    def test_policy_gate_workflow_has_zero_unhashed_pip_installs(self):
        # Negative control: detector catches unpinned local pip install.
        synthetic = (
            "jobs:\n"
            "  policy-gate:\n"
            "    steps:\n"
            "      - name: Bad step\n"
            "        run: |\n"
            "          python -m pip install --no-index --no-deps ./.generated/native-decision-runtime\n"
        )
        self.assertEqual(len(_find_unhashed_pip_installs(synthetic)), 1)

        raw = POLICY_GATE_WORKFLOW.read_text(encoding="utf-8")
        self.assertEqual(
            _find_unhashed_pip_installs(raw),
            [],
            "policy-gate.yml must have zero pip install commands lacking --require-hashes",
        )
        self.assertIn(f"ref: {PINNED_COMMIT}", raw)
        self.assertIn(
            f'test "$(git -C .generated/native-decision-runtime rev-parse HEAD)" = {PINNED_COMMIT}',
            raw,
        )
        self.assertIn("python -I -B scripts/install_verified_local_package.py", raw)
        self.assertIn(f"--expected-commit {PINNED_COMMIT}", raw)
        self.assertIn(f"--expected-tree {PINNED_TREE}", raw)
        self.assertIn(f"--expected-package-sha256 {PINNED_PACKAGE_SHA256}", raw)
        self.assertIn("python -m pip check", raw)


if __name__ == "__main__":
    unittest.main()
