"""Independent BOM check: authoritative parts vs native table rows vs balloon hits.

verify() returns line, occurrence and balloon counts or raises ValueError(label). Labels are
fixed and never echo input; text must match code point for code point, unnormalized."""
import re
import unicodedata

KEYS = {'item', 'number', 'name', 'material', 'bodies'}
COLUMNS = ('row_item', 'row_number', 'row_name', 'row_quantity', 'row_material')
LIMIT = 2 ** 63 - 1  # keeps str(int) clear of Python's own digit-limit ValueError
CANONICAL = re.compile(r'[1-9][0-9]{0,18}')  # ASCII digits; no sign, padding or decimals
# Text a CAD table or its spreadsheet export could evaluate instead of showing literally:
# MText escapes, %% codes, %<...>% fields, ^ controls, <...> symbols, $PRP and quoted
# "name@file" links, leading formula signs (dash-only entries pass), U+FFFC and U+FFFD.
FIELD = re.compile(r'[\\{}<>^\ufffc\ufffd]|%%|\$PRP|"[^"]*@'
                   r'|\A(?:[=+@\uff1d\uff0b\uff20]|[-\uff0d]+[^-\uff0d])', re.IGNORECASE)


def _need(ok, label):
    if not ok:
        raise ValueError(label)


def _whole(value, top, label):
    _need(type(value) is int and 1 <= value <= top, label)  # exact type bars bool and float


def _text(value, label, optional=False):
    _need(type(value) is str, label + '_type')
    _need(value or optional, label + '_missing')
    kinds = {unicodedata.category(char) for char in value}
    _need(not any(kind[0] == 'C' or kind in ('Zl', 'Zp') for kind in kinds), label + '_control')
    _need(value == value.strip(), label + '_padding')
    _need(not FIELD.search(value), label + '_field')


def _check_parts(parts, body_count):
    _whole(body_count, LIMIT, 'body_count')
    _need(type(parts) is list and parts, 'parts_list')
    items, numbers, owner = set(), set(), {}
    for part in parts:
        _need(type(part) is dict and part.keys() == KEYS, 'part_fields')
        item, number, bodies = part['item'], part['number'], part['bodies']
        _whole(item, LIMIT, 'part_item')
        _need(item not in items, 'part_item_duplicate')
        items.add(item)
        _text(number, 'part_number')
        # One standard code reused for several sizes is a duplicate too: put the size in number.
        _need(number not in numbers, 'part_number_duplicate')
        numbers.add(number)
        _text(part['name'], 'part_name')
        _text(part['material'], 'part_material', optional=True)
        _need(type(bodies) is list and bodies, 'part_bodies')
        for body in bodies:
            _whole(body, body_count, 'body_invalid')
            _need(body not in owner, 'body_duplicate')
            owner[body] = str(item)
    _need(len(owner) == body_count, 'body_coverage')  # distinct and in range, so a partition
    return owner


def _check_rows(parts, rows):
    _need(type(rows) is list, 'rows_list')
    expected = [[str(p['item']), p['number'], p['name'], str(len(p['bodies'])), p['material']]
                for p in sorted(parts, key=lambda p: p['item'])]
    for row in rows:
        _need(type(row) is list and len(row) == 5, 'row_shape')
        _need(all(type(cell) is str for cell in row), 'row_type')
        _need(CANONICAL.fullmatch(row[0]), 'row_item_text')
        _need(CANONICAL.fullmatch(row[3]), 'row_quantity_text')
    found, wanted = [row[0] for row in rows], [line[0] for line in expected]
    _need(len(set(found)) == len(found), 'row_item_duplicate')
    _need(set(found) <= set(wanted), 'row_item_unknown')
    _need(len(found) == len(wanted), 'row_missing')
    _need(found == wanted, 'row_order')
    for row, line in zip(rows, expected):
        for cell, want, label in zip(row, line, COLUMNS):
            _text(cell, label, optional=label == 'row_material')
            _need(cell == want, label + '_mismatch')


def _check_balloons(balloons, owner):
    _need(type(balloons) is list, 'balloons_list')
    known, hit = set(owner.values()), set()
    for balloon in balloons:
        _need(type(balloon) is tuple and len(balloon) == 2, 'balloon_shape')
        text, body = balloon
        _need(type(text) is str and CANONICAL.fullmatch(text), 'balloon_item_text')
        _need(text in known, 'balloon_item_unknown')
        _whole(body, len(owner), 'balloon_occurrence')
        _need(body not in hit, 'balloon_duplicate')
        _need(text == owner[body], 'balloon_leader')
        hit.add(body)
    _need(len(hit) == len(owner), 'balloon_missing')


def verify(parts, rows, balloons, body_count):
    owner = _check_parts(parts, body_count)
    _check_rows(parts, rows)
    _check_balloons(balloons, owner)
    return {'lines': len(rows), 'occurrences': len(owner), 'balloons': len(balloons)}
