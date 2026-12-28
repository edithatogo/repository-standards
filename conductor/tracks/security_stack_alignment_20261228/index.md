# Deterministic security stack alignment

Coordinate the accepted eight-layer security upgrade across existing owners.
The [metadata](metadata.json) is this track's readiness authority; linked
capability tracks retain their implementation and consumer acceptance records.

- [Source-bound security gap analysis](SECURITY_GAP_ANALYSIS.md)
- [Architecture and ownership contract](spec.md)
- [Phased implementation plan and receiving criteria](plan.md)
- [Phase 1 implementation and qualification](phase1-implementation.md)
- [Source-bound local qualification receipt](phase1-local-qualification-20261228.json)
- [Current integration and receiving record](phase1-receiving-20261228.md)
- [Hosted producer and consumer qualification](phase1-hosted-qualification-20261228.json)
- [Seven-starter component qualification](phase1-starter-qualification-20261228.json)
- [Static profile operator contract](../../../docs/security-static-standard.md)

The Phase 1 producer and root CI integration are received through PR #734 at
`367159d31d912fcb034ee1bd8387b00f7dee035a`. The actual `.github` consumer is received
through its PR #21 at `99483b2f0b115efd4159716118772520dcda62c5`. Managed/starter
delivery is component-qualified and awaiting its receiving checks. Follow
[the existing agentic workflow](../../../docs/agentic-development.md) for
independently reviewed candidates and ordinary reception under existing checks.

SEC-10's source/input contract and SEC-00's planning reception are complete.
Maintenance PR #730 is received and the active default CodeQL producer supplies
the required checks. SEC-11 retains the legacy OpenGrep coverage/disposition
gate. SEC-12's reporting and actual consumer qualification are complete; its
managed/starter reception remains open. Reconcile current main before integration.
