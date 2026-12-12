# Unfinished offline-security requirements

The owner authorized this handoff on 13 December 2026 so that repositories
being retired do not need a new, unqualified security deployment of their own.
The following donor PRs may close as **superseded by consolidation** after this
record is published. Their existing baseline CI and privacy checks remain.

| Donor | Superseded draft |
| --- | --- |
| template-solo-python | [#7](https://github.com/edithatogo/template-solo-python/pull/7) |
| template-solo-rust | [#4](https://github.com/edithatogo/template-solo-rust/pull/4) |
| template-solo-node | [#7](https://github.com/edithatogo/template-solo-node/pull/7) |
| template-solo-data | [#7](https://github.com/edithatogo/template-solo-data/pull/7) |
| template-solo-docs | [#4](https://github.com/edithatogo/template-solo-docs/pull/4) |
| template-solo-latex | [#5](https://github.com/edithatogo/template-solo-latex/pull/5) |
| template-solo-typst | [#6](https://github.com/edithatogo/template-solo-typst/pull/6) |
| arxiv-latex-template | [#7](https://github.com/edithatogo/arxiv-latex-template/pull/7) |
| arxiv-paper-template | [#19](https://github.com/edithatogo/arxiv-paper-template/pull/19) |

Thesis donor dispositions belong in their receiving thesis track. Private donor
details are retained in private evidence, not added to this public table.

## Receiving owner and open acceptance

The existing [offline-security rollout track](../offline_ai_security_rollout_20261111/index.md)
continues to own implementation and qualification. This track records which
retired consumers no longer require individual deployments. It does not mark
the security capability accepted, alter enforcement or change runner scope.

- [ ] Qualify the immutable scanner image and disposition its remaining findings.
- [ ] Provision and qualify a genuinely isolated runner with the required labels.
- [ ] Verify local model assets, licences, provenance and integration behavior.
- [ ] Exercise no-network, non-root, read-only and resource isolation controls.
- [ ] Demonstrate actual receiving-repository scans and reviewed findings.
- [ ] Activate enforcement only after the existing acceptance requirements pass.

Cancelled, queued or skipped donor jobs provide no execution evidence. The
bounded hosted path that is restricted to a named consumer is not widened by
this handoff. The receiver's own outstanding rollout remains open. Existing
F01/F03 credential, writer, lifecycle and privacy gates retain their scope.
