# Mini-SWE-Agent Workflows & Custom-Code Consolidation

- [Scope, hook cherry-picks, and upstream-OSS replacements](spec.md)
- [Sequenced delivery plan (Phases 0–7 and autonomous-maintenance qualification)](plan.md)
- [1 January audit, four delivery packages and acceptance contracts](autonomous-maintenance-qualification-20270101.md)
- [Ponytail library-replacement decisions and qualification boundaries](library-replacement-assessment-20270101.md)
- [LIB03 static workflow runtime and generation parity](static-workflow-runtime-20270102.md)
- [LIB04/LIB05 selective Octokit and shared schema compilation](api-schema-standardization-20270102.md)
- [LIB06/LIB07 rollout observations, consumer assets and settings import](rollout-settings-integration-20270102.md)
- [Track metadata](metadata.json)
- [Agent Workflows Standard (Layer A YOLO Fleet)](../../../docs/agent-workflows-standard.md)
- [Local Agentic Maintenance Standard (frozen F03)](../../../docs/local-agentic-maintenance-standard.md)
- [Agent workflow fleet](../../../docs/interface-reference.md#agent-workflow-fleet)

Tracks the owner-approved YOLO read-and-write `mini-swe-agent` workflow fleet
(39 active templates (38 upstream Tier 1+2 + ci-failure-fixer) compiled via `scripts/compile_aw.py`),
zero-dependency hook/middleware cherry-picks from Open SWE, Deep Agents, and
LangGraph, Layer B state-machine consolidation, and `ponytail` replacements of
bespoke maintenance scripts with maintained upstream OSS.

This track is explicitly distinct from:

- [`deterministic_maintenance_gap_remediation_20261228`](../deterministic_maintenance_gap_remediation_20261228/index.md),
  which remains strictly model-free.
- F03's scheduled preview cadence in
  [`local-semantic-maintenance-20261228.md`](../frontier_03_managed_remediation_20261113/local-semantic-maintenance-20261228.md),
  whose SHA-pinned files remain untouched.
