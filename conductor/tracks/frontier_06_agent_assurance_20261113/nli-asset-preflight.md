# NLI exact-revision asset metadata and licence preflight

The metadata-only observations below remain historical evidence. The
[2 December asset acquisition increment](nli-asset-snapshot-20261202.md)
extends this existing workflow with separate MiniLM byte acquisition and
signed-receipt verification; it preserves this helper's metadata-only contract.

Refs #192, #196, #202, #215, #217 and #218. This is public metadata and
small-file evidence only. It neither downloads model weights/tokenizers nor
runs, admits, promotes or replaces models. Preserve the distinct review
holds, dependency and production-runtime qualification, independent benchmark
acceptance and operator gates.

## Candidate observations

Public exact-revision Hub metadata, recursive file trees, model cards and
configurations were independently retrieved on 29 November 2026.

- [Historical MiniLM pin](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768/tree/c847a3c0e1cad93a5343183ef183f3044e3fc7c2):
  the AVX2 ONNX file is 82,823,063 bytes; its reported LFS SHA-256 agrees
  with the prior #196 manifest. Keep the historical pin, not the newer head.
- [DeBERTa-v3-xsmall challenger](https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall/tree/a150876415327c80daeff35ca6f68f5ed8cf5c24):
  the AVX2 ONNX file is 87,377,068 bytes; tokenizer metadata 8,656,624
  bytes. Both ONNX candidates fit the existing 100,000,000-byte per-file
  historical envelope, not yet verified total memory or runtime fit.
- Both revision metadata and cards declare Apache-2.0; both configs
  specify contradiction=0, entailment=1, neutral=2. This is source
  declaration evidence, not legal clearance, full base-model/training-data
  rights, security acceptance, runtime compatibility or model fitness.

The canary uses eight fixed anonymous HTTPS requests (four per candidate)
and the existing bounded process transport. Check exact identity, access,
Git tree identities, LFS digest and file size metadata, the actual small
README/config bytes against their pinned Git blob identities, licence
front matter and explicit label mapping. Retain only public aggregate
metadata and small-file hashes, not raw files. No arbitrary source URL,
remote code, credentials or weights. A failed or substituted observation
fails the workflow. The two reported LFS SHA-256 identifiers are recorded
in the conventional digest-first pointer manifest; they are metadata,
not independently downloaded model bytes.

## Qualification

Local Python 3.13.5: initial missing-module RED followed by eight
focused synthetic methods passed; compileall passed. Exact tested blobs:

- source: df416acb4b68b54883ed3efe2b6e3b853bb7d8fd
- tests: ad3e7f5d6f89060eef3c4e4ef5961afbc3b62209
- pointer manifest: 1226d7632844736cbfd9e6d5f242c0fb85ac085a

Tests cover substituted revision/identity, inaccessible models, missing
and duplicate paths, non-file entries, changed LFS digest/size, changed
small-file bytes, contradictory declared licences and NLI label mapping,
fixed bounded endpoint inventory, and absence of execution/admission
authority. Actual Hub transport and raw byte identity require the native
receiving-main canary; local fixtures do not establish these.

## Raw-byte verification and CRLF correction — 29 November 2026

The four exact-revision README/config files were independently read through
the Hub connector, without truncation, and their original UTF-8 bytes matched
the pinned Git blob identities and sizes. MiniLM's 993-byte config SHA-256
also matches the historical #196 manifest, resolving that comparison.

The real MiniLM README uses CRLF line endings. The original parser rejected
its valid licence front matter even after its byte identity passed. A new
synthetic CRLF regression first reproduced `card_licence_mismatch`; the parser
now interprets CRLF only after verifying the original bytes. It still rejects
line-ending changes against an unchanged pin and reports hashes of the
original bytes. Both actual cards/configs passed the corrected semantic check;
tree and access inputs for this local check were synthetic pinned values,
so it does not replace native provider transport acceptance.

On the hash-verified Python 3.15.2 policy environment, nine focused tests,
compileall and the full suite passed (600 discovered, 38 explicit optional
scanner capability skips). Corrected source/test blobs are respectively
`3e164c3a4d6d1b33f7945fcd696c91ebe0bdc748` and
`f1ea9bb2d8653bd073814013ab92ef7bcc70ad10`.
An earlier full-suite attempt exposed an unrelated unclosed SQLite fixture
connection whose delayed ResourceWarning contaminated a privacy assertion.
That failure is retained. The fixture correction merged separately in #221
at `68ed76c24364c495bc3f3708935b6586fbbc0d50`; the combined source passed
608 tests with 38 explicit capability skips and no resource warnings on
Python 3.15.2. Current-head hosted checks and independent review remain
required. Direct local bounded Hub transport returned
`provider_unavailable` for both candidates with all authority flags false;
the receiving-main native canary remains the transport gate.

## Next gates

Fresh exact-head independent review, hosted policy and receiving-main canary
first. Review actual licence terms and base-model provenance and determine
applicability. Independently
qualify model and tokenizer byte acquisition, exact digests, architecture
and runtime/resource behavior only after the existing security gate permits.
No inference before #196 clearance; no self-approval of #202, no privileged
writer, no operational promotion or rollout.
