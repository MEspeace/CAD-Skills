"""Exact quantity contract shared by the local CAD, SolidWorks and TokenReview tools.

quantity(raw, unit) returns a dict of four plain strings:
  raw    the source lexeme, unchanged. It alone records reporting precision ("1.500" and
         "1.5" have the same value); no rounding or tolerance is inferred from it.
  unit   the unit code as given, case-sensitive.
  base   the canonical unit: mm, mm2, mm3, kg, N, MPa or deg.
  value  the exact amount in base: a finite decimal without trailing fractional zeros, or a
         reduced "n/d" if there is none. Radians always end in "/pi": 1 rad is "180/pi",
         0 rad is "0/pi", and 1/7 rad is "180/7/pi", meaning 180/7 divided by pi.

raw may be a decimal ("-0", ".5", "1.2300e-4"), a simple fraction ("1/64") or a mixed
fraction ("-1 1/2": the sign covers both parts and the fraction part must be below 1).
Anything else is rejected, including a leading "+" and a trailing ".", which the contract
does not name. Every rejection is a ValueError.
"""

import re
from fractions import Fraction

MAX_RAW_CHARS = 128  # chosen cap: the contract says "giant" without giving a number
MAX_EXPONENT = 100

_DECIMAL = re.compile(r"-?(?:[0-9]+(?:[.][0-9]+)?|[.][0-9]+)(?:(?:e|E)([+-]?[0-9]+))?")
_FRACTION = re.compile(r"(-?)(?:([0-9]+) )?([0-9]+)/([0-9]+)")
_KEYS = {"raw", "unit", "base", "value"}
_INCH = Fraction(127, 5)  # 25.4 mm by definition
_UNITS = {  # unit code: (base, exact multiplier)
    "mm": ("mm", 1), "cm": ("mm", 10), "m": ("mm", 1000),
    "in": ("mm", _INCH), "ft": ("mm", 12 * _INCH),  # international foot, 304.8 mm
    "mm2": ("mm2", 1), "in2": ("mm2", _INCH ** 2), "m2": ("mm2", 10 ** 6),
    "mm3": ("mm3", 1), "in3": ("mm3", _INCH ** 3), "m3": ("mm3", 10 ** 9),
    "kg": ("kg", 1), "g": ("kg", Fraction(1, 1000)),
    "N": ("N", 1), "MPa": ("MPa", 1),
    "deg": ("deg", 1), "rad": ("deg", 180),  # 1 rad is 180/pi deg; quantity() adds "/pi"
}


def _parse(raw):
    """Return the exact Fraction that raw spells."""
    if type(raw) is not str:
        raise ValueError("raw must be a plain str")
    if len(raw) > MAX_RAW_CHARS:
        raise ValueError(f"raw is longer than {MAX_RAW_CHARS} characters")
    decimal = _DECIMAL.fullmatch(raw)
    if decimal:
        if abs(int(decimal[1] or 0)) > MAX_EXPONENT:
            raise ValueError(f"exponent is outside +/-{MAX_EXPONENT}")
        return Fraction(raw)
    fraction = _FRACTION.fullmatch(raw)
    if not fraction:
        raise ValueError("raw is not a decimal, simple fraction or mixed fraction")
    sign, whole, top, bottom = fraction.groups()
    top, bottom = int(top), int(bottom)
    if bottom == 0:
        raise ValueError("denominator is zero")
    if whole is not None and top >= bottom:
        raise ValueError("fraction part of a mixed fraction must be below 1")
    size = int(whole or 0) + Fraction(top, bottom)
    return -size if sign else size


def _serialize(number):
    """Write a Fraction as a finite decimal if one exists, otherwise as a reduced n/d."""
    rest, twos, fives = number.denominator, 0, 0
    while rest % 2 == 0:
        rest, twos = rest // 2, twos + 1
    while rest % 5 == 0:
        rest, fives = rest // 5, fives + 1
    places = max(twos, fives)  # fewest exact decimal places, so no trailing zeros
    if rest != 1 or places == 0:
        return str(number)  # reduced "n/d", or "n" for an integer
    digits = str(abs(number.numerator) * 10 ** places // number.denominator).zfill(places + 1)
    sign = "-" if number < 0 else ""
    return f"{sign}{digits[:-places]}.{digits[-places:]}"


def quantity(raw, unit):
    """Return the exact canonical record for one lexeme and unit code."""
    if type(unit) is not str or unit not in _UNITS:
        raise ValueError("unknown unit code")
    base, multiplier = _UNITS[unit]
    value = _serialize(_parse(raw) * multiplier)
    if unit == "rad":
        value += "/pi"
    return {"raw": raw, "unit": unit, "base": base, "value": value}


def verify_quantity(obj):
    """Return True if obj is exactly what quantity() gives for its raw and unit."""
    if type(obj) is not dict or any(type(key) is not str for key in obj) or set(obj) != _KEYS:
        raise ValueError("expected a plain dict with exactly raw, unit, base and value")
    if any(type(field) is not str for field in obj.values()):
        raise ValueError("every field must be a plain str")
    if quantity(obj["raw"], obj["unit"]) != obj:
        raise ValueError("base or value does not follow from raw and unit")
    return True
