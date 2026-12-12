"""Advisory comparison of a declared release-card table against observed pins.

The caller supplies independently observed current revisions and release readback.
This function authenticates neither provider observations nor publication rights.
It does not acquire content, invoke a model, reserve a writer or change a repo.
"""
import hashlib
import json
import re

MAX_CARD_BYTES = 131072
FIELDS = {'repository_id', 'github_revision', 'hub_repository', 'hub_revision',
          'policy_revision', 'release_id', 'github_manifest_oid', 'hub_manifest_oid',
          'card_oid', 'current', 'objects_verified'}
SHA = re.compile(r'[0-9a-f]{40}\Z')
REPO = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\Z')
RELEASE = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,99}\Z')
HEADER = '| Release | Registered artifacts | Layer and scope |'


def _matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _release_rows(data):
    """Read only this declared table, never reinterpret historical prose."""
    try:
        # GFM lines end only with LF, CRLF or CR; other Unicode separators
        # cannot turn unsupported one-line markup into a current inventory.
        lines = data.decode('utf-8').replace('\r\n', '\n').replace('\r', '\n').split('\n')
    except UnicodeError:
        return None
    heading = '## Release inventory'
    if lines.count(heading) != 1:
        return None
    start = lines.index(heading)
    section = []
    for line in lines[start + 1:]:
        if line.startswith('## '):
            break
        section.append(line)
    # ponytail: abstain on ambiguous markup in the candidate context; qualify
    # a real Markdown parser only if this conservative boundary loses utility.
    if any(line.lstrip().startswith('<')
           or any(marker in line for marker in ('```', '~~~', '<!--', '-->'))
           for line in lines[:start] + section):
        return None
    if section.count(HEADER) != 1:
        return None
    table = section[section.index(HEADER) + 1:]
    if not table or not re.fullmatch(r'\|[ \t]*-{3,}[ \t]*\|[ \t]*-{3,}[ \t]*\|[ \t]*-{3,}[ \t]*\|', table[0]):
        return None
    found = set()
    for line in table[1:]:
        if not line.strip(' \t'):
            break
        cells = line.split('|')
        if len(cells) != 5 or cells[0] or cells[-1]:
            return None
        item = cells[1].strip(' \t')
        if item == '`gold/experiments/`':
            continue
        if not item.startswith('`') or not item.endswith('`') or not _matches(RELEASE, item[1:-1]):
            return None
        release = item[1:-1]
        if release in found:
            return None
        found.add(release)
    return found or None


def assess_release_card(snapshot, card):
    """Return a bounded finding, not an agent dispatch or an approval."""
    if (not isinstance(snapshot, dict) or set(snapshot) != FIELDS
            or type(snapshot['repository_id']) is not int or snapshot['repository_id'] <= 0
            or not _matches(REPO, snapshot['hub_repository'])
            or not _matches(RELEASE, snapshot['release_id'])
            or any(not _matches(SHA, snapshot[key]) for key in (
                'github_revision', 'hub_revision', 'policy_revision', 'github_manifest_oid',
                'hub_manifest_oid', 'card_oid'))
            or type(snapshot['current']) is not bool
            or (snapshot['objects_verified'] is not None and type(snapshot['objects_verified']) is not bool)
            or not isinstance(card, bytes) or not 0 < len(card) <= MAX_CARD_BYTES):
        raise ValueError('invalid_alignment_observation')
    encoded = json.dumps(snapshot, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    # SHA-1 is used only for Git object identity; release SHA-256 verification is upstream.
    oid = hashlib.sha1(b'blob ' + str(len(card)).encode() + b'\0' + card,
                       usedforsecurity=False).hexdigest()
    if not snapshot['current']:
        status, route = 'hold_stale_snapshot', 'hold'
    elif snapshot['github_manifest_oid'] != snapshot['hub_manifest_oid']:
        status, route = 'hold_manifest_disagreement', 'hold'
    elif snapshot['objects_verified'] is not True:
        status, route = 'hold_inventory_unverified', 'hold'
    elif oid != snapshot['card_oid']:
        status, route = 'hold_card_identity', 'hold'
    else:
        releases = _release_rows(card)
        if releases is None:
            status, route = 'semantic_review_required', 'local_agent_candidate'
        elif snapshot['release_id'] in releases:
            status, route = 'aligned', 'none'
        else:
            status, route = 'document_gap', 'deterministic_proposal'
    return {'schema_version': 1, 'fingerprint': hashlib.sha256(encoded).hexdigest(),
            'status': status, 'route': route, 'source_authenticated': False,
            'inference_authorized': False, 'write_authorized': False,
            'merge_authorized': False}
