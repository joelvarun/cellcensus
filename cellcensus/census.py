"""Exhaustive census: probe every assigned codepoint against the console.

The result is the host's complete width function, stored as sorted
interval runs so that the exceptions stay visible instead of being
flattened into a bitmap.
"""

import json
import sys
import unicodedata

from .oracle import ConsoleOracle

#: Codepoints the console treats as cursor control rather than as text.
EXCLUDED = frozenset(list(range(0x00, 0x20)) + [0x7F])


def assigned_codepoints():
    """Every codepoint with a Unicode general category other than Cn.

    Surrogates (Cs) are excluded: they cannot appear alone in a Python str
    and WriteConsoleW would reject the lone unit.
    """
    out = []
    for cp in range(0x110000):
        if cp in EXCLUDED or 0xD800 <= cp <= 0xDFFF:
            continue
        if unicodedata.category(chr(cp)) == "Cn":
            continue
        out.append(cp)
    return out


def run_census(progress=None):
    """Probe every assigned codepoint. Returns {codepoint: cells}."""
    cps = assigned_codepoints()
    widths = {}
    with ConsoleOracle() as oracle:
        for i, cp in enumerate(cps):
            widths[cp] = oracle.width(chr(cp))
            if progress and i % 20000 == 0:
                progress(i, len(cps))
    return widths


def to_runs(widths):
    """Collapse {codepoint: cells} into [start, end, cells] runs."""
    runs = []
    for cp in sorted(widths):
        w = widths[cp]
        if runs and runs[-1][2] == w and runs[-1][1] == cp - 1:
            runs[-1][1] = cp
        else:
            runs.append([cp, cp, w])
    return runs


def save(widths, path):
    runs = to_runs(widths)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"unicode_version": unicodedata.unidata_version,
                   "codepoints": len(widths), "runs": runs}, fh)
    return runs


def load(path):
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    widths = {}
    for start, end, w in doc["runs"]:
        for cp in range(start, end + 1):
            widths[cp] = w
    return widths, doc


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "data/conhost_width.json"

    def tick(i, n):
        print("  probed %d/%d" % (i, n), flush=True)

    widths = run_census(progress=tick)
    runs = save(widths, out)
    print("%d assigned codepoints -> %d runs -> %s" % (len(widths), len(runs), out))
