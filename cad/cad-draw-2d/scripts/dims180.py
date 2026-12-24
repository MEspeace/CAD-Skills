"""Check auto-rendered dimension text against the raw CAD measurement."""
import math
import re
from decimal import Decimal
from fractions import Fraction

MM_PER_UNIT = {"mm": Fraction(1), "in": Fraction(254, 10)}
READ_NOISE_MM = Fraction(1, 10**7)
MAX_VALUE = 10**7  # keeps double spacing finer than the read noise, even in inches
MAX_CHARS = 64
MAX_PLACES = 1100  # fits any exact double, blocks Decimal("1E-999999999")
PLAIN = re.compile(r"[0-9]+(?:\.[0-9]+)?|\.[0-9]+")
SHOWN = re.compile(r"(\()?((?:0|[1-9][0-9]*)(?:[.,][0-9]+)?|[.,][0-9]+)(?(1)\))")


def _exact(raw):
    """Return (Fraction, None) for a safe positive number, else (None, reason)."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str, Decimal, Fraction)):
        return None, "TYPE"
    if isinstance(raw, str):
        if len(raw) > MAX_CHARS:
            return None, "RANGE"
        if not PLAIN.fullmatch(raw):
            return None, "SYNTAX"
        raw = Fraction(raw)
    elif isinstance(raw, float) and not math.isfinite(raw):
        return None, "NONFINITE"
    elif isinstance(raw, Decimal):
        if not raw.is_finite():
            return None, "NONFINITE"
        if raw.as_tuple().exponent < -MAX_PLACES:
            return None, "RANGE"
    elif isinstance(raw, Fraction) and raw.denominator > 10**MAX_PLACES:
        return None, "RANGE"
    return (Fraction(raw), None) if 0 < raw <= MAX_VALUE else (None, "RANGE")


def inspect_dimension(
    measure, observed, override, unit, digits, factor="1", expected_mm=None
) -> dict:
    """Return issue codes and REVIEW/HOLD; nothing is ever approved automatically."""
    issues = []
    size, reason = _exact(measure)
    if reason:
        issues.append("MEASURE_" + reason)
    scale = MM_PER_UNIT.get(unit) if isinstance(unit, str) else None
    if scale is None:
        issues.append("UNIT_UNSUPPORTED")
    digits_ok = type(digits) is int and 0 <= digits <= 8
    if not digits_ok:
        issues.append("DIGITS_INVALID")
    if _exact(factor)[0] != 1:  # DIMLFAC is checked, never applied
        issues.append("FACTOR_UNSUPPORTED")
    if override is not None and not isinstance(override, str):
        issues.append("OVERRIDE_TYPE")
    elif override not in (None, "", "<>", "(<>)"):
        typed_number = SHOWN.fullmatch(override)
        issues.append("OVERRIDE_LITERAL" if typed_number else "OVERRIDE_UNSUPPORTED")

    shown = None
    if not isinstance(observed, str):
        issues.append("OBSERVED_TYPE")
    elif len(observed) > MAX_CHARS:
        issues.append("OBSERVED_RANGE")
    elif not (found := SHOWN.fullmatch(observed)):
        issues.append("OBSERVED_SYNTAX")
    else:
        text = found[2].replace(",", ".")
        shown = Fraction(text)
        if digits_ok and len(text.partition(".")[2]) > digits:
            issues.append("OBSERVED_PRECISION")

    if digits_ok and None not in (size, scale, shown):
        half_step = Fraction(1, 2 * 10**digits)
        # Read noise can push an exact tie either way, so both neighbours pass.
        if abs(shown - size) * scale > half_step * scale + READ_NOISE_MM:
            issues.append("OBSERVED_MISMATCH")
    if expected_mm is not None:
        expected, reason = _exact(expected_mm)
        if reason:
            issues.append("EXPECTED_" + reason)
        elif None not in (size, scale) and abs(size * scale - expected) > READ_NOISE_MM:
            issues.append("EXPECTED_MISMATCH")
    return {"issues": issues, "status": "HOLD" if issues else "REVIEW", "approved": False}
