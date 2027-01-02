# SSI Online Sustainability Evaluation — Evidence Mapping (`edithatogo/repository-standards`)

- **Framework:** [Institute for Research Software (formerly SSI) Online Sustainability Evaluation](https://www.software.ac.uk/resources/online-sustainability-evaluation)
- **Status:** `manual_portal_submission_pending` (web-only 15-minute questionnaire; no CLI, API, or GitHub Action exists)
- **Last Reviewed:** 2027-01-02

| Evaluation Area | Repository Evidence | Gap / Action |
| --- | --- | --- |
| Licensing & Open Source | `LICENSE` (Apache-2.0), `SECURITY.md`, `CODE_OF_CONDUCT.md` | Complete |
| Documentation & Onboarding | `README.md`, `docs/`, `docs/agent-workflows-standard.md` | Keep setup validation concise |
| Testing & CI Automation | `tests/`, `.github/workflows/`, `.github/workflows/repo-standards-harness.yml` | Complete |
| Supply-Chain & Sustainability | OpenSSF Scorecard (`8.3/10`), SLSA-attested releases (`v2027.01.02`), `renovate.json` | Single-maintainer bus factor (solo org) |
| Citation & Archiving | Signed GitHub Releases with `SHA256SUMS` + `provenance.intoto.jsonl` | Add/verify `CITATION.cff` and Zenodo DOI if formal scholarly citation is desired |
| Governance & Community | `CONTRIBUTING.md`, `SECURITY.md`, `.github/CODEOWNERS` | External contributors/reviewers needed to move beyond solo-maintainer baseline |
