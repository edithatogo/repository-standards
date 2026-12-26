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

## Repeat the bounded replay

Use the [isolated scanner environment](../docs/privacy-secrets-standard.md).
Supply a local directory containing a complete Git repository under each name
above. The [test](../tests/test_privacy_public_reviews.py) lists seven snapshot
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
on these seven inputs. This test checks the pinned histories and seven tracked
snapshots. A receiving workflow must separately check the current
branch and all fetched refs. A new match remains a finding. Revert the exact
review package and consumer pin together if a disposition needs correction.
