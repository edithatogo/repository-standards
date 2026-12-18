# Finalizing evidence after collection

F01 collection can take long enough to cross a contributor's existing freshness
deadline. Scheduled run 49937576382 reported `stale_or_future_snapshot` after
roughly 353 seconds of collection and produced no new aggregate artifact. The
public log does not identify which private observation caused that error. A
synthetic counterexample reproduces the supported failure mechanism: a schedule
success is fresh at collection start and expires before output validation.

The collector now finalizes each newly collected snapshot against an explicit
end clock. It checks the original schema and validates the original claims at
the original collection start before copying or aging any claim. Affirmative nested schedule and current-CI
claims are checked even when another contributor makes their composite fail or
unknown. Invalid source bindings, forged deadlines or grace, malformed timestamps,
and evidence that was already stale or future-dated at collection start remain
errors. Time passing cannot repair those claims.

Only elapsed successful claims are downgraded. Existing negative and unavailable
observations retain their meaning, while composites are recomputed from their
children. Generation time, observation time, evidence time, source identities,
run identities and individual deadlines remain unchanged.

| Evidence | Existing boundary | End-of-collection result |
| --- | --- | --- |
| Scheduled execution | At or after the original cadence/age deadline | Passing leaf becomes stale |
| Current CI | More than eight days after its original evidence time | Passing leaf becomes stale |
| Exception review date | At the following UTC midnight | Passing observation becomes stale |

Exception observations contain original aggregate counts and only the earliest
review deadline. The finalizer retains those dated counts and deadline; it does
not invent how many individual reviews expired. An existing failure stays a
failure. Only an elapsed bound on a non-passing exception stops constraining the
residual envelope; a future exception deadline still limits it. Independent
snapshot validation rejects an expired exception pass even when finalization is
not invoked.

The residual envelope is the earliest remaining contributor deadline, capped at
the original generation time plus 24 hours. Current-CI passes also constrain it
to their original eight-day age limit. Removing an expired success from the
residual calculation can move the aggregate expiry beyond that contributor's
old deadline, but that contributor is then explicitly stale and the original
24-hour cap is unchanged. No deadline is calculated as collection end plus a new
TTL. An exact eight-day current-CI success at collection start still satisfies
the inclusive run rule, but its zero-length envelope remains invalid; the
collector does not manufacture a usable lifetime for it.

Finalization does not refresh an existing published or signed artifact. Reusing
the original start cannot renew its TTL, and a previously finalized exception
aggregate can be rejected when presented as a new original collection. A
collection lasting beyond its original 24-hour limit also remains invalid.
The later output clock and the separate publisher freshness checks still reject
evidence that expires after finalization. Short-lived surviving evidence can
therefore legitimately remain unpublishable.

No schema, credential, workflow trigger, registry, publisher, attestation,
permission or freshness constant changes. The original failed run and expired
artifacts remain historical evidence. Source tests establish this bounded timing
behavior; they do not establish a new live capture, provider activation, complete
estate conformance or F01 acceptance.

## Verification

The focused tests use synthetic repositories, workflows and credentials with a
fake API. They exercise the real collector entry point and output validation,
including crossing deadlines, mixed composites, original-proof rejection,
remaining deadlines, repeated finalization, unchanged timestamps and the later
write refusal.

```sh
PYTHONPATH=scripts:tests .venv/bin/python -m unittest -v test_estate_evidence_finalization
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
python3 scripts/agent_preflight.py --changed-only
```

The existing F01 schedule, publication, public-redaction and schema checks remain
applicable. Receive this source only through independent review and all required
native checks; keep live collection and publication acceptance separate.
