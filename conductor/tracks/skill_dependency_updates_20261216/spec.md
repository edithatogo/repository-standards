# Specification: versioned agent skill updates

## Problem

Renovate already discovers Conductor submodules, but a Git pointer update does
not reconcile a release lock or locally adapted SKILL.md files. The shared
preset's general digest automerge policy also needs explicit skill exceptions.
Copied skills and host-installed plugins have different update mechanisms.

## Accepted design

1. Keep Renovate as the dependency update owner and put shared rules in
   edithatogo/renovate-config. Preserve unrelated dependency policy and zero
   mandatory human approvals. Skill changes receive automated checks and
   independent agent review before the existing protected merge process.
2. Use native submodules/packages/APM before custom machinery. In this repository,
   discover published stable Conductor releases from the existing release lock;
   prepare the release, version, immutable Git pointer and checkout together.
   Reject incomplete, dirty, mismatched-source and malformed candidates.
3. In pelican-bench, reuse the existing installation helper and lock. Remove the
   hardcoded refresh revision, bind the index/checkout/lock and adapted skill
   bytes, and reconcile the actual upstream update while preserving local rules.
4. Execute a native APM pilot with pinned real sources for an owned reusable skill
   and Ponytail. Retain a generated lockfile, explicit target, frozen reinstall
   verification and actionable compatibility constraints. Do not claim a
   repository dependency updates an unrelated marketplace/global installation.
5. Record observed installation forms and unknowns. Private sources require the
   updater's actual source access; no credential or visibility changes are part
   of this implementation.

## Acceptance

- Meaningful negative controls reject pointer-only updates, mismatched versions,
  unreviewed adaptations and dirty/unsafe installation paths.
- The actual shared Renovate rules preserve ordinary dependency automerge while
  holding skill updates for their receiving checks and independent review.
- A real consumer upgrade and APM frozen installation run are evidenced.
- Existing repository checks pass on each receiving candidate. Conductor statuses
  reflect observed source, execution and reception without claiming estate rollout.

## Boundaries

No new scheduler, dependency bot, inference provider, paid service, repository
retirement or blanket portfolio activation. Existing protection and scientific
requirements remain owned by each receiving repository. No upstream prompt is
executed merely to discover or validate its dependency metadata.
