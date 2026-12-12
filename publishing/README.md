# Publication components

These components prepare local review artifacts. They do not choose authorship,
licences, arXiv categories or endorsement, and they do not submit or publish.

| Component | Purpose | Local validation |
| --- | --- | --- |
| [arxiv](arxiv/README.md) | Canonical semantic LaTeX, deterministic source packaging, PDF and HTML assurance, independent cleaner/collector variants and readability evidence | `cd publishing/arxiv && make setup && make setup-tools && make quality` |
| [arxiv-latex](arxiv-latex/README.md) | Distinct legacy article style, CSL citation checks, privacy audit, upload-package manifest and strict submission review | `cd publishing/arxiv-latex && make setup-tools && make required-gate PYTHON=.venv/bin/python` |
| [project-pages](project-pages/README.md) | Upstream website reference and the maintained configuration/entrypoint overlay | `cd publishing/project-pages/overlay && npm ci --ignore-scripts && npm run lint` |

Run commands from the stated directory. The publication CI workflow repeats the
native builds from these directories and retains both manuscript paths. It also
runs both tested TeX Live versions, semantic HTML, deterministic rebuild and
variant comparison. Existing repository-wide privacy and workflow-security gates
remain applicable. Attestation of the legacy checksums runs only after a main
branch push; PR jobs create review artifacts without publication authority.

## Source, rights and follow-up work

Each component has a source manifest recording the admitted source commit,
original Git blob hashes and licence scope. The receiving catalogue marks local
integration and hosted qualification separately. Original nested workflow and
updater files are retained as provenance; only root `.github/workflows/`
executes here and the receiver retains one active Renovate provider.

The two manuscript sources had no repository licence file at receipt. Their
material is retained under its existing rights; placing it in this repository
does not apply the root Apache licence to it. The website reference retains its
CC BY-SA attribution and bundled third-party rights. See each licence scope.

The canonical arXiv package is the default for new manuscript tooling. The
legacy variant remains distinct because its style, CSL references, submission
scoring and package layout differ. Share policy checks and CI setup where useful;
do not silently replace either canonical source or merge their incompatible
submission records. Future deduplication needs equivalence tests for citations,
privacy rejection, archive contents and human submission gates.

Unfinished source issues and offline-security obligations are recorded in the
consolidation track. Successful source import is not completion of those gates.
