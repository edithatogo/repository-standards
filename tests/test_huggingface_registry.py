"""Offline tests for the reviewed GitHub-to-Hub metadata proposal."""

import os
import unittest
from hashlib import sha256
from importlib.util import find_spec
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import huggingface_registry as bridge


class DeliveryTests(unittest.TestCase):
    def test_only_expected_workflow_and_dataset(self):
        env = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REPOSITORY": "edithatogo/repository-standards",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_WORKFLOW_REF": "edithatogo/repository-standards/.github/workflows/huggingface-registry.yml@refs/heads/main",
            "HF_OIDC_RESOURCE": "datasets/edithatogo/dataset-estate-registry",
        }
        with patch.dict(os.environ, env, clear=True):
            bridge.check_identity()
            for key, bad in (
                ("GITHUB_ACTIONS", "false"),
                ("GITHUB_REPOSITORY", "other/repo"),
                ("GITHUB_REF", "refs/heads/topic"),
                ("GITHUB_EVENT_NAME", "pull_request_target"),
                ("GITHUB_WORKFLOW_REF", "other.yml"),
                ("HF_OIDC_RESOURCE", "edithatogo"),
                ("HF_TOKEN", "dummy"),
                ("HF_OIDC_ID_TOKEN", "dummy"),
                ("HF_ENDPOINT", "https://example.org"),
            ):
                with (
                    self.subTest(key=key),
                    patch.dict(os.environ, {key: bad}),
                    self.assertRaises(ValueError),
                ):
                    bridge.check_identity()

    def test_reviewed_additions(self):
        rows = bridge.additions()
        self.assertEqual(len(rows), 31)
        self.assertEqual(sum(r["access"] == "gated" for r in rows), 1)
        self.assertTrue(all(r["status"] == "discovery_only" for r in rows))

    def test_corrupt_or_extra_files_cannot_be_proposed(self):
        for files in ({}, {"catalog.json": b"changed"}, {"other.py": b"x"}):
            with self.assertRaises(ValueError):
                bridge.verify_files(files)

    def test_moved_or_restricted_parent(self):
        api = Mock()
        for sha, private, gated in [
            ("f" * 40, False, False),
            (bridge.PARENT, True, False),
            (bridge.PARENT, False, "manual"),
        ]:
            api.repo_info.return_value = SimpleNamespace(
                sha=sha, private=private, gated=gated
            )
            with self.assertRaises(ValueError):
                bridge.check_parent(api)
        api.create_commit.assert_not_called()

    def test_snapshot_holds_on_missing_gated_or_private_registry(self):
        api = Mock()
        for rows in (
            [],
            [
                SimpleNamespace(
                    id=bridge.TARGET, sha=bridge.PARENT, private=False, gated="auto"
                )
            ],
            [
                SimpleNamespace(
                    id=bridge.TARGET, sha=bridge.PARENT, private=True, gated=False
                )
            ],
        ):
            api.list_datasets.return_value = rows
            with self.assertRaises(bridge.Hold):
                bridge.listing(api)

    def test_input_corruption_holds(self):
        with self.assertRaises(bridge.Hold):
            bridge.checked(b"corrupt", "f" * 64)

    def test_public_readback_must_match(self):
        with (
            patch.object(bridge, "read", return_value=b"moved"),
            self.assertRaises(bridge.Hold),
        ):
            bridge.readback("refs/pr/12")

    def test_outbound_validator_matches_pin(self):
        validator = bridge.ROOT / "scripts/validate_hf_registry.py"
        self.assertEqual(
            sha256(validator.read_bytes()).hexdigest(),
            bridge.OUTPUT["validate_registry.py"],
        )


