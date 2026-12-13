# Source-only merge-conflict observer adoption

## Scope and source

This finite addition applies to `edithatogo/arxiv-latex-template` on `main`, based on
`3a88059982f082bfbc46b24e67292ccde984d557` (tree `ba0ff44c61f8b19a6075914530eb1b17a4ef4a23`). It belongs to
the retained repositories-with-other-open-PRs cohort; that classification is not
a fresh assertion that all current PRs are conflict-free.

This addition leaves the scholarly manuscript, deterministic packaging, citation/privacy checks, TeX invocation, strict score threshold and publication gates unchanged. It neither enables LaTeX shell escape nor uploads a manuscript or releases an artifact.

The caller and `standards_revision` both pin
`edithatogo/repository-standards@815472862ddc38564816363f1d7d98a9a83306dd`.
The selected reusable workflow has Git blob
`8f05c4e0f48445c1c45da0027a9f3541a2dd49f2` and SHA-256
`6d88a693cd681cbe03b426679deb68c1b780948c87e8467931eca636a46c90a4`.
It grants only `contents: read` and `pull-requests: read`, inherits no secrets,
and executes no caller checkout or local steps. Its fixed central source checkout
disables persisted credentials. The shared job may acquire bounded public Git
objects and construct at most two isolated proposals; it has a 12-minute timeout.
It has no source/PR writer, merge, model execution or automatic acceptance authority.

PR events, default-branch pushes, eligible workflow wake-ups, daily checks and
manual invocation request reconciliation. The self-loop guard excludes the three
central reconciliation workflow names. Serial concurrency can coalesce pending
events and does not promise an independent run for every event.

## Ownership and qualification

Complete current PR file lists were inspected: #10 (`ecb2f50e1fb0`), #9 (`58fb52da272b`), #7 (`48b6e4220330`).
Neither additive path overlaps them. Existing source, shared governance, settings,
workflows and required gates retain their current owners and contents.

The proposed caller passed actionlint 1.7.12, Zizmor 1.31.1
(`--offline --persona pedantic`) and exact canonical caller/shared-source checks.
The common preparation's 16 negative controls reject altered source identities,
write/secrets/caller-execution authority and weakened event, timeout or checkout
boundaries. Whitespace and the exact additive diff are checked before handoff.

The required make required-gate was executed on the clean baseline with Python 3.15.2 and Tectonic 0.17.0. It stopped at the PDF step because the TeX bundle index request returned HTTP 403. The source-supported local latexmk fallback was also attempted, without changing source or gate flags; that host lacks pdflatex.fmt and latex.ltx. These are retained local toolchain/transport failures, not passing full-gate evidence. The three existing citation, source-package/privacy and upload-manifest tests pass before and after the proposed source addition. The complete hosted Required Gate and applicable manuscript/preflight/privacy checks must pass at the published revision, and their actual run evidence must be attached before integration. The required PDF and strict-review steps have not been bypassed.

## Finite integration plan

- [x] Reconcile source identities, applicable context, reuse and active PR path ownership.
- [x] Prepare this immutable caller and source validation evidence.
- [ ] Recheck the current base and applicable checks at the actual published PR head.
- [ ] Integrate through the normal repository process after required gates pass.
- [ ] Observe a receiving-default-branch run and record its exact source identity.

The work package remains a candidate until those final checks and receiving
evidence exist. It does not close a parent track or production release. Rollback
removes only the new caller. No installation on a user computer, upstream fork,
or external application is implied.

## Applicable source context

[AGENTS.md](https://github.com/edithatogo/arxiv-latex-template/blob/3a88059982f082bfbc46b24e67292ccde984d557/AGENTS.md)

[CONTRIBUTING.md](https://github.com/edithatogo/arxiv-latex-template/blob/3a88059982f082bfbc46b24e67292ccde984d557/CONTRIBUTING.md)

[README.md](https://github.com/edithatogo/arxiv-latex-template/blob/3a88059982f082bfbc46b24e67292ccde984d557/README.md)

[Makefile](https://github.com/edithatogo/arxiv-latex-template/blob/3a88059982f082bfbc46b24e67292ccde984d557/Makefile)

[.github/workflows/required-gate.yml](https://github.com/edithatogo/arxiv-latex-template/blob/3a88059982f082bfbc46b24e67292ccde984d557/.github/workflows/required-gate.yml)
