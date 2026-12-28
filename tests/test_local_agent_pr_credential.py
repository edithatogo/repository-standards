"""Unit and integration tests for scripts/local_agent_pr_credential.py."""

from __future__ import annotations

import hashlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import local_agent_pr_credential as pr_cred

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "local-agent-pr-writer-app.json"
SCRIPT_PATH = ROOT / "scripts" / "local_agent_pr_credential.py"

NOW = datetime(2026, 12, 28, 3, 0, tzinfo=UTC)
SYNTHETIC_TOKEN = "ghs_syntheticPrWriterToken12345"
SYNTHETIC_KEY = "synthetic-pr-writer-private-key"
REPO_FULL = "example-owner/sample-repo"
REPO_ID = 202


def _base_env() -> dict[str, str]:
    return {
        "LOCAL_AGENT_PR_APP_ID": "99",
        "LOCAL_AGENT_PR_APP_INSTALLATION_ID": "188",
        "LOCAL_AGENT_PR_APP_PRIVATE_KEY": SYNTHETIC_KEY,
        "GITHUB_REPOSITORY": REPO_FULL,
        "GITHUB_REPOSITORY_ID": str(REPO_ID),
        "GITHUB_ACTIONS": "true",
        "ESTATE_AUDIT_APP_ID": "41",
        "ESTATE_AUDIT_INSTALLATION_ID": "73",
        "ESTATE_AUDIT_APP_PRIVATE_KEY": "audit-key",
        "ESTATE_AUDIT_TOKEN": "audit-token",
        "ESTATE_AUDIT_REPOSITORY_IDS": "[202]",
        "GH_PAT": "pat-secret",
        "GH_TOKEN": "unrelated-gh-token",
        "GITHUB_TOKEN": "default-job-token",
    }


def _app_responses(*, private: bool = False, selection: str = "selected") -> list[dict | None]:
    return [
        {
            "id": 99,
            "owner": {"login": "example-owner"},
            "permissions": dict(pr_cred.PR_WRITER_PERMISSIONS),
        },
        {
            "id": 188,
            "app_id": 99,
            "account": {"login": "example-owner"},
            "permissions": dict(pr_cred.PR_WRITER_PERMISSIONS),
            "suspended_at": None,
            "repository_selection": selection,
        },
        {
            "token": SYNTHETIC_TOKEN,
            "expires_at": (NOW + timedelta(hours=1)).isoformat(),
            "permissions": dict(pr_cred.PR_WRITER_PERMISSIONS),
            "repository_selection": "selected",
            "repositories": [
                {
                    "id": REPO_ID,
                    "full_name": REPO_FULL,
                    "owner": {"login": "example-owner"},
                    "private": private,
                }
            ],
        },
        None,
    ]


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env.update(
        GIT_AUTHOR_NAME="Tester",
        GIT_AUTHOR_EMAIL="tester@example.invalid",
        GIT_COMMITTER_NAME="Tester",
        GIT_COMMITTER_EMAIL="tester@example.invalid",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL="/dev/null",
        GIT_TERMINAL_PROMPT="0",
    )
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )


def _create_repo_and_remote(root: Path) -> tuple[Path, Path, str]:
    remote = root / "remote.git"
    work = root / "work"
    remote.mkdir()
    work.mkdir()
    _git(remote, "init", "--bare", "--initial-branch=main")
    _git(work, "init", "--initial-branch=main")
    (work / "README.md").write_text("# Sample Repo\n", encoding="utf-8")
    _git(work, "add", "README.md")
    _git(work, "commit", "-m", "initial")
    _git(work, "remote", "add", "origin", f"file://{remote}")
    _git(work, "push", "-u", "origin", "main")
    base_sha = _git(work, "rev-parse", "HEAD").stdout.strip()
    return work, remote, base_sha


def _make_patch(work: Path, rel_path: str, content: str, *, mode: str = "100644") -> tuple[bytes, str]:
    target = work / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    if mode == "120000":
        os.symlink(content, target)
    else:
        target.write_text(content, encoding="utf-8")
    _git(work, "add", "--", rel_path)
    diff = subprocess.run(
        ["git", "diff", "--cached", "--binary", "--", rel_path],
        cwd=str(work),
        capture_output=True,
        check=True,
    ).stdout
    _git(work, "reset", "--hard", "HEAD")
    _git(work, "clean", "-fd")
    return diff, hashlib.sha256(diff).hexdigest()


