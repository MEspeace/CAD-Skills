"""Coverage check for an independent review ledger: fails closed, never approves."""

FIELDS = ("scope", "status", "evidence", "reason")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _texts(value):
    return isinstance(value, list) and bool(value) and all(map(_text, value))


def coverage(expected, rows, events):
    """Return a JSON-safe summary. REVIEW means ready for a human, not approved.

    missing: expected scopes that no row names. flags, unknown: scopes given that
    status, even by a faulty row. answered: scopes with exactly one row, and it is valid.
    Row errors give positions only, so reviewer text is never echoed.
    """
    errors, inputs = [], []
    for name, value, kind in (("expected", expected, dict), ("rows", rows, list),
                              ("events", events, dict)):
        if not isinstance(value, kind):
            errors.append(f"{name}: must be a {kind.__name__}")
        inputs.append(value if isinstance(value, kind) else kind())
    expected, rows, events = inputs
    if not expected:
        errors.append("expected: no scopes to cover")
    allowed, records, found, revisions = {}, {}, {}, set()
    for scope, keys in expected.items():
        allowed[scope] = set(keys) if _text(scope) and _texts(keys) else set()
        if not allowed[scope]:
            errors.append(f"expected {scope!r:.80}: needs a name and a list of evidence IDs")
    for key, event in events.items():
        if isinstance(event, dict) and _text(event.get("scope")) and _text(event.get("revision")):
            records[key] = (event["scope"], event["revision"])
        else:
            errors.append(f"event {key!r:.80}: needs string scope and revision")
    for n, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"rows[{n}]: must be a dict")
            continue
        scope, status, evidence, reason = (row.get(field) for field in FIELDS)
        known = isinstance(scope, str) and scope in allowed
        cited = _texts(evidence) and len(set(evidence)) == len(evidence)
        checks = [(set(row) == set(FIELDS), "fields must be exactly " + ", ".join(FIELDS)),
                  (known, "scope is not expected"),
                  (not known or scope not in found, "duplicate scope"),
                  (status in ("OK", "FLAG", "UNKNOWN"), "status must be OK, FLAG or UNKNOWN"),
                  (_text(reason) and len(reason) <= 240, "reason must be 1 to 240 characters"),
                  (cited, "evidence must be a nonempty list of unique IDs")]
        for k, key in enumerate(evidence if cited else ()):
            owner, revision = records.get(key, (None, None))
            revisions.add(revision)
            checks += [(owner is not None, f"evidence[{k}] has no valid event"),
                       (owner in (None, scope), f"evidence[{k}] belongs to another scope"),
                       (not known or key in allowed[scope], f"evidence[{k}] is not allowed")]
        bad = [message for passed, message in checks if not passed]
        errors.extend(f"rows[{n}]: {message}" for message in bad)
        if known:
            found.setdefault(scope, []).append((status, not bad))
    if len(revisions - {None}) > 1:
        errors.append("evidence: cited revisions differ")
    flags, unknown = ([s for s in allowed if any(got == wanted for got, _ in found.get(s, ()))]
                      for wanted in ("FLAG", "UNKNOWN"))
    ready = bool(allowed) and not errors and all(found.get(s) == [("OK", True)] for s in allowed)
    return {"status": "REVIEW" if ready else "HOLD", "approved": False, "errors": errors,
            "missing": [s for s in allowed if s not in found], "flags": flags, "unknown": unknown,
            "answered": sum(len(r) == 1 and r[0][1] for r in found.values())}
