# Ginsim reviewed gitleaks findings

Nine exact `generic-api-key` identities from full-history gitleaks 8.30.1 were reviewed on 2026-12-28: one synthetic evidence identifier in `src/model/module_d_proxy.py`, five public citation-graph node keys in `docs/CITATION_GRAPH.json`, and one review/author metadata identifier. Each registry entry is bound to the exact commit, path, rule, line and SHA-256 of the flagged value; no path, rule or value class is broadly allowlisted. Evidence: https://github.com/edithatogo/ginsim/actions/runs/52275948105

Velma annotation: read-only review requested for exact-fingerprint scope, non-credential classification and absence of broad allowlisting.
