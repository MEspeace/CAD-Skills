"""Affected-scope verifier: decides which review results may be reused.

Fails closed: invalid input raises ValueError, and any difference in a node's canonical
JSON (1 vs 1.0, -0.0 vs 0.0, deps order) counts as an update. It sees only the graph, so
schema, units, layout, profile and view settings must be nodes their consumers depend on,
or part of the consumers' data. A change recorded anywhere else will not block reuse.
"""
import json

_FIELDS = {'kind', 'deps', 'data'}
_TEXT, _VALUE, _LEAVE = range(3)
_scalar = json.JSONEncoder(ensure_ascii=False, allow_nan=False).encode


def _canonical(root):
    """Return canonical JSON text without recursion; ValueError unless strict JSON."""
    out, open_ids, stack = [], set(), [(_VALUE, root)]
    while stack:
        op, item = stack.pop()
        if op == _TEXT:
            out.append(item)
        elif op == _LEAVE:
            open_ids.remove(item)
        elif item is None or type(item) in (str, bool, int, float):
            out.append(_scalar(item))  # ValueError on NaN and infinities
        elif type(item) not in (dict, list):
            raise ValueError(f'not a JSON value: {type(item).__name__}')
        elif id(item) in open_ids:
            raise ValueError('data contains itself')
        else:
            is_map = type(item) is dict
            if is_map and any(type(key) is not str for key in item):
                raise ValueError('non-string key in data')
            open_ids.add(id(item))
            out.append('{' if is_map else '[')
            stack += [(_LEAVE, id(item)), (_TEXT, '}' if is_map else ']')]
            parts = ([(_scalar(key) + ':', item[key]) for key in sorted(item)] if is_map
                     else [('', child) for child in item])
            for index in range(len(parts) - 1, -1, -1):
                label, child = parts[index]
                stack += [(_VALUE, child), (_TEXT, (',' if index else '') + label)]
    return ''.join(out)


def _load(graph):
    """Validate one snapshot; return canonical text and direct dependents, both by ID."""
    if type(graph) is not dict or any(type(node) is not str for node in graph):
        raise ValueError('snapshot must be a dict with string IDs')
    text, rdeps = {}, {node: [] for node in graph}
    for node, record in graph.items():
        if type(record) is not dict or record.keys() != _FIELDS:
            raise ValueError(f'{node!r}: record needs exactly kind, deps and data')
        deps = record['deps']
        if type(record['kind']) is not str or type(deps) is not list:
            raise ValueError(f'{node!r}: kind must be a string and deps a list')
        if any(type(dep) is not str for dep in deps) or len(set(deps)) != len(deps):
            raise ValueError(f'{node!r}: deps must be unique string IDs')
        for dep in deps:
            if dep not in rdeps:
                raise ValueError(f'{node!r}: unknown dependency {dep!r}')
            rdeps[dep].append(node)
        text[node] = _canonical(record)
    waiting = {node: len(record['deps']) for node, record in graph.items()}
    order = [node for node in graph if not waiting[node]]
    for node in order:  # Kahn's algorithm: order grows here, and cycle members never join
        for user in rdeps[node]:
            waiting[user] -= 1
            if not waiting[user]:
                order.append(user)
    if len(order) != len(graph):
        raise ValueError('dependency cycle')
    return text, rdeps


def impact(before, after):
    """Classify node IDs; only results for IDs in 'keep' may be reused."""
    (old, old_rdeps), (new, new_rdeps) = _load(before), _load(after)
    added, deleted = new.keys() - old.keys(), old.keys() - new.keys()
    updated = {node for node in old.keys() & new.keys() if old[node] != new[node]}
    affected = added | deleted | updated
    queue = list(affected)
    for node in queue:  # queue grows here, following edges from either snapshot
        fresh = set(old_rdeps.get(node, ())).union(new_rdeps.get(node, ())) - affected
        affected |= fresh
        queue.extend(fresh)
    return {'added': sorted(added), 'deleted': sorted(deleted), 'updated': sorted(updated),
            'affected': sorted(affected), 'keep': sorted(new.keys() - affected)}
