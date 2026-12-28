# Deterministic GitHub maintenance gap remediation

- [Scope and acceptance](spec.md)
- [Plan](plan.md)
- [Readiness](metadata.json)
- [Gap analysis baseline (28 December 2026)](gap-analysis-20261228.md)
- [F02 enforcement](../frontier_02_enforcement_20261113/index.md)
- [F05 release supply chain](../frontier_05_release_supplychain_20261113/index.md)
- [Community bootstrap](../community_bootstrap_20261115/index.md)
- [Consolidated starter maintenance](../template_maintenance_20261213/index.md)
- [Skill dependency updates](../skill_dependency_updates_20261216/index.md)
- [Offline AI security](../offline_ai_security_rollout_20261111/index.md)

Tracks deterministic, rule-based, AST/LST-based, CLI-based, and policy-as-code
GitHub maintenance improvements identified in the 28 December 2026 read-only
audit of `edithatogo/repository-standards` at `28404ad`. Zero LLM, AI-agentic,
cloud-API, or paid/trial-only tooling dependencies are introduced. All CI
additions run on standard `ubuntu-latest`/`ubuntu-24.04` runners or local CLI.
