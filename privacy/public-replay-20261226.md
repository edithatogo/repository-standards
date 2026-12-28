# Public fixture replay, 26 December 2026

A push can pass while the same revision fails a scheduled scan. The push
checks introduced commits and changed files. A complete checkout also contains
older examples and unchanged data. This review compares the same public Git
objects before and after the exact registry additions.

| Public source | Historical matches reviewed | Tracked spans reviewed | Files outside text coverage |
| --- | ---: | ---: | ---: |
| glkvm-8021x | 1 | 0 | 1 |
| populate | 4 | 0 | 0 |
| substack-cli-ts | 2 | 0 | 4 |
| fyi-cli | 3 | 1 | 57 |
| nlp-policy-nz | 7 | 4 | 11 |
| foi-process | 0 | 1 | 1 |
| mars | 0 | 3 | 4 |
| atlas-health-policy-anz | 3 | 1 | 25 |
| dapane | 35 | 0 | 10 |

## Source checks

- The GLKVM smoke test sends a synthetic value to setup in a disposable
  directory and checks it was absent from logs. The populate unit test passes
  a configuration precedence marker and compares it in memory. Both historical
  copies of each relevant populate line were checked.
- Two Substack token list tests inject fake HTTP responses. FYI examples cover
  a local harness rejecting echoed headers, an explicit replacement placeholder
  in a loopback command, and ordinary prose about encrypted configuration.
- The seven policy project records are digest fields in a detect-secrets 1.5.0
  baseline. The review covers those fingerprint strings alone. It says nothing
  about material referenced by that baseline.
- The FYI expiry is an integer epoch. The FOI event reference is one of
  425 distinct numeric provenance references. Three copies of one MARS fixture
  contain a generalised cross-validation score. Four graph and agreement
  metrics correspond to rounded outputs in their producer code.

The [historical registry](reviewed-findings.json) and
[tracked-text registry](reviewed-privacy-findings.json) link the immutable
sources. Their respective tests verify the canonical prefixes and exact
additions. The fixture reviews do not establish privacy clearance of a dataset,
scientific acceptance, or authorisation to publish data.

## Additional scheduled failures

The [Atlas schedule](https://github.com/edithatogo/atlas-health-policy-anz/actions/runs/51935921256)
reported the same Authentext commit in three historical records. The
[upstream commit](https://github.com/edithatogo/authentext/commit/ca39b86eb604a6fe4cfa9a0918638195af82c1af)
matches both dependency manifests. The remaining span is the complete
integer in the third CSV column, labelled `bytes`, between the filename and
page count. The review requires the original blob and those six characters
at the specified offsets. No filename or field class is exempt.

The [Dapane schedule](https://github.com/edithatogo/dapane/actions/runs/51924045343)
reported 35 outstanding historical matches. For 34, the replay recomputes
the SHA-256 of the source bytes from 15 immutable revisions. Thirty refer to
the pinned workflow and four to a duplicate-key fixture. The final match
is the phrase “effective/knowledge” describing two date fields in a
specification. One prior history review and 54 prior tracked-text reviews
remain in effect. No new Dapane text exception is needed.

The replay retains the 26 Atlas and 2,137 Dapane advisories. All 35 files
outside text coverage on those revisions are binary. Their contents remain
outside this assessment. Neither receiving pin has been advanced by this
producer change.

## Repeat the bounded replay

Use the [isolated scanner environment](../docs/privacy-secrets-standard.md).
Supply a local directory containing a complete Git repository under each name
above. The [test](../tests/test_privacy_public_reviews.py) lists nine snapshot
commits and one additional FYI harness commit outside the default branch.
It imports only their ancestry with the local file protocol.
It neither checks out application code nor contacts a service.

```sh
export PUBLIC_PRIVACY_CANARY_ROOT=/path/to/local-mirrors
export GITLEAKS_BINARY=/path/to/guard/bin/gitleaks
PYTHONPATH=scripts:tests /path/to/guard/venv/bin/python -m unittest test_privacy_public_reviews -v
```

The local full-reference comparison retained the same detection and advisory
counts, selected files and coverage gaps, with zero remaining blocking matches
on the first seven inputs. This test checks the pinned histories and nine tracked
snapshots. A receiving workflow must separately check the current
branch and all fetched refs. A new match remains a finding. Revert the exact
review package and consumer pin together if a disposition needs correction.
