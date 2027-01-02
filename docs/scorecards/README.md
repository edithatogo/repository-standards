# FAIR, Sustainability & Supply-Chain Scorecards

This repository runs automated, read-only assessments and tracks manual self-assessment records across all six requested frameworks:

| Framework | Mode | Status / Wiring |
| --- | --- | --- |
| [fair-software/howfairis](https://github.com/fair-software/howfairis/) | Automated CI (advisory) | `.github/workflows/fair-and-scorecard-assessments.yml` (`howfairis` job, hash-pinned `0.14.2`) |
| [EVERSE-ResearchSoftware/QualityPipelines](https://github.com/EVERSE-ResearchSoftware/QualityPipelines) | Automated CI (advisory) | `.github/workflows/fair-and-scorecard-assessments.yml` (`everse-resqui` job, SHA-pinned `resqui-github-action`) |
| [pangaea-data-publisher/fuji](https://github.com/pangaea-data-publisher/fuji) | Automated CI (advisory) | `.github/workflows/fair-and-scorecard-assessments.yml` (`fuji` job, digest-pinned `4.1.1`) |
| [ossf/scorecard-monitor](https://github.com/ossf/scorecard-monitor) | Automated CI (read-only) | `.github/workflows/fair-and-scorecard-assessments.yml` (`scorecard-monitor` job, SHA-pinned; complements `ossf/scorecard-action` in `.github/workflows/scorecard.yml`) |
| [SSI / Institute for Research Software Online Sustainability Evaluation](https://www.software.ac.uk/resources/online-sustainability-evaluation) | Manual web questionnaire (no CLI/API) | Evidence mapping in [ssi-online-sustainability-evaluation.md](ssi-online-sustainability-evaluation.md) |
| [FAIRsFAIR/fair-aware](https://github.com/FAIRsFAIR/fair-aware) | Manual educational self-assessment (no CLI/API) | Evidence mapping in [fair-aware-assessment.md](fair-aware-assessment.md) |

## Reusable Usage

Downstream repositories can invoke `.github/workflows/fair-and-scorecard-assessments.yml` via `workflow_call` with optional `fuji_object_identifier` and `scorecard_scope_file` inputs, or copy the self-contained workflow where repository contract checkers disallow cross-repo calls.
