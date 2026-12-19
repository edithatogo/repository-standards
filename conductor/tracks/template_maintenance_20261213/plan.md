# Plan

- [x] Measure baseline local and complete CI execution times and test counts for Python/data.
- [x] Propose useful testpaths, slow markers and opt-in local selection without reducing full CI.
- [x] Qualify sysmon/tool compatibility before any adoption; record rejected options too.
- [x] Run paired before/after evidence and independently review behavior preservation.
- [ ] Receive supported KaTeX-chain remediation and repeat the actual Markdown lint/audit.
- [x] Record new-path dependency-provider observations for the consolidated catalogue.

These are inherited follow-ups. They do not reopen the already received donor
source PRs or manufacture application coverage for starter skeletons.

## Status note (16 December 2026)

- Evidence for all completed items and current lockfile/provider status is
  recorded in [Benchmark, compatibility, and audit record](benchmark-and-audit-20261216.md)
  and regression-tested in `tests/test_template_maintenance.py`.
- Item 5 remains open because `micromark-extension-math@3.1.0` still declares
  `"katex": "^0.16.0"` (PR `#508` applied a scoped `katex@0.19.1` override
  pending native upstream support), and `node`/`npm` were unavailable in the
  local sandbox to re-run `npm ci`, `npm audit --audit-level=low`, and
  `markdownlint-cli2`.
- Generated component checks do not satisfy F04 live-consumer qualification.
