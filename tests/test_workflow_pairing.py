"""Enforcement tests for bidirectional deterministic <-> agentic workflow pairing."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

import yaml

REPO = Path(__file__).resolve().parents[1]
WF_DIR = REPO / ".github" / "workflows"
REGISTRY_PATH = REPO / "config" / "workflow-pairing-registry.json"
ROUTER_NAME = "deterministic-agent-escalation.yml"


class WorkflowPairingTests(unittest.TestCase):
    def test_bidirectional_registry_covers_every_workflow(self) -> None:
        self.assertTrue(REGISTRY_PATH.is_file(), "Missing config/workflow-pairing-registry.json")
        reg = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        d2a = reg["deterministic_to_agent"]
        a2d = reg["agent_to_deterministic"]

        all_wfs = {p.name for p in WF_DIR.glob("*.yml")}
        det_wfs = {w for w in all_wfs if not w.startswith("agent-") and w != ROUTER_NAME}
        agent_wfs = {w for w in all_wfs if w.startswith("agent-")}

        self.assertEqual(set(d2a.keys()), det_wfs, "deterministic_to_agent must cover every deterministic workflow with no stale keys")
        self.assertEqual(set(a2d.keys()), agent_wfs, "agent_to_deterministic must cover every agent-*.yml workflow with no stale keys")

        for det, ag in d2a.items():
            self.assertIn(ag, agent_wfs, f"{det} -> {ag} does not exist")
        for ag, det in a2d.items():
            self.assertIn(det, det_wfs, f"{ag} -> {det} does not exist")

    def test_every_agent_workflow_has_deterministic_pre_gate(self) -> None:
        for wf_path in sorted(WF_DIR.glob("agent-*.yml")):
            doc = yaml.safe_load(wf_path.read_text(encoding="utf-8")) or {}
            job = next(iter((doc.get("jobs") or {}).values()))
            steps = {s.get("name"): s for s in (job.get("steps") or []) if isinstance(s, dict)}
            for step_name in ("Start local llama-server (MTP)", "Run bounded mini-swe-agent loop", "Publish deterministic outputs"):
                self.assertIn(step_name, steps, f"{wf_path.name} missing {step_name}")
                self.assertIn(
                    "steps.prepare.outputs.needs_agent != 'false'",
                    str(steps[step_name].get("if", "")),
                    f"{wf_path.name} step {step_name!r} missing needs_agent pre-gate",
                )

    def test_escalation_router_hygiene(self) -> None:
        router_path = WF_DIR / ROUTER_NAME
        self.assertTrue(router_path.is_file(), f"Missing {ROUTER_NAME}")
        raw = router_path.read_text(encoding="utf-8")
        doc = yaml.safe_load(raw) or {}
        self.assertEqual(doc.get("permissions"), {})
        self.assertIn("concurrency", doc)
        on_block = doc.get("on") if "on" in doc else doc.get(True, {})
        watched = on_block["workflow_run"]["workflows"]
        self.assertGreater(len(watched), 0)
        self.assertLessEqual(len(watched), 50)
        self.assertEqual(on_block["workflow_run"].get("branches"), ["main"])
        real_det_names = {
            str((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("name", ""))
            for p in WF_DIR.glob("*.yml")
            if not p.name.startswith("agent-") and p.name != ROUTER_NAME
        }
        for name in watched:
            self.assertFalse(str(name).startswith("Agent:"), f"Router must not watch agent workflow {name!r}")
            self.assertIn(name, real_det_names, f"Router watches unknown deterministic workflow {name!r}")
        for required_name in (
            "Policy gate",
            "Source quality",
            "Offline Python security",
            "CodeQL",
            "Privacy and secrets",
            "Pinact SHA-Pin Verification",
            "OpenTofu Validate",
            "GitHub Actions security lint",
            "Deterministic Health Suite",
            "Changelog Preview (git-cliff)",
        ):
            self.assertIn(required_name, watched, f"High-priority workflow {required_name!r} missing from router")
        for legacy in ("Local agent maintenance", "Merge conflict reconciliation"):
            self.assertNotIn(legacy, watched, f"Legacy workflow {legacy!r} should not occupy router slot")
        self.assertIn("actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1", raw)
        job = doc["jobs"]["route"]
        for step in job["steps"]:
            run_script = str(step.get("run", ""))
            self.assertNotIn("${{ github.event.", run_script)
            self.assertNotIn("${{ inputs.", run_script)



    def test_tier1_tier2_deterministic_workflows_and_codeowners(self) -> None:
        self.assertTrue((REPO / ".github" / "CODEOWNERS").is_file(), "Missing .github/CODEOWNERS")
        for name in (
            "deterministic-health-suite.yml",
            "opentofu-validate.yml",
            "changelog-preview.yml",
        ):
            raw = (WF_DIR / name).read_text(encoding="utf-8")
            doc = yaml.safe_load(raw) or {}
            self.assertEqual(doc.get("permissions"), {}, name)
            self.assertIn("concurrency", doc, name)
            for job in (doc.get("jobs") or {}).values():
                for step in (job.get("steps") or []):
                    uses = str(step.get("uses", ""))
                    if uses and not uses.startswith("./"):
                        self.assertRegex(uses, r"@[0-9a-f]{40}$", f"{name}: {uses}")


if __name__ == "__main__":
    unittest.main()
