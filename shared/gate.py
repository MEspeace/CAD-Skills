"""TokenReview 0.4: offline coverage ledger for blind review replies, not proof of correctness.
Parsing hides duplicate JSON keys, so the loader must reject them (json object_pairs_hook)."""
from collections.abc import Mapping

DECISIONS = {"OK": "ok", "FLAG": "flagged", "UNKNOWN": "unknown"}
MAX_REASON = 240


def _visible(value):
    """True for an exact str with a visible character, so zero-width text counts as blank."""
    return type(value) is str and any(c.isprintable() and not c.isspace() for c in value)


def _obligations(packet):
    """Return ({item ID: evidence ID set}, None), or ({}, label) if the packet is unusable."""
    items = packet.get("items") if isinstance(packet, Mapping) else None
    if type(items) is not list or not _visible(packet.get("batch")):
        return {}, "packet_malformed"
    required = {}
    for i, item in enumerate(items):
        item = item if isinstance(item, Mapping) else {}
        item_id, evidence = item.get("id"), item.get("evidence")
        if not (_visible(item_id) and item_id not in required and type(evidence) is list
                and all(map(_visible, evidence)) and 0 < len(evidence) == len(set(evidence))):
            return {}, f"packet_item:items[{i}]"
        required[item_id] = set(evidence)
    return required, None if required else "no_obligations"


def _row_faults(row, required):
    """Label every fault in a row naming a known item; required is that item's evidence set."""
    if len(row) != 4:
        return ["row_length"]
    decision, evidence, reason = row[1:]
    listed = type(evidence) is list and all(type(e) is str for e in evidence)
    cited = set(evidence) if listed else set()
    return [label for label, failed in (
        ("decision_invalid", type(decision) is not str or decision not in DECISIONS),
        ("evidence_not_str_list", not listed),
        ("evidence_duplicate", listed and len(cited) != len(evidence)),
        ("evidence_missing", listed and required - cited),
        ("evidence_unexpected", cited - required),
        ("reason_blank_or_not_str", not _visible(reason)),
        ("reason_too_long", type(reason) is str and len(reason) > MAX_REASON),
    ) if failed]


def reconcile(packet, reply):
    """Sort each required ID into exactly one of missing, invalid, flagged, unknown or ok.
    errors entries read label[:rows[i]][:item ID] and never echo reply text; rows naming no
    required item appear only there. metrics.answered counts valid rows, UNKNOWN included."""
    required, fault = _obligations(packet)
    fault = (fault or (not isinstance(reply, Mapping) and "reply_not_mapping")
             or (set(reply) != {"batch", "rows"} and "reply_bad_keys")
             or (reply["batch"] != packet["batch"] and "batch_mismatch")
             or (type(reply["rows"]) is not list and "rows_not_list"))
    rows, errors = ([], [fault]) if fault else (reply["rows"], [])
    ledger = {"missing": [], "invalid": [], "flagged": [], "unknown": [], "ok": []}
    hits = {item_id: [] for item_id in required}
    for i, row in enumerate(rows):
        key = row[0] if type(row) is list and row else None
        if type(key) is str and key in hits:
            hits[key].append(i)
        else:
            label = "unexpected_id" if type(key) is str else "malformed_row"
            errors.append(f"{label}:rows[{i}]")
    for item_id, found in hits.items():
        faults = [f"duplicate_row:rows[{i}]" for i in found if len(found) > 1]
        faults += [f"{name}:rows[{i}]" for i in found
                   for name in _row_faults(rows[i], required[item_id])]
        errors += [f"{name}:{item_id}" for name in faults]
        bucket = "invalid" if faults else DECISIONS[rows[found[0]][1]] if found else "missing"
        ledger[bucket].append(item_id)
    errors += [f"missing_row:{item_id}" for item_id in ledger["missing"] if not fault]
    answered = sum(len(ledger[name]) for name in DECISIONS.values())
    clean = not errors and len(ledger["ok"]) == len(required)
    return {"status": "REVIEW" if clean else "HOLD", "approved": False, "errors": errors,
            "metrics": {"expected": len(required), "answered": answered}, **ledger}
