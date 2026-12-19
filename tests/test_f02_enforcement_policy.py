"""Behavioral and fail-closed unit tests for the F02 enforcement core."""

from __future__ import annotations

from copy import deepcopy
from datetime import date
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout

import estate_evidence as evidence
import f02_enforcement_policy as f02

ROOT = Path(__file__).resolve().parents[1]
PROFILES_PATH = ROOT / "profiles" / "archetype-profiles.json"
SCHEMA_PATH = ROOT / "schemas" / "enforcement-policy.schema.json"
AS_OF = date(2026, 12, 15)
HEAD_SHA = "a" * 40
OTHER_SHA = "b" * 40


def load_profiles() -> dict:
    return json.loads(PROFILES_PATH.read_text(encoding="utf-8"))


def repo_entry(**overrides) -> dict:
    base = {
        "repository": "edithatogo/example-py",
        "visibility": "public",
        "archetype": "software",
        "profile": "python",
        "default_branch": "main",
        "sole_developer": True,
        "mandatory_human_approvals": 0,
        "support_status": "active",
        "maintenance_tier": "maintained",
        "release_maturity": "stable",
        "canonical_status": "canonical",
        "supply_chain_profile": "baseline",
        "exceptions": [],
    }
    base.update(overrides)
    return base


def passing_checks(policy: dict, head_sha: str = HEAD_SHA) -> list[dict]:
    return [
        {
            "context": ctx,
            "status": "completed",
            "conclusion": "success",
            "head_sha": head_sha,
        }
        for ctx in policy["controls"]["required_status_checks"]
    ]


def aligned_observed(policy: dict, **overrides) -> dict:
    controls = policy["controls"]
    obs = {
        "archived": False,
        "disabled": False,
        "rulesets_readable": True,
        "branch_protection_readable": True,
        "admin_write_permitted": True,
        "entitlement_blocked": False,
        "http_status": 200,
        "active": True,
        "required_human_approvals": 0,
        "block_force_push": controls["block_force_push"],
        "block_branch_deletion": controls["block_branch_deletion"],
        "require_conversation_resolution": controls["require_conversation_resolution"],
        "require_strict_status_checks": controls["require_strict_status_checks"],
        "required_status_checks": list(controls["required_status_checks"]),
        "protect_release_tags": controls["protect_release_tags"],
        "require_signed_tags": controls["require_signed_tags"],
        "require_signed_commits": controls["require_signed_commits"],
        "require_linear_history": controls["require_linear_history"],
    }
    obs.update(overrides)
    return obs


class RulesetRenderingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.profiles = load_profiles()

    def test_render_python_baseline_ruleset_is_deterministic_and_zero_approvals(self) -> None:
        entry = repo_entry(profile="python", supply_chain_profile="baseline")
        first = f02.render_ruleset_policy(entry, self.profiles)
        second = f02.render_ruleset_policy(entry, self.profiles)
        self.assertEqual(first, second)
        self.assertEqual(first["risk_tier"], "baseline")
        self.assertEqual(first["controls"]["required_human_approvals"], 0)
        self.assertTrue(first["controls"]["block_force_push"])
        self.assertTrue(first["controls"]["block_branch_deletion"])
        self.assertTrue(first["controls"]["require_conversation_resolution"])
        self.assertTrue(first["controls"]["require_strict_status_checks"])
        self.assertIn("python-ci", first["controls"]["required_status_checks"])
        self.assertIn("privacy-secrets", first["controls"]["required_status_checks"])
        self.assertIn("dependency-review", first["controls"]["required_status_checks"])
        self.assertFalse(first["controls"]["protect_release_tags"])
        self.assertEqual(
            first["github_ruleset_payload"]["conditions"]["ref_name"]["include"],
            ["refs/heads/main"],
        )
        self.assertEqual(len(first["policy_sha256"]), 64)

    def test_render_high_risk_tier_enables_codeql_and_signed_tag_protection(self) -> None:
        entry = repo_entry(
            repository="edithatogo/example-android",
            profile="android",
            supply_chain_profile="high_risk",
        )
        rendered = f02.render_ruleset_policy(entry, self.profiles)
        self.assertEqual(rendered["risk_tier"], "high_risk")
        self.assertIn("android-ci", rendered["controls"]["required_status_checks"])
        self.assertIn("codeql", rendered["controls"]["required_status_checks"])
        self.assertIn("privacy-secrets", rendered["controls"]["required_status_checks"])
        self.assertTrue(rendered["controls"]["protect_release_tags"])
        self.assertTrue(rendered["controls"]["require_signed_tags"])

    def test_render_published_tier_enables_release_tag_protection(self) -> None:
        entry = repo_entry(
            repository="edithatogo/example-data",
            profile="data-pipeline",
            supply_chain_profile="published",
        )
        rendered = f02.render_ruleset_policy(entry, self.profiles)
        self.assertEqual(rendered["risk_tier"], "published")
        self.assertTrue(rendered["controls"]["protect_release_tags"])
        self.assertFalse(rendered["controls"]["require_signed_tags"])

    def test_context_bindings_are_repository_scoped_and_preserve_explicit_checks(self) -> None:
        entry = repo_entry(repository="edithatogo/repository-standards", profile="repository-infrastructure")
        policy = f02.render_ruleset_policy(
            entry, self.profiles, existing_protection={"required_status_checks": ["privacy-secrets"]},
            extra_required_checks=["configuration-validation"],
        )
        self.assertEqual(set(policy["controls"]["required_status_checks"]), {
            "policy-gate", "privacy-and-secrets", "dependency-review", "configuration-validation", "privacy-secrets",
        })
        other = f02.render_ruleset_policy(repo_entry(profile="repository-infrastructure"), self.profiles)
        self.assertEqual(set(other["controls"]["required_status_checks"]),
                         {"configuration-validation", "privacy-secrets", "dependency-review"})

    def test_invalid_or_colliding_check_contexts_fail_closed(self) -> None:
        entry = repo_entry()
        for mapping in ([], {"typo": "a"}, {"python-ci": ""}, {"python-ci": " name "},
                        {"python-ci": "dependency-review"}, {"python-ci": "same", "privacy-secrets": "same"}):
            with self.subTest(mapping=mapping), self.assertRaises(f02.EnforcementPolicyError):
                f02.render_ruleset_policy(entry, dict(self.profiles, required_check_contexts={entry["repository"]: mapping}))

    def test_local_requirements_cannot_be_trimmed_into_other_jobs(self) -> None:
        with self.assertRaises(f02.EnforcementPolicyError):
            f02.render_ruleset_policy(repo_entry(), self.profiles, existing_protection={
                "required_status_checks": ["python-ci "],
            })

    def test_render_preserves_stronger_local_controls_without_weakening(self) -> None:
        entry = repo_entry(profile="python", supply_chain_profile="baseline")
        existing = {
            "required_status_checks": ["custom-domain-oracle", "python-ci"],
            "require_signed_commits": True,
            "require_linear_history": True,
            "require_signed_tags": True,
            "protect_release_tags": True,
            "required_human_approvals": 0,
        }
        rendered = f02.render_ruleset_policy(entry, self.profiles, existing_protection=existing)
        self.assertIn("custom-domain-oracle", rendered["controls"]["required_status_checks"])
        self.assertTrue(rendered["controls"]["require_signed_commits"])
        self.assertTrue(rendered["controls"]["require_linear_history"])
        self.assertTrue(rendered["controls"]["require_signed_tags"])
        self.assertTrue(rendered["controls"]["protect_release_tags"])
        self.assertIn("required_check:custom-domain-oracle", rendered["preserved_stronger_controls"])
        self.assertIn("require_signed_commits", rendered["preserved_stronger_controls"])
        self.assertIn("require_linear_history", rendered["preserved_stronger_controls"])
        self.assertEqual(rendered["policy_conflicts"], [])

    def test_render_flags_existing_human_approval_conflict_without_raising_zero_invariant(self) -> None:
        entry = repo_entry(profile="python", supply_chain_profile="baseline")
        existing = {"required_human_approvals": 2}
        rendered = f02.render_ruleset_policy(entry, self.profiles, existing_protection=existing)
        self.assertEqual(rendered["controls"]["required_human_approvals"], 0)
        self.assertIn("existing_human_approvals_conflict", rendered["policy_conflicts"])

    def test_render_rejects_nonzero_approvals_non_solo_or_unknown_profile(self) -> None:
        for bad in (
            repo_entry(mandatory_human_approvals=1),
            repo_entry(mandatory_human_approvals=False),
            repo_entry(sole_developer=False),
            repo_entry(profile="does-not-exist"),
            repo_entry(repository="bad/repo/extra"),
            repo_entry(repository="../escape"),
            repo_entry(default_branch=""),
            repo_entry(visibility="unknown_vis"),
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(f02.EnforcementPolicyError):
                    f02.render_ruleset_policy(bad, self.profiles)

    def test_render_derives_required_checks_monotonically_from_resolved_risk_tier(self) -> None:
        # Archetype high_risk with weaker entry supply_chain_profile must retain codeql.
        android_downgraded = repo_entry(
            repository="edithatogo/example-android-downgraded",
            profile="android",
            supply_chain_profile="baseline",
        )
        rendered = f02.render_ruleset_policy(android_downgraded, self.profiles)
        self.assertEqual(rendered["risk_tier"], "high_risk")
        self.assertIn("android-ci", rendered["controls"]["required_status_checks"])
        self.assertIn("codeql", rendered["controls"]["required_status_checks"])
        self.assertIn("dependency-review", rendered["controls"]["required_status_checks"])
        self.assertIn("privacy-secrets", rendered["controls"]["required_status_checks"])
        self.assertTrue(rendered["controls"]["protect_release_tags"])
        self.assertTrue(rendered["controls"]["require_signed_tags"])

        # Merge gate must deny when codeql is omitted on the downgraded android entry.
        checks_without_codeql = [
            c for c in passing_checks(rendered, HEAD_SHA) if c["context"] != "codeql"
        ]
        verdict = f02.evaluate_pr_merge_gate(
            rendered,
            {
                "action": "merge_pr",
                "actor": "edithatogo",
                "head_sha": HEAD_SHA,
                "approval_count": 0,
                "unresolved_conversations": 0,
                "branch_up_to_date": True,
                "checks": checks_without_codeql,
                "bypass_requested": False,
            },
        )
        self.assertFalse(verdict["allowed"])
        self.assertIn("missing_required_check:codeql", verdict["reasons"])

        # Explicit risk="high_risk" elevates checks even when supply_chain_profile="baseline".
        risk_elevated = repo_entry(
            repository="edithatogo/example-py-elevated",
            profile="python",
            supply_chain_profile="baseline",
            risk="high_risk",
        )
        rendered_elevated = f02.render_ruleset_policy(risk_elevated, self.profiles)
        self.assertEqual(rendered_elevated["risk_tier"], "high_risk")
        self.assertIn("codeql", rendered_elevated["controls"]["required_status_checks"])

        # supply_chain_profile="none" on python must not drop baseline dependency-review.
        py_weakened = repo_entry(
            repository="edithatogo/example-py-none",
            profile="python",
            supply_chain_profile="none",
        )
        rendered_py = f02.render_ruleset_policy(py_weakened, self.profiles)
        self.assertEqual(rendered_py["risk_tier"], "baseline")
        self.assertIn("dependency-review", rendered_py["controls"]["required_status_checks"])


class MergeGateCanarySimulationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.profiles = load_profiles()
        self.policy = f02.render_ruleset_policy(
            repo_entry(profile="python", supply_chain_profile="baseline"),
            self.profiles,
        )

    def _safe_event(self, **overrides) -> dict:
        event = {
            "action": "merge_pr",
            "actor": "edithatogo",
            "head_sha": HEAD_SHA,
            "approval_count": 0,
            "unresolved_conversations": 0,
            "branch_up_to_date": True,
            "signed_commits_verified": False,
            "checks": passing_checks(self.policy, HEAD_SHA),
            "bypass_requested": False,
        }
        event.update(overrides)
        return event

    def test_public_pr_check_inventories_against_current_registry(self) -> None:
        # Independent, completed GitHub Actions checks. Non-check event fields
        # are controls, not claims about historic branch freshness or approval.
        fixture = json.loads((ROOT / "tests/fixtures/f02-github-checks.json").read_text())
        registry = json.loads((ROOT / "registry/repositories.json").read_text())
        entries = {row["repository"]: row for row in registry["repositories"]}
        expected = {
            ("edithatogo/repository-standards", 563): ["missing_required_check:dependency-review"],
            ("edithatogo/unimelb-thesis-template-typst", 50): [],
            ("edithatogo/unimelb-thesis-template-typst", 45): [
                "check_failed:Python validation coverage:failure",
                "check_failed:Verify template and properties:failure",
            ],
        }
        self.assertEqual(fixture["app_id"], 15368)
        for repo in fixture["repositories"]:
            name = repo["repository"]
            protection = repo["existing_protection"]
            policy = f02.render_ruleset_policy(entries[name], self.profiles, existing_protection=protection)
            required = set(policy["controls"]["required_status_checks"])
            self.assertLessEqual(set(protection["required_status_checks"]), required)
            self.assertIn("privacy-and-secrets", required)
            self.assertIn("Dependency review" if entries[name]["profile"] == "typst" else "dependency-review", required)
            for pr in repo["pull_requests"]:
                with self.subTest(repository=name, pr=pr["number"]):
                    sha = pr["head_sha"]
                    checks = [
                        {"context": ctx, "head_sha": sha, "status": "completed", "conclusion": result}
                        for result, contexts in pr["completed"].items() for ctx in contexts
                    ]
                    event = self._safe_event(head_sha=sha, expected_head_sha=sha, checks=checks)
                    verdict = f02.evaluate_pr_merge_gate(policy, event)
                    reasons = expected.pop((name, pr["number"]))
                    self.assertEqual(verdict["reasons"], reasons)
                    self.assertEqual(verdict["allowed"], not reasons)
        self.assertFalse(expected)

    def test_ambiguous_or_padded_check_names_cannot_satisfy_a_required_context(self) -> None:
        checks = passing_checks(self.policy)
        duplicate = dict(checks[0], conclusion="failure")
        padded = dict(checks[0], context=" " + checks[0]["context"])
        for rows in ([duplicate, *checks], [*checks, duplicate], [padded, *checks[1:]]):
            with self.subTest(rows=rows):
                self.assertFalse(f02.evaluate_pr_merge_gate(self.policy, self._safe_event(checks=rows))["allowed"])

    def test_safe_pr_allows_with_zero_human_approvals(self) -> None:
        verdict = f02.evaluate_pr_merge_gate(self.policy, self._safe_event())
        self.assertTrue(verdict["allowed"])
        self.assertEqual(verdict["decision"], "allow")
        self.assertEqual(verdict["reasons"], [])
        self.assertEqual(verdict["required_human_approvals"], 0)
        self.assertFalse(verdict["recovery_bypass_used"])

    def test_missing_required_check_is_denied(self) -> None:
        checks = passing_checks(self.policy, HEAD_SHA)[:-1]
        verdict = f02.evaluate_pr_merge_gate(self.policy, self._safe_event(checks=checks))
        self.assertFalse(verdict["allowed"])
        self.assertEqual(verdict["decision"], "deny")
        self.assertTrue(any(r.startswith("missing_required_check:") for r in verdict["reasons"]))

    def test_skipped_cancelled_and_neutral_checks_cannot_bypass_required_gates(self) -> None:
        for conclusion in ("skipped", "cancelled", "neutral"):
            with self.subTest(conclusion=conclusion):
                checks = passing_checks(self.policy, HEAD_SHA)
                checks[0]["conclusion"] = conclusion
                verdict = f02.evaluate_pr_merge_gate(self.policy, self._safe_event(checks=checks))
                self.assertFalse(verdict["allowed"])
                self.assertEqual(verdict["decision"], "deny")
                self.assertTrue(
                    any(r.startswith("check_bypassed_skipped_or_cancelled:") for r in verdict["reasons"])
                )

    def test_queued_in_progress_and_not_started_checks_are_denied(self) -> None:
        for status in ("queued", "in_progress", "pending", "waiting", "not_started"):
            with self.subTest(status=status):
                checks = passing_checks(self.policy, HEAD_SHA)
                checks[0]["status"] = status
                checks[0]["conclusion"] = None
                verdict = f02.evaluate_pr_merge_gate(self.policy, self._safe_event(checks=checks))
                self.assertFalse(verdict["allowed"])
                self.assertEqual(verdict["decision"], "deny")
                self.assertTrue(any(r.startswith("check_not_completed:") for r in verdict["reasons"]))

    def test_failed_and_timed_out_checks_are_denied(self) -> None:
        for conclusion in ("failure", "timed_out", "action_required"):
            with self.subTest(conclusion=conclusion):
                checks = passing_checks(self.policy, HEAD_SHA)
                checks[0]["conclusion"] = conclusion
                verdict = f02.evaluate_pr_merge_gate(self.policy, self._safe_event(checks=checks))
                self.assertFalse(verdict["allowed"])
                self.assertTrue(any(r.startswith("check_failed:") for r in verdict["reasons"]))

    def test_stale_check_sha_and_stale_branch_are_denied(self) -> None:
        stale_checks = passing_checks(self.policy, OTHER_SHA)
        verdict = f02.evaluate_pr_merge_gate(self.policy, self._safe_event(checks=stale_checks))
        self.assertFalse(verdict["allowed"])
        self.assertTrue(any(r.startswith("stale_check_sha:") for r in verdict["reasons"]))

        behind = f02.evaluate_pr_merge_gate(self.policy, self._safe_event(branch_up_to_date=False))
        self.assertFalse(behind["allowed"])
        self.assertIn("stale_branch_behind_base", behind["reasons"])

    def test_force_push_and_branch_deletion_are_denied(self) -> None:
        for action, expected_reason in (
            ("force_push", "force_push_blocked"),
            ("delete_branch", "branch_deletion_blocked"),
        ):
            with self.subTest(action=action):
                verdict = f02.evaluate_pr_merge_gate(
                    self.policy, self._safe_event(action=action)
                )
                self.assertFalse(verdict["allowed"])
                self.assertIn(expected_reason, verdict["reasons"])

    def test_unresolved_conversations_are_denied(self) -> None:
        verdict = f02.evaluate_pr_merge_gate(
            self.policy, self._safe_event(unresolved_conversations=2)
        )
        self.assertFalse(verdict["allowed"])
        self.assertIn("unresolved_conversations_blocked", verdict["reasons"])

    def test_unauthorized_bypass_denied_and_audited_owner_recovery_logged(self) -> None:
        checks = passing_checks(self.policy, HEAD_SHA)
        checks[0]["conclusion"] = "failure"
        # Non-owner actor attempting bypass is denied.
        denied_actor = f02.evaluate_pr_merge_gate(
            self.policy,
            self._safe_event(
                actor="random-bot",
                checks=checks,
                bypass_requested=True,
                recovery_audit_reason="emergency",
                recovery_ticket_ref="issue#99",
            ),
        )
        self.assertFalse(denied_actor["allowed"])
        self.assertIn("unauthorized_bypass_blocked", denied_actor["reasons"])

        # Owner attempting bypass without audit reason/ticket is denied.
        denied_unrecorded = f02.evaluate_pr_merge_gate(
            self.policy,
            self._safe_event(
                actor="edithatogo",
                checks=checks,
                bypass_requested=True,
                recovery_audit_reason="",
                recovery_ticket_ref="",
            ),
        )
        self.assertFalse(denied_unrecorded["allowed"])
        self.assertIn("unauthorized_bypass_blocked", denied_unrecorded["reasons"])

        # Scoped owner recovery with explicit audit reason and ticket is allowed AND audited.
        recovered = f02.evaluate_pr_merge_gate(
            self.policy,
            self._safe_event(
                actor="edithatogo",
                checks=checks,
                bypass_requested=True,
                recovery_audit_reason="Runner outage rollback per F02 recovery procedure",
                recovery_ticket_ref="edithatogo/repository-standards#22",
            ),
        )
        self.assertTrue(recovered["allowed"])
        self.assertEqual(recovered["decision"], "allow_via_audited_recovery")
        self.assertTrue(recovered["recovery_bypass_used"])
        self.assertIsNotNone(recovered["bypass_audit_record"])
        self.assertEqual(recovered["bypass_audit_record"]["actor"], "edithatogo")
        self.assertTrue(recovered["bypass_audit_record"]["bypassed_reasons"])

    def test_malformed_event_fails_closed(self) -> None:
        for bad in (None, {}, {"action": "merge_pr", "head_sha": "not-a-sha"}):
            with self.subTest(bad=bad):
                verdict = f02.evaluate_pr_merge_gate(self.policy, bad)
                self.assertFalse(verdict["allowed"])
                self.assertEqual(verdict["decision"], "deny")
                self.assertIn("invalid_gate_input", verdict["reasons"])

    def test_missing_or_invalid_conversation_resolution_observation_fails_closed(self) -> None:
        omitted_event = self._safe_event()
        del omitted_event["unresolved_conversations"]
        verdict_omitted = f02.evaluate_pr_merge_gate(self.policy, omitted_event)
        self.assertFalse(verdict_omitted["allowed"])
        self.assertEqual(verdict_omitted["decision"], "deny")
        self.assertIn("missing_conversation_resolution_observation", verdict_omitted["reasons"])

        verdict_none = f02.evaluate_pr_merge_gate(
            self.policy, self._safe_event(unresolved_conversations=None)
        )
        self.assertFalse(verdict_none["allowed"])
        self.assertEqual(verdict_none["decision"], "deny")
        self.assertIn("missing_conversation_resolution_observation", verdict_none["reasons"])

        for bad_val in (False, True, -1, "0", 0.0, []):
            with self.subTest(unresolved_conversations=bad_val):
                verdict_bad = f02.evaluate_pr_merge_gate(
                    self.policy, self._safe_event(unresolved_conversations=bad_val)
                )
                self.assertFalse(verdict_bad["allowed"])
                self.assertEqual(verdict_bad["decision"], "deny")
                self.assertEqual(verdict_bad["reasons"], ["invalid_gate_input"])

    def test_truncated_or_invalid_policy_fails_closed_for_all_gate_actions(self) -> None:
        truncated = {"controls": {"required_human_approvals": 0}, "owner_recovery": {}}
        for action in ("merge_pr", "force_push", "delete_branch"):
            with self.subTest(policy="truncated", action=action):
                verdict = f02.evaluate_pr_merge_gate(truncated, self._safe_event(action=action))
                self.assertFalse(verdict["allowed"])
                self.assertEqual(verdict["decision"], "deny")
                self.assertEqual(verdict["reasons"], ["invalid_gate_input"])

        mutated_cases = []
        for field in (
            "block_force_push",
            "block_branch_deletion",
            "require_conversation_resolution",
            "require_strict_status_checks",
        ):
            p_false = deepcopy(self.policy)
            p_false["controls"][field] = False
            mutated_cases.append((f"{field}=False", p_false))
            p_missing = deepcopy(self.policy)
            del p_missing["controls"][field]
            mutated_cases.append((f"{field}=missing", p_missing))

        p_bool_zero = deepcopy(self.policy)
        p_bool_zero["controls"]["required_human_approvals"] = False
        mutated_cases.append(("required_human_approvals=False", p_bool_zero))

        p_empty_actors = deepcopy(self.policy)
        p_empty_actors["owner_recovery"]["allowed_actors"] = []
        mutated_cases.append(("allowed_actors=[]", p_empty_actors))

        p_missing_sha = deepcopy(self.policy)
        del p_missing_sha["policy_sha256"]
        mutated_cases.append(("policy_sha256=missing", p_missing_sha))

        p_extra = deepcopy(self.policy)
        p_extra["unexpected"] = True
        mutated_cases.append(("extra_top_level_key", p_extra))

        for label, bad_policy in mutated_cases:
            for action in ("force_push", "delete_branch", "merge_pr"):
                with self.subTest(case=label, action=action):
                    verdict = f02.evaluate_pr_merge_gate(bad_policy, self._safe_event(action=action))
                    self.assertFalse(verdict["allowed"])
                    self.assertEqual(verdict["decision"], "deny")
                    self.assertEqual(verdict["reasons"], ["invalid_gate_input"])

        # CLI evaluate-gate must also reject truncated policy with non-zero exit code.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            policy_path = root / "truncated_policy.json"
            event_path = root / "force_push.json"
            policy_path.write_text(json.dumps(truncated), encoding="utf-8")
            event_path.write_text(json.dumps(self._safe_event(action="force_push")), encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = f02.main(
                    ["evaluate-gate", "--policy", str(policy_path), "--event", str(event_path)]
                )
            self.assertEqual(rc, 1)
            cli_verdict = json.loads(buf.getvalue())
            self.assertFalse(cli_verdict["allowed"])
            self.assertEqual(cli_verdict["reasons"], ["invalid_gate_input"])


class DriftEvaluationAndPlanTests(unittest.TestCase):
    def setUp(self) -> None:
        self.profiles = load_profiles()

    def test_aligned_observation_reports_configuration_only_not_live_verified(self) -> None:
        entry = repo_entry(profile="python", supply_chain_profile="baseline")
        policy = f02.render_ruleset_policy(entry, self.profiles)
        obs = aligned_observed(policy)
        result = f02.evaluate_ruleset_drift(
            entry,
            self.profiles,
            obs,
            as_of=AS_OF,
            privacy_status={"state": "executed_passed", "head_sha": HEAD_SHA, "run_id": 12345},
        )
        self.assertEqual(result["status"], "aligned")
        self.assertEqual(result["drift_items"], [])
        self.assertEqual(result["privacy_gate_status"], "verified_executed")
        self.assertFalse(result["live_enforcement_verified"])
        self.assertTrue(result["configuration_only"])

    def test_admin_permission_denied_is_recorded_as_manual_external_blocker(self) -> None:
        entry = repo_entry(profile="python", supply_chain_profile="baseline")
        for obs, expected_blocker in (
            (
                {"rulesets_readable": False, "branch_protection_readable": False, "http_status": 403},
                "github_app_admin_permission_limited",
            ),
            (
                {
                    "rulesets_readable": True,
                    "branch_protection_readable": True,
                    "entitlement_blocked": True,
                    "http_status": 403,
                },
                "plan_entitlement_unsupported",
            ),
            (None, "protection_observation_unavailable"),
        ):
            with self.subTest(expected_blocker=expected_blocker):
                result = f02.evaluate_ruleset_drift(entry, self.profiles, obs, as_of=AS_OF)
                self.assertEqual(result["status"], "manual_external_blocker")
                self.assertEqual(result["blocker_kind"], expected_blocker)
                self.assertFalse(result["live_enforcement_verified"])

    def test_drifted_repo_with_no_admin_write_permission_becomes_manual_external_blocker(self) -> None:
        entry = repo_entry(profile="python", supply_chain_profile="baseline")
        obs = {
            "archived": False,
            "disabled": False,
            "rulesets_readable": True,
            "branch_protection_readable": True,
            "admin_write_permitted": False,
            "http_status": 404,
            "active": False,
        }
        result = f02.evaluate_ruleset_drift(entry, self.profiles, obs, as_of=AS_OF)
        self.assertEqual(result["status"], "manual_external_blocker")
        self.assertEqual(result["blocker_kind"], "admin_write_permission_required")
        self.assertIn("protection_absent", result["drift_items"])

    def test_missing_or_non_bool_active_state_is_held_as_unavailable_not_drifted(self) -> None:
        entry = repo_entry(
            repository="edithatogo/unknown-active",
            profile="python",
            supply_chain_profile="baseline",
        )
        policy = f02.render_ruleset_policy(entry, self.profiles)
        incomplete_observations = [
            ("omitted", {"rulesets_readable": True, "branch_protection_readable": True}),
            ("none", {"rulesets_readable": True, "branch_protection_readable": True, "active": None}),
            ("int_zero", {"rulesets_readable": True, "branch_protection_readable": True, "active": 0}),
            ("int_one", {"rulesets_readable": True, "branch_protection_readable": True, "active": 1}),
            ("str_false", {"rulesets_readable": True, "branch_protection_readable": True, "active": "false"}),
        ]
        for label, obs in incomplete_observations:
            with self.subTest(case=label):
                res = f02.evaluate_ruleset_drift(entry, self.profiles, obs, as_of=AS_OF)
                self.assertEqual(res["status"], "manual_external_blocker")
                self.assertEqual(res["blocker_kind"], "protection_observation_unavailable")
                self.assertEqual(res["reason"], "protection_active_state_unconfirmed")
                self.assertEqual(res["drift_items"], [])

                with self.assertRaises(f02.EnforcementPolicyError):
                    f02._compute_drift_items(policy, obs)

                plan = f02.generate_enforcement_plan(
                    {"repositories": [entry]},
                    self.profiles,
                    {"edithatogo/unknown-active": obs},
                    as_of=AS_OF,
                    schema_path=SCHEMA_PATH,
                )
                self.assertEqual(plan["planned_dry_run_updates"], [])
                self.assertEqual(plan["counts"]["drifted"], 0)
                self.assertEqual(plan["counts"]["manual_external_blocker"], 1)
                self.assertEqual(
                    plan["manual_external_blockers"][0]["blocker_kind"],
                    "protection_observation_unavailable",
                )
                evidence.schema_check(plan, SCHEMA_PATH)

    def test_active_vs_expired_exception_semantics(self) -> None:
        obs = {
            "archived": False,
            "disabled": False,
            "rulesets_readable": True,
            "branch_protection_readable": True,
            "admin_write_permitted": True,
            "http_status": 404,
            "active": False,
        }
        active_entry = repo_entry(
            exceptions=[
                {
                    "control": "ruleset",
                    "reason": "Waiting on canary completion",
                    "owner": "edithatogo",
                    "review_after": "2027-01-15",
                }
            ]
        )
        res_active = f02.evaluate_ruleset_drift(active_entry, self.profiles, obs, as_of=AS_OF)
        self.assertEqual(res_active["status"], "exception_active")

        expired_entry = repo_entry(
            exceptions=[
                {
                    "control": "ruleset",
                    "reason": "Expired waiver",
                    "owner": "edithatogo",
                    "review_after": "2026-12-01",
                }
            ]
        )
        res_expired = f02.evaluate_ruleset_drift(expired_entry, self.profiles, obs, as_of=AS_OF)
        self.assertEqual(res_expired["status"], "drifted")
        self.assertIn("ruleset", res_expired["expired_exceptions"])

    def test_privacy_rollout_never_treats_pr_open_or_configured_as_executed(self) -> None:
        entry = repo_entry(profile="python", supply_chain_profile="baseline")
        policy = f02.render_ruleset_policy(entry, self.profiles)
        obs = aligned_observed(policy)
        for pstate, expected_gate in (
            ({"state": "pr_open", "pr_number": 5}, "pr_open_not_installed"),
            ({"state": "configured_unexecuted"}, "configured_not_executed"),
            ({"state": "executed_failed", "head_sha": HEAD_SHA, "run_id": 9}, "executed_failed"),
            ({"state": "blocked_installation"}, "installation_blocked"),
            # Claiming executed_passed without run_id/head_sha fails closed!
            ({"state": "executed_passed"}, "unverified_execution_evidence"),
        ):
            with self.subTest(pstate=pstate):
                res = f02.evaluate_ruleset_drift(
                    entry, self.profiles, obs, as_of=AS_OF, privacy_status=pstate
                )
                self.assertEqual(res["privacy_gate_status"], expected_gate)
                self.assertNotEqual(res["privacy_gate_status"], "verified_executed")

    def test_generate_enforcement_plan_orders_by_risk_tier_bounds_batch_and_passes_schema(self) -> None:
        entries = [
            repo_entry(repository="edithatogo/base-drifted", profile="python", supply_chain_profile="baseline"),
            repo_entry(repository="edithatogo/high-drifted", profile="android", supply_chain_profile="high_risk"),
            repo_entry(repository="edithatogo/pub-drifted", profile="data-pipeline", supply_chain_profile="published"),
            repo_entry(repository="edithatogo/admin-blocked", profile="rust", supply_chain_profile="baseline"),
            repo_entry(repository="edithatogo/unclassified-repo", profile="empty-or-unclassified", supply_chain_profile="none"),
        ]
        absent_obs = {
            "archived": False,
            "disabled": False,
            "rulesets_readable": True,
            "branch_protection_readable": True,
            "admin_write_permitted": True,
            "http_status": 404,
            "active": False,
        }
        observations = {
            "edithatogo/base-drifted": absent_obs,
            "edithatogo/high-drifted": absent_obs,
            "edithatogo/pub-drifted": absent_obs,
            "edithatogo/admin-blocked": {"rulesets_readable": False, "branch_protection_readable": False, "http_status": 403},
            "edithatogo/unclassified-repo": absent_obs,
        }
        plan = f02.generate_enforcement_plan(
            {"repositories": entries},
            self.profiles,
            observations,
            as_of=AS_OF,
            limit=2,
            schema_path=SCHEMA_PATH,
        )
        self.assertEqual(plan["mode"], "dry_run")
        self.assertIs(plan["write_authorized"], False)
        self.assertIs(plan["live_enforcement_verified"], False)
        self.assertEqual(plan["human_approval_required"], 0)
        self.assertEqual(plan["repository_count"], 5)
        self.assertEqual(len(plan["planned_dry_run_updates"]), 2)
        self.assertEqual(plan["deferred_update_count"], 1)
        # Highest risk tiers scheduled first: high_risk, then published (baseline deferred).
        self.assertEqual(
            [u["repository"] for u in plan["planned_dry_run_updates"]],
            ["edithatogo/high-drifted", "edithatogo/pub-drifted"],
        )
        self.assertEqual(len(plan["manual_external_blockers"]), 1)
        self.assertEqual(plan["manual_external_blockers"][0]["repository"], "edithatogo/admin-blocked")
        self.assertEqual(len(plan["held_repositories"]), 1)
        self.assertEqual(plan["held_repositories"][0]["repository"], "edithatogo/unclassified-repo")
        # Independent schema check passes and rejects tampered safety flags.
        evidence.schema_check(plan, SCHEMA_PATH)
        for tamper in (
            {"write_authorized": True},
            {"live_enforcement_verified": True},
            {"mode": "apply"},
            {"human_approval_required": 1},
        ):
            with self.subTest(tamper=tamper):
                bad = deepcopy(plan)
                bad.update(tamper)
                with self.assertRaises(evidence.EvidenceError):
                    evidence.schema_check(bad, SCHEMA_PATH)

    def test_cli_plan_and_render_and_gate_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reg_path = root / "registry.json"
            obs_path = root / "observations.json"
            out_path = root / "plan.json"
            reg_path.write_text(
                json.dumps({"repositories": [repo_entry(repository="edithatogo/cli-repo")]}),
                encoding="utf-8",
            )
            obs_path.write_text(
                json.dumps(
                    {
                        "edithatogo/cli-repo": {
                            "archived": False,
                            "disabled": False,
                            "rulesets_readable": True,
                            "branch_protection_readable": True,
                            "admin_write_permitted": True,
                            "http_status": 404,
                            "active": False,
                        }
                    }
                ),
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = f02.main(
                    [
                        "plan",
                        "--registry",
                        str(reg_path),
                        "--profiles",
                        str(PROFILES_PATH),
                        "--observations",
                        str(obs_path),
                        "--as-of",
                        "2026-12-15",
                        "--limit",
                        "5",
                        "--output",
                        str(out_path),
                    ]
                )
            self.assertEqual(rc, 0)
            written = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(written["mode"], "dry_run")
            self.assertEqual(len(written["planned_dry_run_updates"]), 1)
            # Overlapping input/output path must be rejected fail-closed.
            rc_overlap = f02.main(
                [
                    "plan",
                    "--registry",
                    str(reg_path),
                    "--profiles",
                    str(PROFILES_PATH),
                    "--observations",
                    str(obs_path),
                    "--as-of",
                    "2026-12-15",
                    "--output",
                    str(reg_path),
                ]
            )
            self.assertEqual(rc_overlap, 2)

    def test_archived_and_disabled_repos_are_not_applicable(self) -> None:
        entry = repo_entry(profile="python", supply_chain_profile="baseline")
        for flag in ("archived", "disabled"):
            with self.subTest(flag=flag):
                res = f02.evaluate_ruleset_drift(
                    entry, self.profiles, {flag: True}, as_of=AS_OF
                )
                self.assertEqual(res["status"], "not_applicable")
                self.assertEqual(res["reason"], "repository_archived_or_disabled")

    def test_aligned_ruleset_with_blocked_privacy_installation_becomes_blocker(self) -> None:
        entry = repo_entry(profile="python", supply_chain_profile="baseline")
        policy = f02.render_ruleset_policy(entry, self.profiles)
        res = f02.evaluate_ruleset_drift(
            entry,
            self.profiles,
            aligned_observed(policy),
            as_of=AS_OF,
            privacy_status={"state": "blocked_installation"},
        )
        self.assertEqual(res["status"], "manual_external_blocker")
        self.assertEqual(res["blocker_kind"], "privacy_installation_blocked")

    def test_signed_commits_preservation_enforced_by_merge_gate(self) -> None:
        entry = repo_entry(profile="python", supply_chain_profile="baseline")
        policy = f02.render_ruleset_policy(
            entry,
            self.profiles,
            existing_protection={"require_signed_commits": True},
        )
        base_event = {
            "action": "merge_pr",
            "actor": "edithatogo",
            "head_sha": HEAD_SHA,
            "approval_count": 0,
            "unresolved_conversations": 0,
            "branch_up_to_date": True,
            "checks": passing_checks(policy, HEAD_SHA),
            "bypass_requested": False,
        }
        unsigned = f02.evaluate_pr_merge_gate(
            policy, {**base_event, "signed_commits_verified": False}
        )
        self.assertFalse(unsigned["allowed"])
        self.assertIn("unsigned_commit_blocked", unsigned["reasons"])
        signed = f02.evaluate_pr_merge_gate(
            policy, {**base_event, "signed_commits_verified": True}
        )
        self.assertTrue(signed["allowed"])

    def test_duplicate_repository_entries_rejected_case_insensitively(self) -> None:
        entries = [
            repo_entry(repository="edithatogo/Example"),
            repo_entry(repository="edithatogo/example"),
        ]
        with self.assertRaises(f02.EnforcementPolicyError):
            f02.generate_enforcement_plan(
                {"repositories": entries},
                self.profiles,
                {},
                as_of=AS_OF,
                schema_path=SCHEMA_PATH,
            )

    def test_cli_render_evaluate_gate_and_duplicate_json_key_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reg_path = root / "registry.json"
            policy_path = root / "policy.json"
            allow_event_path = root / "allow_event.json"
            deny_event_path = root / "deny_event.json"
            dup_path = root / "dup.json"
            out_path = root / "out.json"

            entry = repo_entry(repository="edithatogo/cli-gate-test")
            reg_path.write_text(json.dumps({"repositories": [entry]}), encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc_render = f02.main(
                    [
                        "render",
                        "--registry",
                        str(reg_path),
                        "--profiles",
                        str(PROFILES_PATH),
                        "--repository",
                        "edithatogo/cli-gate-test",
                        "--output",
                        str(policy_path),
                    ]
                )
            self.assertEqual(rc_render, 0)
            rendered = json.loads(policy_path.read_text(encoding="utf-8"))

            allow_event_path.write_text(
                json.dumps(
                    {
                        "action": "merge_pr",
                        "actor": "edithatogo",
                        "head_sha": HEAD_SHA,
                        "approval_count": 0,
                        "unresolved_conversations": 0,
                        "branch_up_to_date": True,
                        "checks": passing_checks(rendered, HEAD_SHA),
                        "bypass_requested": False,
                    }
                ),
                encoding="utf-8",
            )
            deny_checks = passing_checks(rendered, HEAD_SHA)
            deny_checks[0]["conclusion"] = "skipped"
            deny_event_path.write_text(
                json.dumps(
                    {
                        "action": "merge_pr",
                        "actor": "edithatogo",
                        "head_sha": HEAD_SHA,
                        "approval_count": 0,
                        "unresolved_conversations": 0,
                        "branch_up_to_date": True,
                        "checks": deny_checks,
                        "bypass_requested": False,
                    }
                ),
                encoding="utf-8",
            )
            with redirect_stdout(io.StringIO()):
                rc_allow = f02.main(
                    ["evaluate-gate", "--policy", str(policy_path), "--event", str(allow_event_path)]
                )
                rc_deny = f02.main(
                    ["evaluate-gate", "--policy", str(policy_path), "--event", str(deny_event_path)]
                )
            self.assertEqual(rc_allow, 0)
            self.assertEqual(rc_deny, 1)

            dup_path.write_text('{"repositories": [], "repositories": []}', encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                rc_dup = f02.main(
                    [
                        "plan",
                        "--registry",
                        str(dup_path),
                        "--profiles",
                        str(PROFILES_PATH),
                        "--observations",
                        str(policy_path),
                        "--as-of",
                        "2026-12-15",
                        "--output",
                        str(out_path),
                    ]
                )
            self.assertEqual(rc_dup, 2)

    def test_real_registry_dry_run_plan_validates_against_schema(self) -> None:
        reg_path = ROOT / "registry" / "repositories.json"
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        plan = f02.generate_enforcement_plan(
            reg,
            self.profiles,
            {},
            as_of=AS_OF,
            limit=25,
            schema_path=SCHEMA_PATH,
        )
        self.assertEqual(plan["mode"], "dry_run")
        self.assertIs(plan["write_authorized"], False)
        self.assertIs(plan["live_enforcement_verified"], False)
        self.assertEqual(plan["repository_count"], len(reg["repositories"]))
        self.assertEqual(plan["counts"]["aligned"], 0)
        evidence.schema_check(plan, SCHEMA_PATH)



class Deliverable1ContractAndAdversarialTests(unittest.TestCase):
    def setUp(self) -> None:
        self.profiles = load_profiles()
        self.assurance_controls = json.loads(
            (ROOT / "registry" / "assurance-controls.json").read_text(encoding="utf-8")
        )

    def test_build_and_validate_enforcement_contract_covers_all_tiers_and_archetypes(self) -> None:
        contract = f02.build_enforcement_contract(
            self.profiles,
            self.assurance_controls,
            schema_path=SCHEMA_PATH,
        )
        self.assertEqual(contract["contract_id"], f02.CONTRACT_ID)
        self.assertIs(contract["solo_maintainer"], True)
        self.assertEqual(contract["human_approval_required"], 0)
        self.assertIs(contract["require_code_owner_review"], False)
        self.assertIs(contract["write_activation_authorized"], False)
        self.assertIs(contract["live_enforcement_verified"], False)
        self.assertIs(contract["immutable_evidence_binding"], True)
        self.assertEqual(set(contract["risk_tiers"]), set(f02.RISK_TIER_ORDER))
        self.assertFalse(contract["risk_tiers"]["unclassified"]["eligible_for_activation"])
        self.assertTrue(contract["risk_tiers"]["high_risk"]["protect_release_tags"])
        self.assertTrue(contract["risk_tiers"]["high_risk"]["require_signed_tags"])
        self.assertTrue(contract["risk_tiers"]["published"]["protect_release_tags"])
        self.assertFalse(contract["risk_tiers"]["published"]["require_signed_tags"])
        self.assertFalse(contract["risk_tiers"]["baseline"]["protect_release_tags"])
        self.assertEqual(set(contract["archetypes"]), set(self.profiles["profiles"]))
        for profile_name, entry in contract["archetypes"].items():
            with self.subTest(profile=profile_name):
                self.assertEqual(entry["required_human_approvals"], 0)
                self.assertIs(entry["require_code_owner_review"], False)
        # Re-validates cleanly and deterministically.
        self.assertEqual(
            contract,
            f02.build_enforcement_contract(
                self.profiles,
                self.assurance_controls,
                schema_path=SCHEMA_PATH,
            ),
        )
        f02.validate_enforcement_contract(contract, schema_path=SCHEMA_PATH)

    def test_contract_rejects_tampered_approvals_codeowners_live_flags_and_digest(self) -> None:
        contract = f02.build_enforcement_contract(self.profiles, self.assurance_controls)

        def _rehash(doc: dict) -> dict:
            body = {k: v for k, v in doc.items() if k != "contract_sha256"}
            return {**body, "contract_sha256": evidence.digest(body)}

        tamper_cases = [
            ("nonzero_approvals", _rehash({**contract, "human_approval_required": 1})),
            ("bool_approvals", _rehash({**contract, "human_approval_required": False})),
            ("codeowners_enabled", _rehash({**contract, "require_code_owner_review": True})),
            ("write_authorized_true", _rehash({**contract, "write_activation_authorized": True})),
            ("live_verified_true", _rehash({**contract, "live_enforcement_verified": True})),
            ("bad_digest", {**contract, "contract_sha256": "0" * 64}),
        ]
        for label, bad in tamper_cases:
            with self.subTest(case=label):
                with self.assertRaises(f02.EnforcementPolicyError):
                    f02.validate_enforcement_contract(bad, schema_path=SCHEMA_PATH)

        # Unclassified tier cannot be flipped to activation eligible even with recomputed hash.
        bad_tier = deepcopy(contract)
        bad_tier["risk_tiers"]["unclassified"]["eligible_for_activation"] = True
        with self.assertRaises(f02.EnforcementPolicyError):
            f02.validate_enforcement_contract(_rehash(bad_tier), schema_path=SCHEMA_PATH)

    def test_adversarial_rejection_of_codeowners_and_nonzero_approvals_everywhere(self) -> None:
        # 1. Repository entry requesting CODEOWNERS review is rejected.
        with self.assertRaises(f02.EnforcementPolicyError):
            f02.render_ruleset_policy(
                repo_entry(require_code_owner_review=True),
                self.profiles,
            )
        # 2. Existing protection with CODEOWNERS is flagged as conflict, never enabled.
        rendered = f02.render_ruleset_policy(
            repo_entry(),
            self.profiles,
            existing_protection={"require_code_owner_review": True},
        )
        self.assertIs(rendered["controls"]["require_code_owner_review"], False)
        self.assertIn("existing_codeowners_review_conflict", rendered["policy_conflicts"])

        # 3. Observed active protection with CODEOWNERS enabled is detected as drift.
        obs_co = aligned_observed(rendered, require_code_owner_review=True)
        drift_eval = f02.evaluate_ruleset_drift(repo_entry(), self.profiles, obs_co, as_of=AS_OF)
        self.assertEqual(drift_eval["status"], "drifted")
        self.assertIn("codeowners_review_enabled", drift_eval["drift_items"])

        # 4. Tampering embedded github_ruleset_payload (even with recomputed policy_sha256) fails closed.
        for label, mutator in (
            (
                "payload_approvals_gt_0",
                lambda p: p["github_ruleset_payload"]["rules"][2]["parameters"].update(
                    {"required_approving_review_count": 1}
                ),
            ),
            (
                "payload_codeowners_true",
                lambda p: p["github_ruleset_payload"]["rules"][2]["parameters"].update(
                    {"require_code_owner_review": True}
                ),
            ),
            (
                "payload_strict_false",
                lambda p: p["github_ruleset_payload"]["rules"][3]["parameters"].update(
                    {"strict_required_status_checks_policy": False}
                ),
            ),
            (
                "payload_padded_context",
                lambda p: p["github_ruleset_payload"]["rules"][3]["parameters"]["required_status_checks"][0].update(
                    {"context": p["controls"]["required_status_checks"][0] + " "}
                ),
            ),
            (
                "digest_tampered",
                lambda p: p.update({"policy_sha256": "f" * 64}),
            ),
        ):
            with self.subTest(case=label):
                tampered = deepcopy(rendered)
                mutator(tampered)
                if label != "digest_tampered":
                    body = {k: v for k, v in tampered.items() if k != "policy_sha256"}
                    tampered["policy_sha256"] = evidence.digest(body)
                verdict = f02.evaluate_pr_merge_gate(
                    tampered,
                    {
                        "action": "merge_pr",
                        "actor": "edithatogo",
                        "head_sha": HEAD_SHA,
                        "approval_count": 0,
                        "unresolved_conversations": 0,
                        "branch_up_to_date": True,
                        "checks": passing_checks(rendered, HEAD_SHA),
                        "bypass_requested": False,
                    },
                )
                self.assertFalse(verdict["allowed"])
                self.assertEqual(verdict["reasons"], ["invalid_gate_input"])

        # 5. Merge event attempting to require CODEOWNERS or skip required checks is denied.
        for extra, expected_reason in (
            ({"require_code_owner_review": True}, "codeowners_review_forbidden"),
            ({"allow_skipped_checks": True}, "check_bypass_flag_forbidden"),
            ({"skip_required_checks": True}, "check_bypass_flag_forbidden"),
            ({"expected_head_sha": OTHER_SHA}, "stale_pr_head_sha"),
        ):
            with self.subTest(extra=extra):
                verdict = f02.evaluate_pr_merge_gate(
                    rendered,
                    {
                        "action": "merge_pr",
                        "actor": "edithatogo",
                        "head_sha": HEAD_SHA,
                        "approval_count": 0,
                        "unresolved_conversations": 0,
                        "branch_up_to_date": True,
                        "checks": passing_checks(rendered, HEAD_SHA),
                        "bypass_requested": False,
                        **extra,
                    },
                )
                self.assertFalse(verdict["allowed"])
                self.assertIn(expected_reason, verdict["reasons"])

    def test_stale_check_conclusion_and_release_tag_protection_gate(self) -> None:
        high_policy = f02.render_ruleset_policy(
            repo_entry(
                repository="edithatogo/example-high",
                profile="android",
                supply_chain_profile="high_risk",
            ),
            self.profiles,
        )
        # Stale conclusion on exact HEAD_SHA is denied.
        stale_checks = passing_checks(high_policy, HEAD_SHA)
        stale_checks[0]["conclusion"] = "stale"
        verdict = f02.evaluate_pr_merge_gate(
            high_policy,
            {
                "action": "merge_pr",
                "actor": "edithatogo",
                "head_sha": HEAD_SHA,
                "approval_count": 0,
                "unresolved_conversations": 0,
                "branch_up_to_date": True,
                "checks": stale_checks,
                "bypass_requested": False,
            },
        )
        self.assertFalse(verdict["allowed"])
        self.assertTrue(any(r.startswith("check_failed:") and r.endswith(":stale") for r in verdict["reasons"]))

        # Release tag deletion and unsigned tag updates are denied on high_risk.
        tag_del = f02.evaluate_pr_merge_gate(
            high_policy,
            {"action": "delete_tag", "actor": "edithatogo", "head_sha": HEAD_SHA, "bypass_requested": False},
        )
        self.assertFalse(tag_del["allowed"])
        self.assertIn("release_tag_deletion_blocked", tag_del["reasons"])

        tag_unsigned = f02.evaluate_pr_merge_gate(
            high_policy,
            {
                "action": "update_tag",
                "actor": "edithatogo",
                "head_sha": HEAD_SHA,
                "signed_tag_verified": False,
                "bypass_requested": False,
            },
        )
        self.assertFalse(tag_unsigned["allowed"])
        self.assertIn("release_tag_update_blocked", tag_unsigned["reasons"])
        self.assertIn("unsigned_tag_blocked", tag_unsigned["reasons"])

    def test_cli_contract_subcommand_outputs_valid_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "contract.json"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = f02.main(
                    [
                        "contract",
                        "--profiles",
                        str(PROFILES_PATH),
                        "--assurance-controls",
                        str(ROOT / "registry" / "assurance-controls.json"),
                        "--output",
                        str(out_path),
                    ]
                )
            self.assertEqual(rc, 0)
            summary = json.loads(buf.getvalue())
            self.assertEqual(summary["human_approval_required"], 0)
            self.assertIs(summary["require_code_owner_review"], False)
            self.assertIs(summary["write_activation_authorized"], False)
            written = json.loads(out_path.read_text(encoding="utf-8"))
            f02.validate_enforcement_contract(written, schema_path=SCHEMA_PATH)


class Deliverable4BlockersExceptionsAndRollbackTests(unittest.TestCase):
    def setUp(self) -> None:
        self.profiles = load_profiles()

    def test_user_owned_merge_queue_entitlement_gap_becomes_dated_owned_blocker(self) -> None:
        entry = repo_entry(
            repository="edithatogo/user-repo",
            owner_type="User",
            requested_features=["merge_queue"],
        )
        obs = {
            "archived": False,
            "disabled": False,
            "owner_type": "User",
            "rulesets_readable": True,
            "branch_protection_readable": True,
            "admin_write_permitted": True,
            "http_status": 200,
            "active": False,
        }
        res = f02.evaluate_ruleset_drift(entry, self.profiles, obs, as_of=AS_OF)
        self.assertEqual(res["status"], "manual_external_blocker")
        self.assertEqual(res["blocker_kind"], "plan_entitlement_unsupported")
        self.assertEqual(res["reason"], "user_owned_entitlement_unsupported:merge_queue")
        blk = res["blocker_record"]
        self.assertIsNotNone(blk)
        self.assertEqual(blk["status"], "blocked_external")
        self.assertIs(blk["applied"], False)
        self.assertIs(blk["write_authorized"], False)
        self.assertEqual(blk["owner"], "edithatogo")
        self.assertEqual(blk["recorded_at"], AS_OF.isoformat())
        self.assertEqual(blk["owner_type"], "User")
        self.assertEqual(blk["entitlement_feature"], "merge_queue")
        f02.validate_manual_external_blocker_record(blk, schema_path=SCHEMA_PATH)

    def test_fabricated_success_rejected_on_403_admins_only_or_unsupported_entitlement(self) -> None:
        observations = [
            (
                "http_403_admin_denied",
                {
                    "rulesets_readable": False,
                    "branch_protection_readable": False,
                    "admin_write_permitted": False,
                    "http_status": 403,
                },
            ),
            (
                "admins_only_no_write",
                {
                    "rulesets_readable": True,
                    "branch_protection_readable": True,
                    "admin_write_permitted": False,
                    "http_status": 200,
                },
            ),
            (
                "user_owned_merge_queue",
                {
                    "owner_type": "User",
                    "requested_features": ["merge_queue"],
                    "rulesets_readable": True,
                    "branch_protection_readable": True,
                    "admin_write_permitted": True,
                    "http_status": 200,
                },
            ),
            (
                "plan_entitlement_blocked",
                {
                    "entitlement_blocked": True,
                    "rulesets_readable": True,
                    "branch_protection_readable": True,
                    "admin_write_permitted": True,
                    "http_status": 403,
                },
            ),
            ("missing_observation", None),
        ]
        for label, obs in observations:
            for fake_status in ("applied", "success", "enforced", "verified", "live"):
                with self.subTest(case=label, fake_status=fake_status):
                    claim = {
                        "repository": "edithatogo/example-py",
                        "status": fake_status,
                        "applied": True,
                        "write_authorized": True,
                    }
                    with self.assertRaises(f02.EnforcementPolicyError):
                        f02.validate_enforcement_outcome_claim(claim, obs, schema_path=SCHEMA_PATH)

        # Even with full observation, claiming applied without write_authorized=True fails closed.
        with self.assertRaises(f02.EnforcementPolicyError):
            f02.validate_enforcement_outcome_claim(
                {"repository": "edithatogo/example-py", "status": "applied", "write_authorized": False},
                {
                    "rulesets_readable": True,
                    "branch_protection_readable": True,
                    "admin_write_permitted": True,
                    "http_status": 200,
                },
            )

        # Blocker record itself rejects fabricated status/applied or missing owner/date/bad digest.
        valid_blk = f02.build_manual_external_blocker_record(
            "edithatogo/example-py",
            "github_app_admin_permission_limited",
            reason="github_app_lacks_administration_read",
            owner="edithatogo",
            recorded_at=AS_OF,
            http_status=403,
        )
        self.assertEqual(
            f02.validate_enforcement_outcome_claim(valid_blk, {"http_status": 403})["status"],
            "blocked_external",
        )
        for bad_kwargs in (
            {"owner": ""},
            {"owner": "   "},
            {"reason": ""},
            {"review_after": date(2026, 12, 1)},
        ):
            with self.subTest(bad_kwargs=bad_kwargs):
                with self.assertRaises(f02.EnforcementPolicyError):
                    f02.build_manual_external_blocker_record(
                        "edithatogo/example-py",
                        "admin_write_permission_required",
                        reason=bad_kwargs.get("reason", "admins only"),
                        owner=bad_kwargs.get("owner", "edithatogo"),
                        recorded_at=AS_OF,
                        review_after=bad_kwargs.get("review_after"),
                    )

        tampered_blk = {**valid_blk, "status": "applied", "applied": True}
        with self.assertRaises(f02.EnforcementPolicyError):
            f02.validate_manual_external_blocker_record(tampered_blk)

    def test_unowned_unrationalized_or_expired_exceptions_are_rejected_and_audited(self) -> None:
        absent_obs = {
            "archived": False,
            "disabled": False,
            "rulesets_readable": True,
            "branch_protection_readable": True,
            "admin_write_permitted": True,
            "http_status": 404,
            "active": False,
        }
        bad_exceptions = [
            (
                "missing_owner",
                {"control": "ruleset", "reason": "Temporary hold", "review_after": "2027-02-01"},
                "exception_missing_owner",
            ),
            (
                "whitespace_owner",
                {"control": "ruleset", "owner": "   ", "reason": "Temporary hold", "review_after": "2027-02-01"},
                "exception_missing_owner",
            ),
            (
                "missing_rationale",
                {"control": "ruleset", "owner": "edithatogo", "review_after": "2027-02-01"},
                "exception_missing_rationale",
            ),
            (
                "expired_date",
                {
                    "control": "ruleset",
                    "owner": "edithatogo",
                    "reason": "Old waiver",
                    "review_after": "2026-12-01",
                },
                "exception_expired",
            ),
            (
                "malformed_date",
                {
                    "control": "ruleset",
                    "owner": "edithatogo",
                    "reason": "Bad date",
                    "review_after": "2027-99-99",
                },
                "exception_invalid_expiry",
            ),
            (
                "expiry_before_creation",
                {
                    "control": "ruleset",
                    "owner": "edithatogo",
                    "reason": "Impossible range",
                    "created_at": "2027-03-01",
                    "review_after": "2027-02-01",
                },
                "exception_expiry_before_creation",
            ),
        ]
        for label, exc, expected_reason in bad_exceptions:
            with self.subTest(case=label):
                entry = repo_entry(exceptions=[exc])
                res = f02.evaluate_ruleset_drift(entry, self.profiles, absent_obs, as_of=AS_OF)
                self.assertNotEqual(res["status"], "exception_active")
                self.assertEqual(res["status"], "drifted")
                audit_rec = res["exception_audit_record"]
                self.assertIsNotNone(audit_rec)
                self.assertEqual(audit_rec["action_type"], "exception_reject")
                self.assertIn(expected_reason, audit_rec["rejection_reasons"])
                f02.validate_exception_audit_record(audit_rec, schema_path=SCHEMA_PATH)

                # Tampering a rejected exception audit record into active fails closed.
                forged = {**audit_rec, "action_type": "exception_grant", "status": "active", "rejection_reasons": []}
                body = {k: v for k, v in forged.items() if k != "audit_sha256"}
                forged["audit_sha256"] = evidence.digest(body)
                with self.assertRaises(f02.EnforcementPolicyError):
                    f02.validate_exception_audit_record(forged, schema_path=SCHEMA_PATH)

    def test_rollback_plan_validation_and_tamper_resistance(self) -> None:
        entry = repo_entry(profile="python", supply_chain_profile="baseline")
        policy = f02.render_ruleset_policy(entry, self.profiles)

        # Case 1: Previously absent -> remove_introduced_f02_ruleset
        rb_absent = f02.build_rollback_plan(policy, {"active": False}, schema_path=SCHEMA_PATH)
        self.assertIs(rb_absent["previous_state_present"], False)
        self.assertIsNone(rb_absent["previous_snapshot_sha256"])
        self.assertEqual(rb_absent["rollback_action"], "remove_introduced_f02_ruleset")
        self.assertIs(rb_absent["write_authorized"], False)

        # Case 2: Previously active -> restore_previous_ruleset_snapshot with digest
        prev_obs = aligned_observed(policy, block_force_push=False)
        rb_active = f02.build_rollback_plan(policy, prev_obs, schema_path=SCHEMA_PATH)
        self.assertIs(rb_active["previous_state_present"], True)
        self.assertEqual(rb_active["previous_snapshot_sha256"], evidence.digest(prev_obs))
        self.assertEqual(rb_active["rollback_action"], "restore_previous_ruleset_snapshot")

        # Tampering fails closed.
        for bad in (
            {**rb_active, "previous_snapshot_sha256": None},
            {**rb_active, "rollback_action": "remove_introduced_f02_ruleset"},
            {**rb_active, "write_authorized": True},
            {**rb_active, "rollback_plan_sha256": "0" * 64},
            {**rb_active, "verification_steps": []},
        ):
            with self.subTest(bad_keys=sorted(bad.keys())):
                with self.assertRaises(f02.EnforcementPolicyError):
                    f02.validate_rollback_plan(bad, schema_path=SCHEMA_PATH)


class Deliverable5OfflineSimulationAndBatchPlannerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.profiles = load_profiles()

    def _valid_branch_ruleset(self, name: str, include: list[str], exclude: list[str] | None = None) -> dict:
        return {
            "name": name,
            "target": "branch",
            "enforcement": "active",
            "conditions": {"ref_name": {"include": include, "exclude": exclude or []}},
            "bypass_actors": [
                {
                    "actor_type": "RepositoryRole",
                    "actor_id": 5,
                    "bypass_mode": "always",
                    "audit_required": True,
                }
            ],
            "rules": [
                {"type": "deletion"},
                {"type": "non_fast_forward"},
                {
                    "type": "pull_request",
                    "parameters": {
                        "required_approving_review_count": 0,
                        "require_code_owner_review": False,
                        "required_review_thread_resolution": True,
                    },
                },
                {
                    "type": "required_status_checks",
                    "parameters": {
                        "strict_required_status_checks_policy": True,
                        "required_status_checks": [{"context": "python-ci"}],
                    },
                },
            ],
        }

    def _valid_tag_ruleset(
        self,
        name: str,
        include: list[str],
        *,
        signed: bool = False,
        exclude: list[str] | None = None,
    ) -> dict:
        rules = [{"type": "deletion"}, {"type": "update"}]
        if signed:
            rules.append({"type": "required_signatures"})
        return {
            "name": name,
            "target": "tag",
            "enforcement": "active",
            "conditions": {"ref_name": {"include": include, "exclude": exclude or []}},
            "bypass_actors": [],
            "rules": rules,
        }

    def test_detect_ruleset_conflicts_across_overlapping_branches_and_tags(self) -> None:
        # Overlapping branch rulesets: ~DEFAULT_BRANCH vs refs/heads/main
        rs_main = self._valid_branch_ruleset("f02-main", ["refs/heads/main"])
        rs_default = self._valid_branch_ruleset("legacy-default", ["~DEFAULT_BRANCH"])
        conflicts = f02.detect_ruleset_conflicts([rs_main, rs_default], default_branch="main")
        self.assertTrue(any(c["conflict_kind"] == "overlapping_target_rulesets" for c in conflicts))

        # Wildcard branch overlap: refs/heads/release/* vs refs/heads/*
        rs_wild = self._valid_branch_ruleset("all-branches", ["refs/heads/*"])
        rs_rel = self._valid_branch_ruleset("release-branches", ["refs/heads/release/*"])
        wild_conflicts = f02.detect_ruleset_conflicts([rs_wild, rs_rel], default_branch="main")
        self.assertTrue(any(c["conflict_kind"] == "overlapping_target_rulesets" for c in wild_conflicts))

        # Properly excluded branch does NOT conflict.
        rs_wild_excl = self._valid_branch_ruleset(
            "non-main-branches", ["refs/heads/*"], exclude=["refs/heads/main"]
        )
        self.assertEqual(f02.detect_ruleset_conflicts([rs_main, rs_wild_excl], default_branch="main"), [])

        # Overlapping tag rulesets with contradictory signature posture.
        tag_a = self._valid_tag_ruleset("f02-tags", ["refs/tags/v*"], signed=True)
        tag_b = self._valid_tag_ruleset("legacy-tags", ["refs/tags/*"], signed=False)
        tag_conflicts = f02.detect_ruleset_conflicts([tag_a, tag_b], default_branch="main")
        kinds = {c["conflict_kind"] for c in tag_conflicts}
        self.assertIn("overlapping_target_rulesets", kinds)
        self.assertIn("conflicting_tag_signature_policy", kinds)

        # Ruleset violating approval_count > 0 or CODEOWNERS or unaudited bypass is flagged.
        bad_rs = deepcopy(rs_main)
        bad_rs["rules"][2]["parameters"]["required_approving_review_count"] = 2
        bad_rs["rules"][2]["parameters"]["require_code_owner_review"] = True
        bad_rs["bypass_actors"] = [{"actor_type": "Team", "actor_id": 9, "bypass_mode": "always"}]
        inv_conflicts = f02.detect_ruleset_conflicts([bad_rs], default_branch="main")
        inv_kinds = {c["conflict_kind"] for c in inv_conflicts}
        self.assertIn("conflicting_approval_requirement", inv_kinds)
        self.assertIn("conflicting_codeowners_requirement", inv_kinds)
        self.assertIn("conflicting_bypass_actors", inv_kinds)

    def test_simulate_ruleset_changes_partitions_conflict_free_batches_and_routes_blockers(self) -> None:
        absent_obs = {
            "archived": False,
            "disabled": False,
            "rulesets_readable": True,
            "branch_protection_readable": True,
            "admin_write_permitted": True,
            "http_status": 404,
            "active": False,
        }
        aligned_entry = repo_entry(
            repository="edithatogo/aligned-py",
            profile="python",
            supply_chain_profile="baseline",
        )
        aligned_pol = f02.render_ruleset_policy(aligned_entry, self.profiles)

        inventory = {
            "repositories": [
                repo_entry(repository="edithatogo/high-1", profile="android", supply_chain_profile="high_risk"),
                repo_entry(repository="edithatogo/high-2", profile="android", supply_chain_profile="high_risk"),
                repo_entry(repository="edithatogo/high-3", profile="android", supply_chain_profile="high_risk"),
                repo_entry(repository="edithatogo/pub-1", profile="data-pipeline", supply_chain_profile="published"),
                repo_entry(repository="edithatogo/base-1", profile="python", supply_chain_profile="baseline"),
                repo_entry(
                    repository="edithatogo/base-unowned-exc",
                    profile="python",
                    supply_chain_profile="baseline",
                    exceptions=[
                        {
                            "control": "ruleset",
                            "reason": "Missing owner waiver",
                            "review_after": "2027-03-01",
                        }
                    ],
                ),
                aligned_entry,
                repo_entry(repository="edithatogo/conflict-repo", profile="python", supply_chain_profile="baseline"),
                repo_entry(repository="edithatogo/admin-403", profile="rust", supply_chain_profile="baseline"),
                repo_entry(
                    repository="edithatogo/user-mq-blocked",
                    profile="python",
                    supply_chain_profile="baseline",
                    owner_type="User",
                    requested_features=["merge_queue"],
                ),
                repo_entry(
                    repository="edithatogo/valid-exc",
                    profile="python",
                    supply_chain_profile="baseline",
                    exceptions=[
                        {
                            "control": "ruleset",
                            "owner": "edithatogo",
                            "reason": "Awaiting hosted canary qualification",
                            "review_after": "2027-02-01",
                        }
                    ],
                ),
                repo_entry(
                    repository="edithatogo/unclassified-held",
                    profile="empty-or-unclassified",
                    supply_chain_profile="none",
                ),
                repo_entry(repository="edithatogo/archived-repo", profile="python", supply_chain_profile="baseline"),
            ]
        }
        observations = {
            "edithatogo/high-1": absent_obs,
            "edithatogo/high-2": absent_obs,
            "edithatogo/high-3": absent_obs,
            "edithatogo/pub-1": absent_obs,
            "edithatogo/base-1": absent_obs,
            "edithatogo/base-unowned-exc": absent_obs,
            "edithatogo/aligned-py": aligned_observed(aligned_pol),
            "edithatogo/conflict-repo": {
                **absent_obs,
                "existing_rulesets": [
                    self._valid_branch_ruleset("legacy-main", ["~DEFAULT_BRANCH"]),
                ],
            },
            "edithatogo/admin-403": {
                "rulesets_readable": False,
                "branch_protection_readable": False,
                "admin_write_permitted": False,
                "http_status": 403,
            },
            "edithatogo/user-mq-blocked": {**absent_obs, "owner_type": "User"},
            "edithatogo/valid-exc": absent_obs,
            "edithatogo/unclassified-held": absent_obs,
            "edithatogo/archived-repo": {"archived": True},
        }

        sim = f02.simulate_ruleset_changes(
            inventory,
            self.profiles,
            observations,
            as_of=AS_OF,
            batch_size=2,
            schema_path=SCHEMA_PATH,
        )
        # Determinism check
        sim2 = f02.simulate_ruleset_changes(
            inventory,
            self.profiles,
            observations,
            as_of=AS_OF,
            batch_size=2,
            schema_path=SCHEMA_PATH,
        )
        self.assertEqual(sim, sim2)

        # Safety flags remain strictly offline / non-mutating.
        self.assertEqual(sim["mode"], "offline_simulation")
        self.assertIs(sim["write_authorized"], False)
        self.assertIs(sim["live_enforcement_verified"], False)
        self.assertIs(sim["hosted_canary_verified"], False)
        self.assertIs(sim["estate_rollout_verified"], False)
        self.assertEqual(sim["human_approval_required"], 0)
        self.assertIs(sim["require_code_owner_review"], False)

        # Eligible repos: 3 high_risk + 1 published + 2 baseline (including base-unowned-exc whose unowned exception failed closed) = 6
        self.assertEqual(sim["counts"]["eligible_for_batch"], 6)
        self.assertEqual(sim["counts"]["aligned"], 1)
        self.assertEqual(sim["counts"]["manual_external_blocker"], 2)
        self.assertEqual(sim["counts"]["exception_active"], 1)
        self.assertEqual(sim["counts"]["held_conflict"], 1)
        self.assertEqual(sim["counts"]["held_unclassified"], 1)
        self.assertEqual(sim["counts"]["not_applicable"], 1)
        self.assertEqual(sim["counts"]["simulations_failed"], 0)

        # Tier-homogeneous conflict-free batches of size <= 2 ordered high_risk -> published -> baseline:
        # Batch 1: high-1, high-2 (high_risk)
        # Batch 2: high-3 (high_risk)
        # Batch 3: pub-1 (published)
        # Batch 4: base-1, base-unowned-exc (baseline)
        self.assertEqual(len(sim["batches"]), 4)
        self.assertEqual([b["risk_tier"] for b in sim["batches"]], ["high_risk", "high_risk", "published", "baseline"])
        self.assertEqual(sim["batches"][0]["repositories"], ["edithatogo/high-1", "edithatogo/high-2"])
        self.assertEqual(sim["batches"][1]["repositories"], ["edithatogo/high-3"])
        self.assertEqual(sim["batches"][2]["repositories"], ["edithatogo/pub-1"])
        self.assertEqual(sim["batches"][3]["repositories"], ["edithatogo/base-1", "edithatogo/base-unowned-exc"])

        # Zero conflicting, blocked, unclassified, or archived repos appear in any batch.
        batched_repos = [r for b in sim["batches"] for r in b["repositories"]]
        self.assertEqual(len(batched_repos), len(set(batched_repos)))
        for excluded in (
            "edithatogo/conflict-repo",
            "edithatogo/admin-403",
            "edithatogo/user-mq-blocked",
            "edithatogo/valid-exc",
            "edithatogo/unclassified-held",
            "edithatogo/archived-repo",
        ):
            self.assertNotIn(excluded, batched_repos)

        # Conflict report captures overlapping target on conflict-repo.
        self.assertIn("edithatogo/conflict-repo", sim["conflict_reports"])
        self.assertTrue(
            any(
                c["conflict_kind"] == "overlapping_target_rulesets"
                for c in sim["conflict_reports"]["edithatogo/conflict-repo"]
            )
        )

        # Blockers are dated, owned, and never marked applied.
        blocker_by_repo = {b["repository"]: b for b in sim["manual_external_blockers"]}
        self.assertEqual(set(blocker_by_repo), {"edithatogo/admin-403", "edithatogo/user-mq-blocked"})
        self.assertEqual(blocker_by_repo["edithatogo/admin-403"]["blocker_kind"], "github_app_admin_permission_limited")
        self.assertEqual(blocker_by_repo["edithatogo/user-mq-blocked"]["blocker_kind"], "plan_entitlement_unsupported")
        self.assertEqual(blocker_by_repo["edithatogo/user-mq-blocked"]["entitlement_feature"], "merge_queue")
        for blk in blocker_by_repo.values():
            f02.validate_manual_external_blocker_record(blk, schema_path=SCHEMA_PATH)

        # Exception audit records capture both active grant and unowned rejection.
        exc_by_repo = {e["repository"]: e for e in sim["exception_audit_records"]}
        self.assertEqual(exc_by_repo["edithatogo/valid-exc"]["action_type"], "exception_grant")
        self.assertEqual(exc_by_repo["edithatogo/base-unowned-exc"]["action_type"], "exception_reject")
        self.assertIn("exception_missing_owner", exc_by_repo["edithatogo/base-unowned-exc"]["rejection_reasons"])

        # High-risk simulation battery covers all required allow/deny scenarios including release tags.
        high_sim = next(s for s in sim["simulations"] if s["repository"] == "edithatogo/high-1")
        self.assertTrue(high_sim["simulation_executed"])
        self.assertTrue(high_sim["simulation_passed"])
        sc_ids = {row["scenario_id"] for row in high_sim["scenario_results"]}
        for required_sc in (
            "safe_pr_zero_approvals",
            "missing_required_check",
            "failed_required_check",
            "skipped_required_check",
            "cancelled_required_check",
            "queued_required_check",
            "not_started_required_check",
            "stale_head_sha_check",
            "stale_branch_behind_base",
            "unauthorized_bypass_attempt",
            "force_push_attempt",
            "branch_deletion_attempt",
            "audited_owner_recovery",
            "release_tag_deletion_attempt",
            "unsigned_release_tag_attempt",
        ):
            self.assertIn(required_sc, sc_ids)

    def test_plan_conflict_free_batches_rejects_conflicts_unclassified_and_bool_batch_size(self) -> None:
        entry = repo_entry(repository="edithatogo/ok-repo")
        pol = f02.render_ruleset_policy(entry, self.profiles)
        rb = f02.build_rollback_plan(pol, {"active": False})
        valid_item = {"repository": "edithatogo/ok-repo", "risk_tier": "baseline", "conflicts": [], "rollback_plan": rb}

        with self.assertRaises(f02.EnforcementPolicyError):
            f02.plan_conflict_free_batches([valid_item], batch_size=True)
        with self.assertRaises(f02.EnforcementPolicyError):
            f02.plan_conflict_free_batches([valid_item], batch_size=0)
        with self.assertRaises(f02.EnforcementPolicyError):
            f02.plan_conflict_free_batches([{**valid_item, "conflicts": [{"conflict_kind": "overlapping_target_rulesets"}]}])
        with self.assertRaises(f02.EnforcementPolicyError):
            f02.plan_conflict_free_batches([{**valid_item, "risk_tier": "unclassified"}])
        with self.assertRaises(f02.EnforcementPolicyError):
            f02.plan_conflict_free_batches([valid_item, {**valid_item, "repository": "edithatogo/OK-REPO"}])

    def test_cli_simulate_end_to_end_and_real_registry_offline_simulation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inv_path = root / "inventory.json"
            obs_path = root / "obs.json"
            out_path = root / "sim.json"
            inv_path.write_text(
                json.dumps({"repositories": [repo_entry(repository="edithatogo/sim-cli-repo")]}),
                encoding="utf-8",
            )
            obs_path.write_text(
                json.dumps(
                    {
                        "edithatogo/sim-cli-repo": {
                            "archived": False,
                            "disabled": False,
                            "rulesets_readable": True,
                            "branch_protection_readable": True,
                            "admin_write_permitted": True,
                            "http_status": 404,
                            "active": False,
                        }
                    }
                ),
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = f02.main(
                    [
                        "simulate",
                        "--inventory",
                        str(inv_path),
                        "--profiles",
                        str(PROFILES_PATH),
                        "--observations",
                        str(obs_path),
                        "--as-of",
                        "2026-12-16",
                        "--batch-size",
                        "5",
                        "--output",
                        str(out_path),
                    ]
                )
            self.assertEqual(rc, 0)
            written = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(written["mode"], "offline_simulation")
            self.assertEqual(written["counts"]["eligible_for_batch"], 1)
            self.assertEqual(written["counts"]["batch_count"], 1)
            self.assertIs(written["write_authorized"], False)

        # Real 183-repo registry with empty observations routes all repos fail-closed (0 batches, 0 fabricated).
        reg = json.loads((ROOT / "registry" / "repositories.json").read_text(encoding="utf-8"))
        real_sim = f02.simulate_ruleset_changes(
            reg,
            self.profiles,
            {},
            as_of=date(2026, 12, 16),
            batch_size=10,
            schema_path=SCHEMA_PATH,
        )
        self.assertEqual(real_sim["repository_count"], len(reg["repositories"]))
        self.assertEqual(real_sim["counts"]["eligible_for_batch"], 0)
        self.assertEqual(real_sim["counts"]["batch_count"], 0)
        self.assertEqual(
            real_sim["counts"]["manual_external_blocker"] + real_sim["counts"]["held_unclassified"],
            len(reg["repositories"]),
        )

    def test_candidate_rulesets_are_validated_and_simulated_not_silently_replaced_by_desired_policy(self) -> None:
        absent_obs = {
            "archived": False,
            "disabled": False,
            "rulesets_readable": True,
            "branch_protection_readable": True,
            "admin_write_permitted": True,
            "http_status": 404,
            "active": False,
        }
        entry = repo_entry(repository="edithatogo/cand-py", profile="python", supply_chain_profile="baseline")
        desired = f02.render_ruleset_policy(entry, self.profiles)
        valid_payload = deepcopy(desired["github_ruleset_payload"])
        inventory = {"repositories": [entry]}
        observations = {"edithatogo/cand-py": absent_obs}

        # Positive control: compliant supplied candidate ruleset passes simulation and enters batch.
        sim_ok = f02.simulate_ruleset_changes(
            inventory,
            self.profiles,
            observations,
            as_of=AS_OF,
            proposed_changes_by_repo={"edithatogo/cand-py": {"rulesets": [valid_payload]}},
            schema_path=SCHEMA_PATH,
        )
        self.assertEqual(sim_ok["counts"]["eligible_for_batch"], 1)
        self.assertEqual(sim_ok["counts"]["simulations_passed"], 1)
        self.assertEqual(sim_ok["counts"]["simulations_failed"], 0)
        self.assertEqual(sim_ok["simulations"][0]["route"], "eligible_batch")
        self.assertIs(sim_ok["simulations"][0]["simulation_passed"], True)

        # Negative controls: disabled, evaluate-only, incomplete, or invariant-violating candidate rulesets fail closed.
        disabled_rs = deepcopy(valid_payload)
        disabled_rs["enforcement"] = "disabled"

        evaluate_rs = deepcopy(valid_payload)
        evaluate_rs["enforcement"] = "evaluate"

        no_force_push_rs = deepcopy(valid_payload)
        no_force_push_rs["rules"] = [r for r in no_force_push_rs["rules"] if r.get("type") != "non_fast_forward"]

        no_deletion_rs = deepcopy(valid_payload)
        no_deletion_rs["rules"] = [r for r in no_deletion_rs["rules"] if r.get("type") != "deletion"]

        missing_check_rs = deepcopy(valid_payload)
        for r in missing_check_rs["rules"]:
            if r.get("type") == "required_status_checks":
                r["parameters"]["required_status_checks"] = [{"context": "python-ci"}]

        padded_check_rs = deepcopy(valid_payload)
        for rule in padded_check_rs["rules"]:
            if rule["type"] == "required_status_checks":
                for check in rule["parameters"]["required_status_checks"]:
                    if check["context"] == "privacy-secrets":
                        check["context"] += " "

        nonstrict_rs = deepcopy(valid_payload)
        for r in nonstrict_rs["rules"]:
            if r.get("type") == "required_status_checks":
                r["parameters"]["strict_required_status_checks_policy"] = False

        nonzero_approval_rs = deepcopy(valid_payload)
        for r in nonzero_approval_rs["rules"]:
            if r.get("type") == "pull_request":
                r["parameters"]["required_approving_review_count"] = 1

        codeowners_rs = deepcopy(valid_payload)
        for r in codeowners_rs["rules"]:
            if r.get("type") == "pull_request":
                r["parameters"]["require_code_owner_review"] = True

        bad_cases = [
            ("disabled_ruleset", [disabled_rs], "force_push_attempt", "candidate_ruleset_enforcement_not_active:disabled"),
            ("evaluate_mode_ruleset", [evaluate_rs], "branch_deletion_attempt", "candidate_ruleset_enforcement_not_active:evaluate"),
            ("missing_force_push", [no_force_push_rs], "force_push_attempt", "candidate_missing_force_push_protection"),
            ("missing_branch_deletion", [no_deletion_rs], "branch_deletion_attempt", "candidate_missing_branch_deletion_protection"),
            ("missing_required_check", [missing_check_rs], "skipped_required_check", "candidate_missing_required_check:privacy-secrets"),
            ("padded_check", [padded_check_rs], "safe_pr_zero_approvals", "candidate_missing_required_check:privacy-secrets"),
            ("nonstrict_status_checks", [nonstrict_rs], "stale_branch_behind_base", "candidate_missing_strict_status_checks"),
            ("nonzero_approvals", [nonzero_approval_rs], "safe_pr_zero_approvals", "candidate_nonzero_or_invalid_human_approvals"),
            ("codeowners_required", [codeowners_rs], "safe_pr_zero_approvals", "candidate_codeowners_review_forbidden"),
            ("empty_rulesets_list", [], "force_push_attempt", "candidate_missing_active_default_branch_ruleset"),
        ]

        for label, cand_rulesets, expected_failing_sc, expected_defect_detail in bad_cases:
            with self.subTest(case=label):
                sim_bad = f02.simulate_ruleset_changes(
                    inventory,
                    self.profiles,
                    observations,
                    as_of=AS_OF,
                    proposed_changes_by_repo={"edithatogo/cand-py": {"rulesets": cand_rulesets}},
                    schema_path=SCHEMA_PATH,
                )
                self.assertEqual(sim_bad["counts"]["eligible_for_batch"], 0)
                self.assertEqual(sim_bad["counts"]["batch_count"], 0)
                self.assertEqual(sim_bad["batches"], [])
                self.assertEqual(sim_bad["counts"]["simulations_passed"], 0)
                self.assertEqual(sim_bad["counts"]["simulations_failed"], 1)
                self.assertEqual(sim_bad["counts"]["held_simulation_failed"], 1)
                repo_sim = sim_bad["simulations"][0]
                self.assertEqual(repo_sim["route"], "held_simulation_failed")
                self.assertIs(repo_sim["simulation_executed"], True)
                self.assertIs(repo_sim["simulation_passed"], False)
                sc_map = {row["scenario_id"]: row for row in repo_sim["scenario_results"]}
                self.assertIs(sc_map[expected_failing_sc]["matched_expectation"], False)
                defect_details = {c["detail"] for c in sim_bad["conflict_reports"]["edithatogo/cand-py"]}
                self.assertIn(expected_defect_detail, defect_details)

        # High-risk candidate missing release tag protection / signed tags also fails closed.
        hr_entry = repo_entry(repository="edithatogo/cand-hr", profile="android", supply_chain_profile="high_risk")
        hr_desired = f02.render_ruleset_policy(hr_entry, self.profiles)
        hr_no_tags = deepcopy(hr_desired["github_ruleset_payload"])
        hr_no_tags.pop("tag_protection", None)
        sim_hr = f02.simulate_ruleset_changes(
            {"repositories": [hr_entry]},
            self.profiles,
            {"edithatogo/cand-hr": absent_obs},
            as_of=AS_OF,
            proposed_changes_by_repo={"edithatogo/cand-hr": {"rulesets": [hr_no_tags]}},
            schema_path=SCHEMA_PATH,
        )
        self.assertEqual(sim_hr["counts"]["eligible_for_batch"], 0)
        self.assertEqual(sim_hr["simulations"][0]["route"], "held_simulation_failed")
        self.assertIs(sim_hr["simulations"][0]["simulation_passed"], False)
        hr_sc = {row["scenario_id"]: row for row in sim_hr["simulations"][0]["scenario_results"]}
        self.assertIs(hr_sc["release_tag_deletion_attempt"]["matched_expectation"], False)
        self.assertIs(hr_sc["unsigned_release_tag_attempt"]["matched_expectation"], False)

    def test_extra_required_checks_recomputes_drift_for_aligned_repo_and_plans_update_with_rollback(self) -> None:
        entry = repo_entry(repository="edithatogo/aligned-upgrade", profile="python", supply_chain_profile="baseline")
        baseline_pol = f02.render_ruleset_policy(entry, self.profiles)
        obs_aligned = aligned_observed(baseline_pol)

        # Without extra_required_checks, repository is aligned (no update batch, no rollback plan).
        sim_base = f02.simulate_ruleset_changes(
            {"repositories": [entry]},
            self.profiles,
            {"edithatogo/aligned-upgrade": obs_aligned},
            as_of=AS_OF,
            schema_path=SCHEMA_PATH,
        )
        self.assertEqual(sim_base["counts"]["aligned"], 1)
        self.assertEqual(sim_base["counts"]["eligible_for_batch"], 0)
        self.assertEqual(sim_base["rollback_plans"], [])

        # Adding a newly proposed required check must recompute drift BEFORE routing:
        # route into an update batch with a rollback plan restoring the previous snapshot.
        sim_aug = f02.simulate_ruleset_changes(
            {"repositories": [entry]},
            self.profiles,
            {"edithatogo/aligned-upgrade": obs_aligned},
            as_of=AS_OF,
            proposed_changes_by_repo={
                "edithatogo/aligned-upgrade": {"extra_required_checks": ["custom-security-gate"]}
            },
            schema_path=SCHEMA_PATH,
        )
        self.assertEqual(sim_aug["counts"]["aligned"], 0)
        self.assertEqual(sim_aug["counts"]["eligible_for_batch"], 1)
        self.assertEqual(sim_aug["counts"]["batch_count"], 1)
        self.assertEqual(sim_aug["batches"][0]["repositories"], ["edithatogo/aligned-upgrade"])
        self.assertEqual(sim_aug["simulations"][0]["route"], "eligible_batch")
        self.assertIs(sim_aug["simulations"][0]["simulation_passed"], True)
        self.assertEqual(len(sim_aug["rollback_plans"]), 1)
        rb = sim_aug["rollback_plans"][0]
        f02.validate_rollback_plan(rb, schema_path=SCHEMA_PATH)
        self.assertIs(rb["previous_state_present"], True)
        self.assertEqual(rb["rollback_action"], "restore_previous_ruleset_snapshot")
        self.assertEqual(rb["proposed_policy_sha256"], sim_aug["simulations"][0]["policy_sha256"])
        self.assertNotEqual(rb["proposed_policy_sha256"], baseline_pol["policy_sha256"])

        # If admin write is NOT permitted on that newly-drifted repo, route to manual_external_blocker.
        obs_no_write = {**obs_aligned, "admin_write_permitted": False}
        sim_blocked = f02.simulate_ruleset_changes(
            {"repositories": [entry]},
            self.profiles,
            {"edithatogo/aligned-upgrade": obs_no_write},
            as_of=AS_OF,
            proposed_changes_by_repo={
                "edithatogo/aligned-upgrade": {"extra_required_checks": ["custom-security-gate"]}
            },
            schema_path=SCHEMA_PATH,
        )
        self.assertEqual(sim_blocked["counts"]["aligned"], 0)
        self.assertEqual(sim_blocked["counts"]["eligible_for_batch"], 0)
        self.assertEqual(sim_blocked["counts"]["manual_external_blocker"], 1)
        self.assertEqual(
            sim_blocked["manual_external_blockers"][0]["blocker_kind"],
            "admin_write_permission_required",
        )

        # If observed state ALREADY enforces the extra required check, it remains aligned.
        obs_already_has_extra = {
            **obs_aligned,
            "required_status_checks": [*obs_aligned["required_status_checks"], "custom-security-gate"],
        }
        sim_still_aligned = f02.simulate_ruleset_changes(
            {"repositories": [entry]},
            self.profiles,
            {"edithatogo/aligned-upgrade": obs_already_has_extra},
            as_of=AS_OF,
            proposed_changes_by_repo={
                "edithatogo/aligned-upgrade": {"extra_required_checks": ["custom-security-gate"]}
            },
            schema_path=SCHEMA_PATH,
        )
        self.assertEqual(sim_still_aligned["counts"]["aligned"], 1)
        self.assertEqual(sim_still_aligned["counts"]["eligible_for_batch"], 0)

    def test_empty_scenario_overrides_are_rejected_fail_closed(self) -> None:
        entry = repo_entry(repository="edithatogo/empty-scen", profile="python", supply_chain_profile="baseline")
        absent_obs = {
            "archived": False,
            "disabled": False,
            "rulesets_readable": True,
            "branch_protection_readable": True,
            "admin_write_permitted": True,
            "http_status": 404,
            "active": False,
        }
        for bad_override in (
            {"edithatogo/empty-scen": []},
            {"edithatogo/empty-scen": None},
            {"edithatogo/empty-scen": "not-a-list"},
        ):
            with self.subTest(override=bad_override):
                with self.assertRaises(f02.EnforcementPolicyError):
                    f02.simulate_ruleset_changes(
                        {"repositories": [entry]},
                        self.profiles,
                        {"edithatogo/empty-scen": absent_obs},
                        as_of=AS_OF,
                        scenarios_by_repo=bad_override,
                        schema_path=SCHEMA_PATH,
                    )

if __name__ == "__main__":
    unittest.main()