@unittest.skipUnless(
    find_spec("huggingface_hub") and find_spec("jsonschema"),
    "Run with the pinned Hub environment",
)
class SDKTests(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.plan = self.enterContext(patch.object(bridge, "check_upload_plan"))
        self.api.get_repo_discussions.return_value = []
        self.api.repo_info.return_value = SimpleNamespace(
            sha=bridge.PARENT, private=False, gated=False
        )
        self.api.create_commit.return_value = SimpleNamespace(pr_revision="refs/pr/42")
        self.files = {name: name.encode() for name in bridge.OUTPUT}
        digests = {name: sha256(data).hexdigest() for name, data in self.files.items()}
        self.enterContext(patch.object(bridge, "OUTPUT", digests))
        self.enterContext(patch.dict(os.environ, {"GITHUB_SHA": "1" * 40}))
        self.readback = self.enterContext(patch.object(bridge, "readback"))

    def test_propose_pins_parent_only_creates_pr_and_checks_bytes(self):
        self.assertIn("discussions/42", bridge.propose(self.api, self.files))
        self.api.get_repo_discussions.assert_called_once_with(
            **bridge.REPO, discussion_type="pull_request", token=False
        )
        self.api.repo_info.assert_called_once_with(
            **bridge.REPO, revision="main", token=False
        )
        args = self.api.create_commit.call_args.kwargs
        self.assertTrue(args["create_pr"])
        self.assertEqual(
            (
                args["repo_id"],
                args["repo_type"],
                args["parent_commit"],
                args["revision"],
            ),
            ("edithatogo/dataset-estate-registry", "dataset", bridge.PARENT, "main"),
        )
        self.assertEqual(
            {op.path_in_repo: op.path_or_fileobj for op in args["operations"]},
            self.files,
        )
        self.readback.assert_called_once_with("refs/pr/42")

    def test_duplicate_draft_is_verified_instead_of_resubmitted(self):
        self.api.get_repo_discussions.return_value = [
            SimpleNamespace(title=bridge.TITLE, status="draft", num=8)
        ]
        self.assertIn("already exists", bridge.propose(self.api, self.files))
        self.readback.assert_called_once_with("refs/pr/8")
        self.api.create_commit.assert_not_called()

    def test_closed_proposal_is_not_reopened(self):
        self.api.get_repo_discussions.return_value = [
            SimpleNamespace(title=bridge.TITLE, status="closed", num=8)
        ]
        with self.assertRaises(bridge.Hold):
            bridge.propose(self.api, self.files)
        self.api.create_commit.assert_not_called()

    def test_unexpected_output_blocks_write(self):
        with self.assertRaises(bridge.Hold):
            bridge.propose(self.api, {**self.files, "data.parquet": b"example"})
        self.api.create_commit.assert_not_called()

    def simulate(self, mode, received=False):
        with (
            patch.object(bridge, "check_identity"),
            patch.object(
                bridge, "prepare", return_value=None if received else self.files
            ),
            patch("huggingface_hub.HfApi", return_value=self.api),
        ):
            return bridge.run(mode)

    def test_check_does_not_request_permission(self):
        self.simulate("check")
        self.plan.assert_not_called()
        self.api.create_commit.assert_not_called()

    def test_verify_checks_write_permission_without_uploading(self):
        self.simulate("verify")
        self.plan.assert_called_once_with()
        self.api.create_commit.assert_not_called()

    def test_untrusted_workflow_never_publishes(self):
        from httpx2 import Request, Response
        from huggingface_hub.errors import HfHubHTTPError

        response = Response(
            400,
            request=Request("POST", "https://huggingface.co/oauth/token"),
            json={"error": "invalid_grant"},
        )
        self.plan.side_effect = HfHubHTTPError("rejected", response=response)
        self.assertIn("No Hub submission", self.simulate("auto"))
        for mode in ("verify", "propose"):
            with self.assertRaisesRegex(bridge.Hold, "HTTP 400"):
                self.simulate(mode)
        self.api.create_commit.assert_not_called()

    def test_received_is_a_noop(self):
        self.assertIn("already present", self.simulate("auto", received=True))
        self.plan.assert_not_called()
        self.api.create_commit.assert_not_called()

    def test_accepted_permission_submits_only_the_reviewed_files(self):
        self.assertIn("discussions/42", self.simulate("auto"))
        self.plan.assert_called_once_with()
        self.api.create_commit.assert_called_once()

    def test_pr_2_requires_first_owner_dispatch_before_expiry(self):
        env = {
            "GITHUB_ACTOR": "edithatogo",
            "GITHUB_ACTOR_ID": "15080672",
            "GITHUB_TRIGGERING_ACTOR": "edithatogo",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_RUN_ATTEMPT": "1",
        }
        with patch.dict(os.environ, env), patch.object(bridge, "datetime") as clock:
            from datetime import UTC, datetime

            clock.now.return_value = datetime(2026, 12, 27, 6, tzinfo=UTC)
            bridge.check_pr2_operator()
            for key, value in (
                ("GITHUB_EVENT_NAME", "push"),
                ("GITHUB_EVENT_NAME", "schedule"),
                ("GITHUB_ACTOR", "other"),
                ("GITHUB_ACTOR_ID", "7"),
                ("GITHUB_TRIGGERING_ACTOR", "other"),
                ("GITHUB_RUN_ATTEMPT", "2"),
            ):
                with (
                    self.subTest(key=key, value=value),
                    patch.dict(os.environ, {key: value}),
                    self.assertRaises(bridge.Hold),
                ):
                    self.simulate("accept-pr-2-860c4897")
            clock.now.return_value = datetime(2026, 12, 27, 12, tzinfo=UTC)
            with self.assertRaises(bridge.Hold):
                self.simulate("accept-pr-2-860c4897")
        self.api.merge_pull_request.assert_not_called()
        self.api.create_commit.assert_not_called()

    def pr2(self):
        pr = SimpleNamespace(
            num=2,
            status="open",
            is_pull_request=True,
            author="edithatogo",
            target_branch="refs/heads/main",
            title=bridge.TITLE,
            conflicting_files=[],
            events=[SimpleNamespace(type="commit", oid=bridge.PR2_TIP)],
        )
        self.api.get_discussion_details.return_value = pr
        self.readback.return_value = self.files
        self.enterContext(patch.object(bridge, "check_pr2_operator"))

        def info(*, revision, **kwargs):
            main = revision == "main"
            files = [
                SimpleNamespace(rfilename=k, blob_id="before" if main else "after")
                for k in self.files
            ]
            files.append(SimpleNamespace(rfilename="other", blob_id="same"))
            return SimpleNamespace(
                sha=bridge.PARENT if main else bridge.PR2_TIP,
                private=False,
                gated=False,
                siblings=files,
            )

        self.api.repo_info.side_effect = info
        return pr, info

    def test_pr_2_rejects_other_proposals_and_content(self):
        pr, info = self.pr2()
        for key, value in (
            ("num", 1),
            ("status", "closed"),
            ("is_pull_request", False),
            ("author", "other"),
            ("target_branch", "other"),
            ("title", "other"),
            ("conflicting_files", ["catalog.json"]),
            ("events", [SimpleNamespace(type="commit", oid="f" * 40)]),
        ):
            with (
                self.subTest(key=key),
                patch.object(pr, key, value),
                self.assertRaises(bridge.Hold),
            ):
                self.simulate("accept-pr-2-860c4897")

        for key, value in (
            ("sha", "f" * 40),
            ("siblings", []),
            ("gated", True),
        ):
            changed = info(revision="refs/pr/2")
            setattr(changed, key, value)
            self.api.repo_info.side_effect = [info(revision="main"), changed]
            with self.subTest(key=key), self.assertRaises(bridge.Hold):
                self.simulate("accept-pr-2-860c4897")
        self.api.repo_info.side_effect = info
        self.readback.return_value = {}
        with self.assertRaises(bridge.Hold):
            self.simulate("accept-pr-2-860c4897")
        self.api.merge_pull_request.assert_not_called()
        self.api.create_commit.assert_not_called()

    def test_manual_acceptance_only_calls_merge_for_pr_2(self):
        self.pr2()
        self.assertIn("PR 2", self.simulate("accept-pr-2-860c4897"))
        self.api.merge_pull_request.assert_called_once_with(
            **bridge.REPO, discussion_num=2
        )
        self.api.create_commit.assert_not_called()
        self.readback.assert_called_once_with(bridge.PR2_TIP)
        self.simulate("accept-pr-2-860c4897", received=True)
        self.api.merge_pull_request.assert_called_once()

    def test_other_modes_cannot_merge(self):
        for mode in ("auto", "check", "verify", "propose"):
            self.simulate(mode)
        self.api.merge_pull_request.assert_not_called()

    def test_denied_plan_never_reaches_commit(self):
        self.plan.side_effect = bridge.Hold("Permission denied")
        for mode in ("auto", "verify", "propose"):
            with self.assertRaises(bridge.Hold):
                self.simulate(mode)
        self.api.create_commit.assert_not_called()


@unittest.skipUnless(
    find_spec("huggingface_hub"), "Run with the pinned Hub environment"
)
class DeliveryPreflightTests(unittest.TestCase):
    def setUp(self):
        from httpx2 import Request, Response

        self.endpoint = "https://huggingface.co/api/datasets/edithatogo/dataset-estate-registry/preupload/main"
        self.request = Request("POST", self.endpoint)
        self.response = Response
        self.headers = self.enterContext(
            patch("huggingface_hub.utils.build_hf_headers", return_value={})
        )
        self.http = self.enterContext(
            patch("huggingface_hub.utils.get_session")
        ).return_value
        self.file = {
            "path": "validate_registry.py",
            "uploadMode": "regular",
            "shouldIgnore": False,
        }

    def responses(self, status, files=None, anonymous=401):
        self.http.post.side_effect = [
            self.response(anonymous, request=self.request, json={}),
            self.response(status, request=self.request, json={"files": files}),
        ]

    def test_metadata_only_plan_targets_exact_dataset(self):
        self.responses(200, [self.file])
        bridge.check_upload_plan()
        self.assertEqual(
            self.headers.call_args_list, [call(token=False), call(token=True)]
        )
        expected = call(
            self.endpoint,
            headers={},
            json={
                "files": [{"path": "validate_registry.py", "sample": "", "size": 2180}]
            },
            follow_redirects=False,
            timeout=20,
        )
        self.assertEqual(self.http.post.call_args_list, [expected, expected])

    def test_missing_negative_control_stops_before_oidc(self):
        self.responses(200, [self.file], anonymous=200)
        with self.assertRaises(bridge.Hold):
            bridge.check_upload_plan()
        self.headers.assert_called_once_with(token=False)

    def test_unauthorised_and_redirect_do_not_prove_access(self):
        from huggingface_hub.errors import HfHubHTTPError

        for status in (301, 401, 403, 404, 503):
            self.responses(status)
            with (
                self.subTest(status=status),
                self.assertRaises((bridge.Hold, HfHubHTTPError)),
            ):
                bridge.check_upload_plan()

    def test_unexpected_or_ignored_file_does_not_prove_access(self):
        for files in (
            [],
            [{}],
            [self.file, self.file],
            [dict(self.file, shouldIgnore=True)],
            [dict(self.file, path="other")],
            [dict(self.file, uploadMode="lfs")],
        ):
            self.responses(200, files)
            with self.assertRaises(bridge.Hold):
                bridge.check_upload_plan()
