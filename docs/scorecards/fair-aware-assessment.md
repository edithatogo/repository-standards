# FAIR-Aware Self-Assessment Record (`edithatogo/repository-standards`)

- **Framework:** [FAIRsFAIR/fair-aware](https://github.com/FAIRsFAIR/fair-aware) (DOI: `10.5281/zenodo.5084664`)
- **Status:** `manual_self_assessment_record` (educational self-assessment tool; no CLI/CI evaluation engine)
- **Last Reviewed:** 2027-01-02

| FAIR Dimension | Question Focus | Evidence in Repository | Current Status |
| --- | --- | --- | --- |
| Findable (F1–F4) | Persistent identifiers, rich metadata, registry indexing | GitHub URL, signed release tags (`v2027.01.02`), `security-insights.yml`, `schemas/` | Partial — GitHub release URLs exist; Zenodo concept DOI not minted |
| Accessible (A1–A2) | Open protocol access & metadata persistence | Public HTTPS GitHub repo & release assets (`provenance.intoto.jsonl`, `SHA256SUMS`) | Complete for code; long-term archive DOI pending |
| Interoperable (I1–I3) | Standard vocabularies, schemas, open formats | JSON Schema, YAML, SPDX/CycloneDX SBOM, SLSA in-toto provenance | Complete |
| Reusable (R1–R1.3) | Clear licence, provenance, community standards | Apache-2.0 `LICENSE`, `renovate.json`, OpenSSF Scorecard, `.alint.yml`, `repohealth` | Complete |
