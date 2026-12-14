"""The closed form of the console host's width function.

The exhaustive census in `census.py` reduces to a rule that needs no
shipped table: the host spends two cells on a codepoint whose
East_Asian_Width is Wide or Fullwidth and one cell on everything else.
Python already carries that property in `unicodedata`, so the only data
this module stores is the list of codepoints where the host and the
stdlib disagree.

Two properties were measured, not assumed:

* Per codepoint, the rule below reproduces all 287,313 assigned
  codepoints the host accepts (see `verify_codepoints`).
* Per string, width is additive over codepoints: the host does no
  grapheme clustering, so no sequence of codepoints is narrower than the
  sum of its parts (see `verify_strings`).

Both differ from UAX #11 as implemented by `wcwidth`, which assigns zero
cells to combining marks and folds grapheme clusters. That is correct for
a terminal that clusters, and wrong for this host.
"""

import unicodedata

#: Codepoints whose measured width disagrees with the stdlib East_Asian_Width
#: property, as [start, end, cells]. The first two entries are Unicode 15.1
#: additions the host's table predates; the third is the regional indicator
#: block, which the host renders two cells wide although UAX #11 calls it
#: Neutral.
EXCEPTIONS = (
    (0x02FFC, 0x02FFF, 1),
    (0x031EF, 0x031EF, 1),
    (0x1F1E6, 0x1F1FF, 2),
)

_EXCEPTION_MAP = {cp: cells
                  for start, end, cells in EXCEPTIONS
                  for cp in range(start, end + 1)}

_WIDE = frozenset("WF")


def char_width(ch):
    """Cells the console host spends on a single character."""
    cp = ord(ch)
    if cp in _EXCEPTION_MAP:
        return _EXCEPTION_MAP[cp]
    return 2 if unicodedata.east_asian_width(ch) in _WIDE else 1


def width(text):
    """Cells the console host spends on `text` written at column 0.

    Control characters are rejected rather than silently scored: they move
    the cursor by rules unrelated to width.
    """
    total = 0
    for ch in text:
        cp = ord(ch)
        if cp < 0x20 or cp == 0x7F:
            raise ValueError("control characters have no cell width: U+%04X" % cp)
        total += char_width(ch)
    return total


def verify_codepoints(oracle, codepoints):
    """Compare the rule against the live host. Returns disagreeing codepoints."""
    return [cp for cp in codepoints if oracle.width(chr(cp)) != char_width(chr(cp))]


def verify_strings(oracle, strings):
    """Compare the rule against the live host over whole strings."""
    return [s for s in strings if oracle.width(s) != width(s)]
