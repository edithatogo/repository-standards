# Direct Liquid hosted capability qualification — 6 December 2026

Refs #192, #331, #332 and #334; D04 of the [System One frontier extension](systemone-frontier-20261206.md).
Stack on #334, receive predecessors first. Current source baseline
f701c1a0b512480309a06b4409173966960b9468. The existing F03 #330/#333 ledger
and recovery owners are untouched, as are the #320 local-only PR review lane,
#260 hold and free-router contracts.

## Provider evidence boundary

Observed 6 December 2026:

- Liquid's official [model catalogue](https://www.liquid.ai/models) lists
  d1.3-ultra and d1.1/d1.2/d1.2-ultra. Its [d1.2 announcement](https://www.liquid.ai/blog/d1-2)
  documents the direct /decisions/v1/systemone endpoint and the d1.2-family
  input prices. These do not establish the direct d1.3-ultra account's price,
  model version, retention, entitlement, response envelope or billing limit.
- The [Vercel model listing](https://vercel.com/ai-gateway/models/liquid/d1.3-ultra)
  confirms a gateway candidate but is not direct Liquid contract evidence.
- The direct [console reference](https://console.liquid.ai/docs) could not be
  retrieved in this environment. Do not substitute gateway terms, price,
  identity or API semantics or infer hosted availability from the public name.

Prefer direct d1.3-ultra. Historical d1.1 and d1.2 comparisons remain explicit,
not fallback routes. Current credential access, direct version/price/rights,
data retention, hard cost controls and authenticated evidence remain unknown.
No live call or approved paid spend is asserted.

## Implemented offline candidate

`scripts/systemone_hosted_probe.py` builds one fixed invented maintenance
request for an explicit direct model, with three common typed questions.
No external input, free-form prompt, images, arbitrary URL or transport.
Local Ollama and gateway identities are rejected rather than rewritten.
Exact request digest, candidate direct endpoint, one-call planning ceiling,
zero default spend, and refusal of missing, malformed, stale or mismatched
metadata. Nine independently sourced evidence categories must be supplied
for later verification: contract, identity, price, retention, rights,
entitlement, provider cap, egress and spend. Caller-supplied hashes, version,
clock and budget are untrusted assertions, not an authenticated grant.
A consistent plan still records all authority flags false; it does not
reserve a durable slot or initiate a request.

Cost calculations use integer microdollars per million tokens and round
upward. The token ceiling is a required externally supported billable-token
bound, not a claim that the local parser enforces a provider-side limit.
The test rate and token ceiling are synthetic, not observed direct pricing.
Reported usage, estimated cost and actual billed cost stay separate; unknown
billing stays null. Exact request/response binding, returned model claim,
complete common-primitive response validation and positive integral input/
zero output token check reuse D01. Refusal, unavailable, invalid and missing
stay separate. Over-cap reported usage is held. A correct fixture answer
is not admission or performance qualification. No raw response, error body,
credential or answer text is returned in the observation summary.

## Acceptance and next steps

Local RED: missing module; GREEN: nine focused methods, all 30 staged
System One methods and compilation passed on Python 3.13.5. Existing D01,
D02, D03 and paired evaluator blobs checked against their remote identities.
New source and test blobs: 059effe44abf54e6446742ccc0605f5e8c41d927 and
c88719cbc3ef667a66846f2bc0fe634717df2ef9. These are fixture tests, not actual
API execution. Full repository Python 3.15.2 policy checks, independent
review and receiving-main reconciliation remain mandatory.

Next: obtain provider/console evidence and restricted credential through
the owner-approved channel (never a committed or printed key). Verify actual
current request/response/usage and provider-side spend cap, permit only fixed
public synthetic request bytes in a separately approved single-call trial.
Reuse existing F07 attested evidence and F03 reservation; no parallel ledger.
Require bounded deadline, no redirects, no automatic retries, no alternate
provider or arbitrary endpoints; if any gate is missing, hold. The present
source does not implement the live HTTP collector. Actual hosted candidate
version may be unavailable; record rather than invent it. Authentication,
billing reconciliation, independent holdout, operational admission and all
writes remain separate. No new workflow, dependencies, live input,
production deployment, network request or paid expenditure.
