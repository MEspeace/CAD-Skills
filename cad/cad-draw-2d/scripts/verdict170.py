# Limits: statuses and digests are taken as reported; one digest on two endpoints is not flagged.
# Local review gate: REVIEW is not a release or authority signature; suspect is a lead, not blame.
import re

EDGES = {
    'source_model': ('source', 'model'),
    'source_drawing': ('source', 'drawing'),
    'model_drawing': ('model', 'drawing'),
}
ENDPOINTS = ('source', 'model', 'drawing')
ROW_KEYS = ('edge', 'status', 'observed')
STATUSES = ('PASS', 'FAIL', 'UNKNOWN')
DIGEST = re.compile(r'[0-9a-f]{64}')
REVIEW_REASON = 'ALL_EDGES_PASS_AWAITING_REVIEW'
HOLD_REASONS = (
    'INPUT_MALFORMED', 'ROW_MALFORMED', 'EDGE_INVALID', 'STATUS_INVALID',
    'ENDPOINTS_INVALID', 'DIGEST_INVALID', 'EDGE_DUPLICATED', 'BINDING_MISMATCH',
    'EDGE_FAILED', 'EDGE_MISSING', 'EDGE_UNKNOWN',
)


def _has_exact_keys(value, names):
    return (type(value) is dict and len(value) == len(names)
            and all(type(key) is str and key in names for key in value))


def _one_of(value, allowed):
    return type(value) is str and value in allowed


def _inspect(row):
    if not _has_exact_keys(row, ROW_KEYS):
        return None, 'ROW_MALFORMED'
    edge, observed = row['edge'], row['observed']
    if not _one_of(edge, EDGES):
        return None, 'EDGE_INVALID'
    if not _one_of(row['status'], STATUSES):
        return edge, 'STATUS_INVALID'
    if not _has_exact_keys(observed, EDGES[edge]):
        return edge, 'ENDPOINTS_INVALID'
    if not all(type(d) is str and DIGEST.fullmatch(d) for d in observed.values()):
        return edge, 'DIGEST_INVALID'
    return edge, None


def decide(rows):
    faults = set()
    claims = {edge: [] for edge in EDGES}
    if type(rows) is not list:
        faults.add('INPUT_MALFORMED')
        rows = []
    for row in rows:
        edge, fault = _inspect(row)
        if fault:
            faults.add(fault)
        if edge:
            claims[edge].append(None if fault else row)

    state, digests = {}, {name: set() for name in ENDPOINTS}
    for edge, found in claims.items():
        if len(found) != 1:
            faults.add('EDGE_DUPLICATED' if found else 'EDGE_MISSING')
        elif found[0]:
            state[edge] = found[0]['status']
            for name, digest in found[0]['observed'].items():
                digests[name].add(digest)
    if any(len(values) > 1 for values in digests.values()):
        faults.add('BINDING_MISMATCH')

    passed = [edge for edge in EDGES if state.get(edge) == 'PASS']
    failed = [edge for edge in EDGES if state.get(edge) == 'FAIL']
    unknown = [edge for edge in EDGES if edge not in passed and edge not in failed]
    suspect = []
    if not faults and len(failed) == 2 and len(passed) == 1:
        suspect = [name for name in ENDPOINTS if all(name in EDGES[edge] for edge in failed)]
    if failed:
        faults.add('EDGE_FAILED')
    if 'UNKNOWN' in state.values():
        faults.add('EDGE_UNKNOWN')
    ready = len(passed) == len(EDGES) and not faults
    return dict(
        status='REVIEW' if ready else 'HOLD',
        approved=False,
        failed=failed,
        unknown=unknown,
        reason=REVIEW_REASON if ready else min(faults, key=HOLD_REASONS.index),
        suspect=suspect,
    )
