"""Fail-closed ledger joiner: returns HOLD or REVIEW, never an approval.

REVIEW requires an OK answer for each task; a human still decides.
`missing` also lists tasks whose answers were rejected.
Replay is caught within one call. Across runs it only shows up as a wrong token,
so issue fresh random tokens for every run.
"""
import unicodedata
from collections import Counter

KEYS = {"id", "kind", "token"}
STATUSES = {"OK", "FLAG", "UNKNOWN"}
BLANK = set("\u115f\u1160\u2800\u3164\uffa0\U00013441\U00013442\U0001d159")  # blank glyphs


def _visible(s):
    """True for a plain str with visible text and no control or format characters."""
    cats = {c: unicodedata.category(c) for c in s} if type(s) is str else {}
    return (not any(k[0] == "C" or k in ("Zl", "Zp") for k in cats.values())
            and any(k[0] in "LNPS" and c not in BLANK for c, k in cats.items()))


def reconcile(tasks, answers):
    out = {"status": "HOLD", "approved": False, "answered": 0,
           "errors": [], "flags": [], "unknown": [], "missing": []}
    errors = out["errors"]  # fixed text and row numbers only, never input text
    if type(tasks) is not list or not tasks or not all(
            type(t) is dict and t.keys() == KEYS and all(map(_visible, t.values()))
            for t in tasks):
        errors.append("tasks: empty or malformed")
        return out
    want = {t["id"]: t["token"] for t in tasks}
    if len({*want, *want.values()}) != 2 * len(tasks):
        errors.append("tasks: ids and tokens not all distinct")
        return out
    if type(answers) is not list:
        errors.append("answers: not a list")
        answers = []
    rows, got = {}, {}
    for i, a in enumerate(answers):
        if type(a) is list and len(a) == 4 and all(type(x) is str for x in a):
            rows[i] = a
        else:
            errors.append(f"answer[{i}]: malformed")
    ids = Counter(a[0] for a in rows.values())
    tokens = Counter(a[1] for a in rows.values())
    for i, (tid, token, status, reason) in rows.items():
        bad = [name for name, hit in (
            ("unexpected id", tid not in want),
            ("duplicate id", ids[tid] > 1),
            ("replayed token", tokens[token] > 1),
            ("wrong token", want.get(tid, token) != token),
            ("bad status", status not in STATUSES),
            ("bad reason", len(reason) > 200 or not _visible(reason)),
        ) if hit]
        errors.extend(f"answer[{i}]: {name}" for name in bad)
        if not bad:
            got[tid] = status
    out["answered"] = len(got)
    out["flags"] = [k for k in want if got.get(k) == "FLAG"]
    out["unknown"] = [k for k in want if got.get(k) == "UNKNOWN"]
    out["missing"] = [k for k in want if k not in got]
    if out["missing"]:
        errors.append("answers: missing")
    if not errors and not out["flags"] and not out["unknown"]:
        out["status"] = "REVIEW"
    return out
