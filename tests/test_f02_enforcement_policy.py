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


if __name__ == "__main__":
    unittest.main()
