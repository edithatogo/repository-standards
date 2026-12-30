# Power Platform & Power BI Modular Stack Standard

This standard defines an explicit, opt-in `power-platform-bi` archetype (`profiles/power-platform-bi.json`) distilled from production work across `edithatogo/careops`, `edithatogo/careops-rostering`, and `edithatogo/careops-workforce`.

## 1. Dual-Plane Dataverse ALM

- **Plane 1 (default orchestration environment):** Orchestration flows, environment variables, and connection references only. Prohibit Dataverse schema/code components (`[1, 20, 70, 91, 92, 95]`: Entity, Security Role, Plugin Assembly, SDK Message Processing Step, Service Endpoint, Web Resource).
- **Plane 2 (managed promotion):** Dedicated Dev → QA → Prod environments with managed upgrades.
- **Offline qualification:** Pin both `pac` CLI and `.NET` SDK (`global.json` with `"rollForward": "disable"`). Every tracked solution must pass `pac solution pack` → `pac solution unpack` round-trip manifest equality on `Other/Solution.xml`.
- **Deterministic packaging:** Pack archives with fixed ZIP timestamps `(2026, 1, 1, 0, 0, 0)` and emit a `SHA256SUMS.txt` alongside `unmanaged` and `managed` ZIPs.
- **Secret-free settings:** Track only `deploymentSettings.{dev,test,prod}.example.json` templates with empty or placeholder values. Gate cloud Solution Checker to manual `workflow_dispatch` on private `main` only.

## 2. Public / Private Power BI PBIP Separation

- Track clean PBIP/TMDL source in Git with **zero** inline base64 snapshots, `DATATABLE(...)` payloads, personal filesystem paths, or live tenant URLs.
- Bind tenant/site URLs only through an explicit `alm_gate.py --bind <config> <output_dir>` step that refuses outputs inside the repository root, writes mode `0700` artifacts, and emits a SHA-256 `binding-receipt.json`.
- Normalize TMDL for Fabric Service REST import: table-level `///` doc comments, double-tab indentation on multi-line expressions, unique expression/table names, and parameterized `pSharePointSiteUrl` / `Web.Contents(..., [RelativePath=...])` bindings so Power BI Service does not reject refreshes as dynamic data sources.
- Validate PBIR page/visual geometry, contrast, and schema envelopes offline.

## 3. Fail-Closed Harness & Coverage Evidence

- Write a self-invalidating receipt (`local_passed: false`) **before** running any check so an aborted run can never leave a stale pass.
- Validate per-module statement and branch coverage using raw integer counts (never rounded display percentages).
- Enforce a publication-boundary `harness/policy.json` covering forbidden tracked prefixes, SHA-256+span-pinned secret reviews, and read-only workflow `permissions:`.
- Check Conductor track index/plan integrity as part of the harness gate.

## 4. Offline Privacy Pre-Push Gate

- Run offline secret + Presidio scanning before push with content-free diagnostics (`file:line [ENTITY]`).
- Scope remote-tip confirmation to the **target ref(s) being pushed** rather than all remote heads so unrelated bot force-pushes (e.g., Renovate) do not abort long offline scans with `remote_tips_changed`.

## Adoption Checklist

1. Declare `"profile": "power-platform-bi"` explicitly in the repository policy/registry entry.
2. Add `powerplatform/segmentation.yaml`, secret-free `deploymentSettings.*.example.json`, and unpacked solution under `powerplatform/solutions/<SolutionName>/`.
3. Add an `alm_gate.py` supporting `--check`, `--pack`, and `--bind` (outside repo root).
4. Wire offline `pac solution pack`/`unpack` round-trip parity into CI and gate cloud Solution Checker to private `main` manual dispatch.
