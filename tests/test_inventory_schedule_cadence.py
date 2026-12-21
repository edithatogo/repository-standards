"""Schedule metadata is advisory: created runs cannot certify nominal cron slots."""

import unittest

import inventory_schedule_cadence as cadence

REPOSITORY = "example/project"
REPO_ID = 42
WORKFLOW_ID = 87
START = "2026-12-14T00:00:00Z"
END = "2026-12-14T23:59:59Z"


def event(run_id, created_at, *, attempt=1, conclusion="success", status="completed"):
    return {"id": run_id, "run_attempt": attempt, "workflow_id": WORKFLOW_ID,
            "path": ".github/workflows/inventory-telemetry-coverage.yml",
            "repository": {"id": REPO_ID, "full_name": REPOSITORY},
            "head_repository": {"id": REPO_ID}, "head_branch": "main",
            "head_sha": "a" * 40, "event": "schedule",
            "created_at": created_at, "status": status, "conclusion": conclusion}


def assess(rows, **kw):
    start = kw.pop("start", START)
    end = kw.pop("end", END)
    return cadence.assess_schedule_cadence(rows, start=start, end=end,
            repository=REPOSITORY, repository_id=REPO_ID, workflow_id=WORKFLOW_ID,
            **kw)


class ScheduleCadenceTests(unittest.TestCase):
    def test_created_executions_do_not_prove_intended_cron_delivery(self):
        out = assess([event(1,"2026-12-14T00:45:00Z"),
                      event(2,"2026-12-14T13:50:00Z")])
        self.assertEqual([r["status"] for r in out["windows"]],
                         ["observed_success", "no_observed_creation",
                          "observed_success", "no_observed_creation"])
        self.assertEqual(out["created_runs"], 2)
        self.assertEqual(len(out["review_windows"]), 2)
        self.assertEqual(out["max_observed_creation_gap_seconds"], 47100)
        self.assertEqual(out["observed_creation_gaps_over_nominal"], 1)
        self.assertIsNone(out["missed_schedule_count"])
        self.assertFalse(out["intended_delivery_verified"])
        self.assertFalse(out["historical_attempts_complete"])
        self.assertFalse(out["provenance_authenticated"])
        self.assertFalse(out["backfill_dispatch_authorized"])
        self.assertFalse(out["write_authorized"])

    def test_failing_and_nonfinal_runs_remain_distinct(self):
        out=assess([event(1,"2026-12-14T01:00:00Z",conclusion="failure"),
                    event(2,"2026-12-14T01:30:00Z"),
                    event(3,"2026-12-14T07:00:00Z",status="in_progress",conclusion=None)])
        self.assertEqual([r["status"] for r in out["windows"]],
                         ["observed_mixed", "observed_nonfinal",
                          "no_observed_creation", "no_observed_creation"])
        self.assertEqual(out["windows"][0]["latest_failures"], 1)
        self.assertEqual(out["windows"][0]["latest_successes"], 1)
        self.assertEqual(out["windows"][1]["latest_nonfinal"], 1)
        self.assertEqual(len(out["review_windows"]), 4)

    def test_reruns_count_once_without_claiming_attempt_history(self):
        first=event(1,"2026-12-14T01:00:00Z",conclusion="failure")
        second=event(1,"2026-12-14T01:00:00Z",attempt=2)
        out=assess([second,first])
        self.assertEqual(out["created_runs"],1)
        self.assertEqual(out["attempts_observed"],2)
        self.assertEqual(out["windows"][0]["status"],"observed_success")
        self.assertEqual(out,assess([first,second]))
        self.assertFalse(out["historical_attempts_complete"])

    def test_legitimate_non_success_run_conclusions_remain_reviewable(self):
        for conclusion in ("neutral", "stale", "startup_failure"):
            with self.subTest(conclusion=conclusion):
                report = assess([event(4, "2026-12-14T01:00:00Z",
                                       conclusion=conclusion)])
                self.assertEqual(report["windows"][0]["status"], "observed_failure")
                self.assertEqual(report["windows"][0]["latest_failures"], 1)
                self.assertEqual(report["review_windows"][0]["reason"], "observed_failure")
                self.assertFalse(report["intended_delivery_verified"])

    def test_duplicate_or_conflicting_attempt_is_rejected(self):
        a=event(1,"2026-12-14T01:00:00Z")
        for rows in ([a,a],[a,dict(a,run_attempt=2,created_at="2026-12-14T07:00:00Z")],
                     [a,dict(a,run_attempt=2,head_sha="b"*40)]):
            with self.subTest(rows=rows), self.assertRaises(cadence.CadenceError):
                assess(rows)

    def test_invalid_provider_identity_and_state_fail_closed(self):
        valid=event(1,"2026-12-14T01:00:00Z")
        variants=[{"id":True},{"run_attempt":False},{"workflow_id":88},
                  {"path":".github/workflows/other.yml"},
                  {"repository":{"id":REPO_ID,"full_name":"other/repo"}},
                  {"head_repository":{"id":77}},{"event":"push"},
                  {"head_branch":"feature"},{"head_sha":"bad"},
                  {"status":"queued","conclusion":"success"},
                  {"status":"completed","conclusion":None},
                  {"status":[]}, {"conclusion":[]},
                  {"created_at":"2026-12-15T00:00:00Z"}]
        for mutation in variants:
            with self.subTest(mutation=mutation), self.assertRaises(cadence.CadenceError):
                assess([dict(valid,**mutation)])

    def test_bounds_and_budget_enforced_without_truncation(self):
        with self.assertRaises(cadence.CadenceError):
            assess([event(i+1,"2026-12-14T00:01:00Z") for i in range(cadence.MAX_ATTEMPTS+1)])
        for invalid in [{}, None, "raw"]:
            with self.subTest(invalid=invalid), self.assertRaises(cadence.CadenceError):
                assess(invalid)
        with self.assertRaises(cadence.CadenceError):
            assess([],start="bogus")

    def test_no_run_ids_or_untrusted_fields_in_output(self):
        e=event(975139,"2026-12-14T00:01:00Z")
        e["private_note"]="SHOULD_NOT_LEAK"
        out=assess([e])
        self.assertNotIn("975139",repr(out))
        self.assertNotIn("SHOULD_NOT_LEAK",repr(out))
        self.assertFalse(out["catalogue_verification_authorized"])
