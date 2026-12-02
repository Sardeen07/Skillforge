import re

_VALUES = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
           (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
_VALID = re.compile(r"M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})")


def to_roman(n):
    """1 <= n <= 3999 -> Roman numeral string."""
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 3999:
        raise ValueError(f"out of range: {n!r}")
    out = []
    for value, sym in _VALUES:
        while n >= value:
            out.append(sym)
            n -= value
    return "".join(out)


def from_roman(s):
    """Roman numeral string -> int. Raise ValueError for anything that is not a valid numeral."""
    if not isinstance(s, str) or not s or not _VALID.fullmatch(s):
        raise ValueError(f"not a Roman numeral: {s!r}")
    total, i = 0, 0
    for value, sym in _VALUES:
        while s.startswith(sym, i):
            total += value
            i += len(sym)
    return total
