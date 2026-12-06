# Bounded native System One HTTP transport — 6 December 2026

Refs #192/#336/#337/#338/#339/#342/#345/#346. F06 D04/D05 implementation
increment independent of #346's anchor-publication paths. Receiving main
3f5f48c49ec7f9d5e6fd62135dd8ce8dd8e02b10 includes disjoint F03 discovery
metadata changes. No second queue, writer, provider credential, production
anchor service or externally dispatched inference.

## Implementation

Reuse the fixed preferred d1.3-ultra request, strict D01 normalizer and
D04 observation contract. One native HTTP POST to the existing direct
path on numeric IPv4 loopback only, with a fabricated bearer string.
No caller-selected host, URI, model, arbitrary state, proxy, redirect or
actual provider credential. A scrubbed isolated Python child, supervised
by the existing bounded_process deadline/output limiter, is killed and
reaped on timeout. The native HTTP response must be JSON, explicitly
length-framed or chunked, uncompressed, and within the existing maximum
body size. Reject duplicate/ambiguous framing, truncation, unsupported
encoding, oversize data and invalid typed envelope/model identity.
Return only fixed diagnostics, hashes, reported usage and the expected
fixture winner comparison. No raw response, headers, error body or
credential output. No automatic retry, fallback, spend or admission.
Timeout and uncertain transport outcomes hold; unknown billing is null.

## Validation

Local test-first RED: missing systemone_http_transport module. Eight
native HTTP test methods GREEN (2.918s), Python 3.13.5; compileall passed.
Actual loopback server tests exercise exact request bytes and one POST,
length/chunked framing, redirect refusal, 401/429/503, seven malformed
framing variants, oversize chunked response, wrong model, a silent body
and invalid caller context. Exact reconstructed dependency Git blobs:
bounded_process 920ce8ee81d9bd5c15dbb5fa73e95926884c48eb,
decision_systemone 51e6ced32aeca977987347677436700fce67c690,
systemone_hosted_probe 059effe44abf54e6446742ccc0605f5e8c41d927.
Source/test blobs c19fd03194e7461df5f45d852d51c5ddb20006d5 and
24dbc84681ba9b6c73cb28f534b006bb7ef8101d. Full repository Python 3.15.2
policy and independent review remain required. No full local checkout
or TLS/provider execution claim.

## Operational blockers and stop rule

Do not expand offline infrastructure indefinitely in lieu of owner-side
qualification. Exact version d1.3-ultra remains preferred; direct
Liquid's public d1-ultra family pricing/example do not establish
account-specific fixed version entitlement. OpenRouter lists the exact
liquid/d1.3-ultra candidate at USD 0.042 per million input and zero output
price; its own key guidance explicitly warns that an in-flight request
can exceed the key credit limit. A gateway cap alone is not a verified
hard total budget; provider route/retention and separate actual response
envelope qualification are required. Sources observed:
https://www.liquid.ai/pricing
https://www.liquid.ai/blog/d1-ultra
https://openrouter.ai/liquid/d1.3-ultra/
https://learn.openrouter.ai/courses/first-request/create-an-api-key
No model substitution, credit purchase, account configuration or secret
provisioning. No NAS device connected through the available remote tool.
The owner or trusted operator must provision the independently protected
private anchor domain and restricted provider credential out of band,
supply an explicit nonzero maximum spend and one fixed synthetic request
approval, and verify actual endpoint version, retention, price and hard
billable ceiling. Then qualify the admitted TLS collector and exact
provider observations through the existing gates, not this loopback
fixture. Actual trial/benchmark and live issue/PR actions remain held.

## Review correction and deployment observation

Review #347 reproduced permissive http.client chunk delimiters and incomplete
terminal trailers. Local RED on Python 3.13.5: all three new malformed-wire
subcases incorrectly returned valid_fixture_response. Replace the chunked
body read with a bounded explicit CRLF parser supporting a conservative
subset without extensions or trailers, retaining byte and subprocess deadline
limits. GREEN nine HTTP methods and eight native Git/SQLite anchor methods
(17 total, 3.347s), compileall; exact source/test blobs
83d9ec35731b7887bd0e82206b7f56bb7ac6ceaa and
55fe2ed2fe8bd951d7c8f673e61906bc4c3b118f. Exact relevant source and primary
test blobs reconstructed; three imported fixture helpers were extracted
from existing test files, not a full checkout. Full hosted suite and exact
review remain required. No new provider route or writer authority.

Actual Vercel connector discovery: live catalogue liquid/d1.3-ultra, one
Liquid endpoint, input USD 0.042/M tokens, zero output price, context 65536,
ZDR and no-training flags false. Account connection can list its team but
budget and routing-rule reads are denied HTTP 403; no available local Vercel
CLI or connected NAS device. Do not change team-wide routing or spending
settings or infer a protected budget. The gateway decision tool is billable
and its envelope differs from direct System One; no call was made. Retain
separate provider qualification and the operational stop rule. No secrets,
paid model call, actual billing, storage provisioning or admission.