def _write_gh_stub(
    path: Path,
    log_path: Path,
    *,
    repo_meta: dict | None = None,
    pr_exit: int = 0,
    pr_url: str = f"https://github.com/{REPO_FULL}/pull/42",
) -> Path:
    meta = (
        {
            "id": REPO_ID,
            "full_name": REPO_FULL,
            "owner": {"login": "example-owner"},
            "archived": False,
            "disabled": False,
            "has_pull_requests": True,
            "private": False,
        }
        if repo_meta is None
        else repo_meta
    )
    script = f"""#!{sys.executable}
import json, os, sys
from pathlib import Path

args = sys.argv[1:]
stdin_text = sys.stdin.read() if args[:2] == ["pr", "create"] else ""
log_file = Path({str(log_path)!r})
records = json.loads(log_file.read_text()) if log_file.exists() else []
records.append({{
    "args": args,
    "stdin": stdin_text,
    "env_present": sorted(k for k in {list(pr_cred.SENSITIVE_ENV)!r} if k in os.environ),
    "gh_token": os.environ.get("GH_TOKEN", ""),
}})
log_file.write_text(json.dumps(records))
if args[:1] == ["api"]:
    sys.stdout.write(json.dumps({meta!r}))
    raise SystemExit(0)
if args[:2] == ["pr", "create"]:
    if {pr_exit!r} == 0:
        sys.stdout.write({pr_url!r} + "\\n")
    raise SystemExit({pr_exit!r})
if args[:3] == ["auth", "git-credential", "get"]:
    raise SystemExit(0)
raise SystemExit(1)
"""
    path.write_text(script, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


class PrWriterConfigAndScopeTests(unittest.TestCase):
    def test_reviewed_registration_config_matches_enforced_permissions(self) -> None:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        self.assertEqual(config["name"], "edithatogo-local-agent-pr-writer")
        self.assertEqual(config["permissions"], pr_cred.PR_WRITER_PERMISSIONS)
        self.assertIs(config["public"], False)
        self.assertIs(config["webhooks_enabled"], False)
        self.assertEqual(config["repository_selection"], "selected")
        for forbidden in ("workflows", "administration", "issues", "security_events", "vulnerability_alerts"):
            self.assertNotIn(forbidden, config["permissions"])

    def test_parse_scope_valid_and_rejects_audit_identity_reuse(self) -> None:
        env = _base_env()
        secrets = {key: env.pop(key, "") for key in pr_cred.SENSITIVE_ENV}
        scope, repo, repo_id = pr_cred.parse_pr_writer_scope(env, secrets)
        self.assertEqual(scope.app_id, 99)
        self.assertEqual(scope.installation_id, 188)
        self.assertEqual(scope.owner, "example-owner")
        self.assertEqual(scope.repository_ids, (REPO_ID,))
        self.assertEqual(scope.installation_selection, "selected")
        self.assertEqual(repo, REPO_FULL)
        self.assertEqual(repo_id, REPO_ID)

        for field, value in (
            ("ESTATE_AUDIT_APP_ID", "99"),
            ("ESTATE_AUDIT_INSTALLATION_ID", "188"),
        ):
            with self.subTest(reused=field):
                bad_env = dict(env, **{field: value})
                with self.assertRaises(pr_cred.CredentialError) as ctx:
                    pr_cred.parse_pr_writer_scope(bad_env, secrets)
                self.assertEqual(str(ctx.exception), "pr_writer_app_reuses_audit_identity")

    def test_parse_scope_rejects_malformed_inputs(self) -> None:
        cases = [
            ("LOCAL_AGENT_PR_APP_ID", "0", "pr_writer_identity_unconfigured"),
            ("LOCAL_AGENT_PR_APP_INSTALLATION_ID", "abc", "pr_writer_identity_unconfigured"),
            ("GITHUB_REPOSITORY", "bad/..", "pr_writer_repository_invalid"),
            ("GITHUB_REPOSITORY_ID", "-5", "pr_writer_repository_invalid"),
            ("LOCAL_AGENT_PR_OWNER", "other-owner", "pr_writer_owner_mismatch"),
            ("LOCAL_AGENT_PR_APP_INSTALLATION_SELECTION", "org", "pr_writer_installation_selection_invalid"),
        ]
        for key, bad_val, expected in cases:
            with self.subTest(key=key, bad_val=bad_val):
                env = _base_env()
                secrets = {k: env.pop(k, "") for k in pr_cred.SENSITIVE_ENV}
                env[key] = bad_val
                with self.assertRaises(pr_cred.CredentialError) as ctx:
                    pr_cred.parse_pr_writer_scope(env, secrets)
                self.assertEqual(str(ctx.exception), expected)

        env = _base_env()
        secrets = {k: env.pop(k, "") for k in pr_cred.SENSITIVE_ENV}
        secrets["LOCAL_AGENT_PR_APP_PRIVATE_KEY"] = ""
        with self.assertRaises(pr_cred.CredentialError) as ctx:
            pr_cred.parse_pr_writer_scope(env, secrets)
        self.assertEqual(str(ctx.exception), "pr_writer_key_unconfigured")


class PrWriterIdentityAndTokenTests(unittest.TestCase):
    def _scope(self, selection: str = "selected"):
        env = _base_env()
        secrets = {k: env.pop(k, "") for k in pr_cred.SENSITIVE_ENV}
        env["LOCAL_AGENT_PR_APP_INSTALLATION_SELECTION"] = selection
        return pr_cred.parse_pr_writer_scope(env, secrets)

    def test_verify_identity_accepts_exact_and_rejects_drift(self) -> None:
        scope, _, _ = self._scope()
        api = Mock()
        api.request.side_effect = _app_responses()[:2]
        pr_cred.verify_pr_writer_identity(api, "jwt", scope)

        bad_perms = (
            dict(pr_cred.PR_WRITER_PERMISSIONS, workflows="write"),
            dict(pr_cred.PR_WRITER_PERMISSIONS, issues="write"),
            dict(pr_cred.PR_WRITER_PERMISSIONS, administration="read"),
            dict(pr_cred.PR_WRITER_PERMISSIONS, security_events="read"),
            dict(pr_cred.PR_WRITER_PERMISSIONS, contents="read"),
            dict(pr_cred.PR_WRITER_PERMISSIONS, pull_requests="read"),
        )
        for idx, perm in enumerate(bad_perms):
            with self.subTest(idx=idx, perm=perm):
                rows = _app_responses()[:2]
                rows[idx % 2]["permissions"] = perm
                bad_api = Mock()
                bad_api.request.side_effect = rows
                with self.assertRaises(pr_cred.CredentialError):
                    pr_cred.verify_pr_writer_identity(bad_api, "jwt", scope)

        for idx, field, value in (
            (0, "id", 100),
            (0, "owner", {"login": "wrong"}),
            (1, "id", 189),
            (1, "app_id", 100),
            (1, "account", {"login": "wrong"}),
            (1, "suspended_at", "2026-12-01T00:00:00Z"),
            (1, "repository_selection", "all"),
        ):
            with self.subTest(idx=idx, field=field):
                rows = _app_responses()[:2]
                rows[idx][field] = value
                bad_api = Mock()
                bad_api.request.side_effect = rows
                with self.assertRaises(pr_cred.CredentialError):
                    pr_cred.verify_pr_writer_identity(bad_api, "jwt", scope)

    def test_token_context_enforces_scope_visibility_and_always_revokes(self) -> None:
        scope, repo, _ = self._scope()
        api = Mock()
        api.request.side_effect = _app_responses()
        with (
            self.assertRaises(RuntimeError),
            pr_cred.pr_writer_token(scope, repo, api=api, signer=Mock(return_value="jwt"), now=NOW) as tok,
        ):
            self.assertEqual(tok, SYNTHETIC_TOKEN)
            raise RuntimeError("boom")
        self.assertEqual(api.request.call_args_list[-1].args, ("DELETE", "/installation/token", SYNTHETIC_TOKEN, 204))

    def test_token_context_revokes_on_private_or_repo_mismatch(self) -> None:
        scope, repo, _ = self._scope()

        rows = _app_responses(private=True)
        api = Mock()
        api.request.side_effect = rows
        with (
            self.assertRaises(pr_cred.CredentialError) as ctx,
            pr_cred.pr_writer_token(scope, repo, api=api, signer=Mock(return_value="jwt"), now=NOW),
        ):
            self.fail("must refuse private repository")
        self.assertEqual(str(ctx.exception), "pr_writer_private_repository_refused")
        self.assertEqual(api.request.call_args_list[-1].args[0], "DELETE")

        # allow_private=True permits private repository and still revokes.
        api_priv = Mock()
        api_priv.request.side_effect = _app_responses(private=True)
        with pr_cred.pr_writer_token(
            scope, repo, allow_private=True, api=api_priv, signer=Mock(return_value="jwt"), now=NOW
        ) as tok:
            self.assertEqual(tok, SYNTHETIC_TOKEN)
        self.assertEqual(api_priv.request.call_args_list[-1].args[0], "DELETE")

        rows_mismatch = _app_responses()
        rows_mismatch[2]["repositories"][0]["full_name"] = "example-owner/other-repo"
        api_mm = Mock()
        api_mm.request.side_effect = rows_mismatch
        with (
            self.assertRaises(pr_cred.CredentialError) as ctx,
            pr_cred.pr_writer_token(scope, repo, api=api_mm, signer=Mock(return_value="jwt"), now=NOW),
        ):
            self.fail("must refuse full_name mismatch")
        self.assertEqual(str(ctx.exception), "pr_writer_token_repository_mismatch")
        self.assertEqual(api_mm.request.call_args_list[-1].args[0], "DELETE")


class PrWriterPublishIntegrationTests(unittest.TestCase):
    def _scope(self):
        env = _base_env()
        secrets = {k: env.pop(k, "") for k in pr_cred.SENSITIVE_ENV}
        return pr_cred.parse_pr_writer_scope(env, secrets)

    def test_publish_pr_happy_path_pushes_and_opens_pr_cleanly(self) -> None:
        scope, repo, repo_id = self._scope()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, remote, base_sha = _create_repo_and_remote(root)
            patch_bytes, patch_sha = _make_patch(work, "README.md", "# Sample Repo\nUpdated.\n")
            patch_file = root / "candidate.patch"
            patch_file.write_bytes(patch_bytes)

            log_path = root / "gh-calls.json"
            gh_stub = _write_gh_stub(root / "gh", log_path)
            api = Mock()
            api.request.side_effect = _app_responses()

            with patch.dict(os.environ, _base_env(), clear=False):
                result = pr_cred.publish_pr(
                    scope,
                    repo,
                    repo_id,
                    repo_dir=work,
                    patch_file=patch_file,
                    expected_base_sha=base_sha,
                    expected_patch_sha256=patch_sha,
                    base_branch="main",
                    branch_name="agent/maintenance-fix-1",
                    title="chore(maintenance): sample update",
                    body="Automated local maintenance body.\n",
                    default_branch="main",
                    api=api,
                    signer=Mock(return_value="jwt"),
                    now=NOW,
                    gh_executable=str(gh_stub),
                )

            self.assertEqual(result["status"], "created")
            self.assertEqual(result["branch"], "agent/maintenance-fix-1")
            self.assertEqual(result["patch_sha256"], patch_sha)
            self.assertEqual(result["pr_url"], f"https://github.com/{REPO_FULL}/pull/42")

            remote_sha = _git(remote, "rev-parse", "refs/heads/agent/maintenance-fix-1").stdout.strip()
            self.assertEqual(remote_sha, result["commit_sha"])
            self.assertEqual(api.request.call_args_list[-1].args, ("DELETE", "/installation/token", SYNTHETIC_TOKEN, 204))

            gh_calls = json.loads(log_path.read_text())
            self.assertEqual(len(gh_calls), 2)
            self.assertEqual(gh_calls[0]["args"], ["api", f"repos/{REPO_FULL}"])
            self.assertEqual(gh_calls[1]["args"][:2], ["pr", "create"])
            self.assertIn("--body-file", gh_calls[1]["args"])
            self.assertEqual(gh_calls[1]["args"][gh_calls[1]["args"].index("--body-file") + 1], "-")
            self.assertEqual(gh_calls[1]["stdin"], "Automated local maintenance body.\n")
            for call in gh_calls:
                self.assertEqual(call["env_present"], ["GH_TOKEN"])
                self.assertEqual(call["gh_token"], SYNTHETIC_TOKEN)
                self.assertNotIn(SYNTHETIC_TOKEN, " ".join(call["args"]))

    def test_pre_mint_failures_never_mint_token_and_keep_worktree_clean(self) -> None:
        scope, repo, repo_id = self._scope()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, _, base_sha = _create_repo_and_remote(root)
            valid_bytes, valid_sha = _make_patch(work, "README.md", "# Sample Repo\nOK.\n")
            valid_patch = root / "valid.patch"
            valid_patch.write_bytes(valid_bytes)

            # Invalid branch names and default-branch collisions
            for bad_branch in ("main", "feat/x", "../bad", "agent/maintenance-UPPER"):
                with self.subTest(bad_branch=bad_branch):
                    api = Mock()
                    with self.assertRaises(pr_cred.CredentialError):
                        pr_cred.publish_pr(
                            scope,
                            repo,
                            repo_id,
                            repo_dir=work,
                            patch_file=valid_patch,
                            expected_base_sha=base_sha,
                            expected_patch_sha256=valid_sha,
                            base_branch="main",
                            branch_name=bad_branch,
                            title="valid title",
                            body="body",
                            default_branch="main",
                            api=api,
                            signer=Mock(),
                        )
                    self.assertEqual(api.request.call_count, 0)

            # Digest mismatch, empty patch, symlinked patch
            empty_patch = root / "empty.patch"
            empty_patch.write_bytes(b"")
            symlink_patch = root / "link.patch"
            os.symlink(valid_patch, symlink_patch)
            for p_file, p_sha in (
                (valid_patch, "0" * 64),
                (empty_patch, hashlib.sha256(b"").hexdigest()),
                (symlink_patch, valid_sha),
            ):
                with self.subTest(patch=p_file.name):
                    api = Mock()
                    with self.assertRaises(pr_cred.CredentialError):
                        pr_cred.publish_pr(
                            scope,
                            repo,
                            repo_id,
                            repo_dir=work,
                            patch_file=p_file,
                            expected_base_sha=base_sha,
                            expected_patch_sha256=p_sha,
                            base_branch="main",
                            branch_name="agent/maintenance-fix-2",
                            title="valid title",
                            body="body",
                            api=api,
                            signer=Mock(),
                        )
                    self.assertEqual(api.request.call_count, 0)

            # Wrong base SHA and dirty worktree
            api = Mock()
            with self.assertRaises(pr_cred.CredentialError) as ctx:
                pr_cred.publish_pr(
                    scope,
                    repo,
                    repo_id,
                    repo_dir=work,
                    patch_file=valid_patch,
                    expected_base_sha="f" * 40,
                    expected_patch_sha256=valid_sha,
                    base_branch="main",
                    branch_name="agent/maintenance-fix-3",
                    title="valid title",
                    body="body",
                    api=api,
                    signer=Mock(),
                )
            self.assertEqual(str(ctx.exception), "pr_writer_base_sha_mismatch")
            self.assertEqual(api.request.call_count, 0)

            (work / "dirty.txt").write_text("dirty\n", encoding="utf-8")
            with self.assertRaises(pr_cred.CredentialError) as ctx:
                pr_cred.publish_pr(
                    scope,
                    repo,
                    repo_id,
                    repo_dir=work,
                    patch_file=valid_patch,
                    expected_base_sha=base_sha,
                    expected_patch_sha256=valid_sha,
                    base_branch="main",
                    branch_name="agent/maintenance-fix-3",
                    title="valid title",
                    body="body",
                    api=api,
                    signer=Mock(),
                )
            self.assertEqual(str(ctx.exception), "pr_writer_dirty_worktree")
            (work / "dirty.txt").unlink()

            # Protected paths, symlink mode 120000, diff line budget exceeded
            for label, rel, content, mode, max_lines, expected_err in (
                ("workflow", ".github/workflows/ci.yml", "name: ci\n", "100644", 800, "pr_writer_protected_path_blocked"),
                ("action", ".github/actions/a/action.yml", "name: a\n", "100644", 800, "pr_writer_protected_path_blocked"),
                ("security", "SECURITY.md", "# sec\n", "100644", 800, "pr_writer_protected_path_blocked"),
                ("codeowners", "CODEOWNERS", "* @me\n", "100644", 800, "pr_writer_protected_path_blocked"),
                ("symlink", "link.txt", "README.md", "120000", 800, "pr_writer_forbidden_file_mode"),
                ("budget", "notes.txt", "a\nb\nc\n", "100644", 2, "pr_writer_diff_too_large"),
            ):
                with self.subTest(case=label):
                    bad_bytes, bad_sha = _make_patch(work, rel, content, mode=mode)
                    bad_patch = root / f"{label}.patch"
                    bad_patch.write_bytes(bad_bytes)
                    api = Mock()
                    with self.assertRaises(pr_cred.CredentialError) as ctx:
                        pr_cred.publish_pr(
                            scope,
                            repo,
                            repo_id,
                            repo_dir=work,
                            patch_file=bad_patch,
                            expected_base_sha=base_sha,
                            expected_patch_sha256=bad_sha,
                            base_branch="main",
                            branch_name=f"agent/maintenance-{label}",
                            title="valid title",
                            body="body",
                            max_diff_lines=max_lines,
                            api=api,
                            signer=Mock(),
                        )
                    self.assertEqual(str(ctx.exception), expected_err)
                    self.assertEqual(api.request.call_count, 0)
                    self.assertEqual(_git(work, "status", "--porcelain").stdout, "")

    def test_post_mint_remote_guards_always_revoke_token(self) -> None:
        scope, repo, repo_id = self._scope()
        bad_metas = [
            {"id": repo_id, "full_name": repo, "owner": {"login": "example-owner"}, "archived": True, "disabled": False, "has_pull_requests": True, "private": False},
            {"id": repo_id, "full_name": repo, "owner": {"login": "example-owner"}, "archived": False, "disabled": False, "has_pull_requests": True, "private": True},
            {"id": 999, "full_name": repo, "owner": {"login": "example-owner"}, "archived": False, "disabled": False, "has_pull_requests": True, "private": False},
            {"id": repo_id, "full_name": repo, "owner": {"login": "example-owner"}, "archived": False, "disabled": False, "has_pull_requests": False, "private": False},
        ]
        for idx, meta in enumerate(bad_metas):
            with self.subTest(bad_meta=idx), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                work, _, base_sha = _create_repo_and_remote(root)
                patch_bytes, patch_sha = _make_patch(work, "README.md", "# Sample Repo\nMeta.\n")
                patch_file = root / "p.patch"
                patch_file.write_bytes(patch_bytes)
                gh_stub = _write_gh_stub(root / "gh", root / "gh.json", repo_meta=meta)
                api = Mock()
                api.request.side_effect = _app_responses()
                with self.assertRaises(pr_cred.CredentialError) as ctx:
                    pr_cred.publish_pr(
                        scope, repo, repo_id, repo_dir=work, patch_file=patch_file,
                        expected_base_sha=base_sha, expected_patch_sha256=patch_sha,
                        base_branch="main", branch_name="agent/maintenance-meta",
                        title="t", body="b", api=api, signer=Mock(return_value="jwt"),
                        now=NOW, gh_executable=str(gh_stub),
                    )
                self.assertEqual(str(ctx.exception), "pr_writer_live_repo_mismatch")
                self.assertEqual(api.request.call_args_list[-1].args[0], "DELETE")

        # Moved base branch on remote
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, remote, base_sha = _create_repo_and_remote(root)
            patch_bytes, patch_sha = _make_patch(work, "README.md", "# Sample Repo\nMoved.\n")
            patch_file = root / "p.patch"
            patch_file.write_bytes(patch_bytes)
            other = root / "other"
            _git(root, "clone", f"file://{remote}", str(other))
            (other / "OTHER.md").write_text("moved\n", encoding="utf-8")
            _git(other, "add", "OTHER.md")
            _git(other, "commit", "-m", "move main")
            _git(other, "push", "origin", "main")
            gh_stub = _write_gh_stub(root / "gh", root / "gh.json")
            api = Mock()
            api.request.side_effect = _app_responses()
            with self.assertRaises(pr_cred.CredentialError) as ctx:
                pr_cred.publish_pr(
                    scope, repo, repo_id, repo_dir=work, patch_file=patch_file,
                    expected_base_sha=base_sha, expected_patch_sha256=patch_sha,
                    base_branch="main", branch_name="agent/maintenance-moved",
                    title="t", body="b", api=api, signer=Mock(return_value="jwt"),
                    now=NOW, gh_executable=str(gh_stub),
                )
            self.assertEqual(str(ctx.exception), "pr_writer_remote_ref_conflict")
            self.assertEqual(api.request.call_args_list[-1].args[0], "DELETE")

        # Candidate branch already exists on remote
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, _, base_sha = _create_repo_and_remote(root)
            _git(work, "push", "origin", "HEAD:refs/heads/agent/maintenance-exists")
            patch_bytes, patch_sha = _make_patch(work, "README.md", "# Sample Repo\nExists.\n")
            patch_file = root / "p.patch"
            patch_file.write_bytes(patch_bytes)
            gh_stub = _write_gh_stub(root / "gh", root / "gh.json")
            api = Mock()
            api.request.side_effect = _app_responses()
            with self.assertRaises(pr_cred.CredentialError) as ctx:
                pr_cred.publish_pr(
                    scope, repo, repo_id, repo_dir=work, patch_file=patch_file,
                    expected_base_sha=base_sha, expected_patch_sha256=patch_sha,
                    base_branch="main", branch_name="agent/maintenance-exists",
                    title="t", body="b", api=api, signer=Mock(return_value="jwt"),
                    now=NOW, gh_executable=str(gh_stub),
                )
            self.assertEqual(str(ctx.exception), "pr_writer_remote_ref_conflict")
            self.assertEqual(api.request.call_args_list[-1].args[0], "DELETE")

        # gh pr create failure still revokes token
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, _, base_sha = _create_repo_and_remote(root)
            patch_bytes, patch_sha = _make_patch(work, "README.md", "# Sample Repo\nPrFail.\n")
            patch_file = root / "p.patch"
            patch_file.write_bytes(patch_bytes)
            gh_stub = _write_gh_stub(root / "gh", root / "gh.json", pr_exit=1)
            api = Mock()
            api.request.side_effect = _app_responses()
            with self.assertRaises(pr_cred.CredentialError) as ctx:
                pr_cred.publish_pr(
                    scope, repo, repo_id, repo_dir=work, patch_file=patch_file,
                    expected_base_sha=base_sha, expected_patch_sha256=patch_sha,
                    base_branch="main", branch_name="agent/maintenance-prfail",
                    title="t", body="b", api=api, signer=Mock(return_value="jwt"),
                    now=NOW, gh_executable=str(gh_stub),
                )
            self.assertEqual(str(ctx.exception), "pr_writer_pr_create_failed")
            self.assertEqual(api.request.call_args_list[-1].args[0], "DELETE")

    def test_publish_pr_expected_remote_ref_distinct_from_base_branch(self) -> None:
        scope, repo, repo_id = self._scope()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, remote, _ = _create_repo_and_remote(root)
            _git(work, "checkout", "-b", "feat/pr-branch")
            (work / "PR.md").write_text("pr branch\n", encoding="utf-8")
            _git(work, "add", "PR.md")
            _git(work, "commit", "-m", "pr head commit")
            _git(work, "push", "-u", "origin", "feat/pr-branch")
            pr_head_sha = _git(work, "rev-parse", "HEAD").stdout.strip()

            patch_bytes, patch_sha = _make_patch(work, "PR.md", "pr branch updated\n")
            patch_file = root / "pr.patch"
            patch_file.write_bytes(patch_bytes)

            log_path = root / "gh-calls.json"
            gh_stub = _write_gh_stub(root / "gh", log_path)
            api = Mock()
            api.request.side_effect = _app_responses()

            result = pr_cred.publish_pr(
                scope,
                repo,
                repo_id,
                repo_dir=work,
                patch_file=patch_file,
                expected_base_sha=pr_head_sha,
                expected_patch_sha256=patch_sha,
                base_branch="main",
                expected_remote_ref="feat/pr-branch",
                branch_name="agent/maintenance-triage-1",
                title="chore(maintenance): pr head fix",
                body="Fix on PR head.\n",
                default_branch="main",
                api=api,
                signer=Mock(return_value="jwt"),
                now=NOW,
                gh_executable=str(gh_stub),
            )
            self.assertEqual(result["status"], "created")
            remote_sha = _git(remote, "rev-parse", "refs/heads/agent/maintenance-triage-1").stdout.strip()
            self.assertEqual(remote_sha, result["commit_sha"])
            gh_calls = json.loads(log_path.read_text())
            self.assertEqual(gh_calls[1]["args"][gh_calls[1]["args"].index("--base") + 1], "main")
            self.assertEqual(api.request.call_args_list[-1].args[0], "DELETE")

        # Negative case: expected_remote_ref moved on remote before push
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, remote, _ = _create_repo_and_remote(root)
            _git(work, "checkout", "-b", "feat/pr-branch")
            (work / "PR.md").write_text("pr branch\n", encoding="utf-8")
            _git(work, "add", "PR.md")
            _git(work, "commit", "-m", "pr head commit")
            _git(work, "push", "-u", "origin", "feat/pr-branch")
            pr_head_sha = _git(work, "rev-parse", "HEAD").stdout.strip()

            other = root / "other"
            _git(root, "clone", f"file://{remote}", str(other))
            _git(other, "checkout", "feat/pr-branch")
            (other / "PR.md").write_text("moved pr head\n", encoding="utf-8")
            _git(other, "add", "PR.md")
            _git(other, "commit", "-m", "move pr head")
            _git(other, "push", "origin", "feat/pr-branch")

            patch_bytes, patch_sha = _make_patch(work, "PR.md", "pr branch updated\n")
            patch_file = root / "pr.patch"
            patch_file.write_bytes(patch_bytes)

            gh_stub = _write_gh_stub(root / "gh", root / "gh.json")
            api = Mock()
            api.request.side_effect = _app_responses()
            with self.assertRaises(pr_cred.CredentialError) as ctx:
                pr_cred.publish_pr(
                    scope,
                    repo,
                    repo_id,
                    repo_dir=work,
                    patch_file=patch_file,
                    expected_base_sha=pr_head_sha,
                    expected_patch_sha256=patch_sha,
                    base_branch="main",
                    expected_remote_ref="feat/pr-branch",
                    branch_name="agent/maintenance-triage-2",
                    title="t",
                    body="b",
                    default_branch="main",
                    api=api,
                    signer=Mock(return_value="jwt"),
                    now=NOW,
                    gh_executable=str(gh_stub),
                )
            self.assertEqual(str(ctx.exception), "pr_writer_remote_ref_conflict")
            self.assertEqual(api.request.call_args_list[-1].args[0], "DELETE")


class PrWriterCliTests(unittest.TestCase):
    def test_check_config_cli_happy_and_failure_paths(self) -> None:
        env = _base_env()
        api = Mock()
        api.request.side_effect = _app_responses()
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = pr_cred.run(["check-config"], env, api=api, signer=Mock(return_value="jwt"), now=NOW)
        self.assertEqual(code, 0)
        raw = buf.getvalue()
        self.assertNotIn(SYNTHETIC_TOKEN, raw)
        self.assertNotIn(SYNTHETIC_KEY, raw)
        payload = json.loads(raw)
        self.assertEqual(payload["status"], "verified")
        self.assertEqual(payload["permissions"], pr_cred.PR_WRITER_PERMISSIONS)
        self.assertFalse(any(k in env for k in pr_cred.SENSITIVE_ENV))

        err_buf = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), redirect_stdout(err_buf):
            code = pr_cred.main(["check-config"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(err_buf.getvalue()), {"error": "pr_writer_identity_unconfigured"})

    def test_isolated_minus_i_cli_smoke(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-I", str(SCRIPT_PATH), "check-config"],
            env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")},
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout), {"error": "pr_writer_identity_unconfigured"})


if __name__ == "__main__":
    unittest.main()
