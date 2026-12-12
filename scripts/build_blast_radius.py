#!/usr/bin/env python3
"""Describe active rollout targets without promoting component checks to consumers."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def by_profile(rows: list[dict], kind: str) -> dict[str, dict]:
    result = {}
    for row in rows:
        profile = row['profile']
        if profile in result:
            raise ValueError(f'duplicate {kind} profile: {profile}')
        result[profile] = row
    return result


def build_graph(registry: dict, qualifications: dict) -> dict:
    """Return configuration and required gates, never an execution receipt."""
    if qualifications.get('schema_version') not in (1, 2):
        raise ValueError('unsupported canary registry version')
    live = by_profile(qualifications['canaries'], 'live canary')
    components = by_profile(qualifications.get('component_qualifications', []), 'component qualification')
    if any(row.get('acceptance') != 'component_only' for row in components.values()):
        raise ValueError('component qualification cannot grant consumer acceptance')
    profiles: dict[str, list[str]] = {}
    for row in registry['repositories']:
        if (row.get('canonical_status') == 'superseded'
                or row.get('maintenance_tier') == 'historical'
                or row.get('support_status') == 'unsupported'
                or row.get('archived') is True or row.get('disabled') is True):
            continue
        profiles.setdefault(row['profile'], []).append(row['repository'])
    graph = {}
    for profile, repositories in sorted(profiles.items()):
        graph[profile] = {
            'canary': live.get(profile, {}).get('repository'),
            'component_qualification': components.get(profile),
            'blast_radius': len(repositories),
            'repositories': sorted(repositories),
            'rollout_gate': 'canary_success' if profile in live else 'consumer_canary_required',
        }
    return {'schema_version': 2, 'evidence_scope': 'configuration_only', 'profiles': graph}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--registry', type=Path, required=True)
    parser.add_argument('--canaries', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    registry = json.loads(args.registry.read_text(encoding='utf-8-sig'))
    qualifications = json.loads(args.canaries.read_text(encoding='utf-8-sig'))
    payload = build_graph(registry, qualifications)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
