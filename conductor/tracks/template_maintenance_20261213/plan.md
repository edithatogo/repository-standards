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

## Status note (26 December 2026)

- Re-ran isolated `npm ci`, `npm audit --audit-level=low --json`, and
  `npm run verify` (`markdownlint-cli2 "**/*.md"`) on a temp copy of
  `templates/docs/`; full command outputs are recorded in
  [KaTeX-chain live audit record (26 December 2026)](audit-20261226.md).
- Observed Node `v22.23.5` / npm `12.2.2` (below `engines.node >=26`, emitting
  `npm warn EBADENGINE`), `0` vulnerabilities across all severities
  (`info`/`low`/`moderate`/`high`/`critical` all `0` across 88 dependencies / 89
  audited packages), and `0` markdownlint issues across 7 files.
- Registry inspection showed `katex@0.19.2` is `latest` (vs. locked `0.19.1`
  override), while `markdownlint-cli2@0.25.0` is `latest` (vs. locked `0.24.2`).
  Because `npm audit` reported `0` vulnerabilities, `templates/docs/package.json`
  and `package-lock.json` were left unchanged.
- Item 5 remains open (`[ ]`) because upstream `micromark-extension-math@3.1.0`
  (`latest`) still declares `"katex": "^0.16.0"` (requiring the scoped override
  pending native upstream support), and hosted `template-catalog.yml` CI remains
  required to verify on Node `26.15.0` / npm `12.2.3`.
