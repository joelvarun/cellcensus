"""Render the same table twice and ask the console which one lines up.

The left column of each block is the text, the right columns are padded
to a fixed cell count. Under wcwidth the padding is computed from UAX #11
and the row ends in the wrong place; under cellcensus it ends where the
layout said it would.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# This demo prints text from scripts the default Windows code page cannot
# represent, so the stream is switched to UTF-8 before anything is written.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from wcwidth import wcswidth

from cellcensus import corpus, layout, rule
from cellcensus.oracle import ConsoleOracle

SEPARATOR = " | "
COLUMNS = 3
WIDTH = 16


def baseline_width(text):
    w = wcswidth(text)
    return len(text) if w < 0 else w


def baseline_pad(text, columns):
    return text + " " * max(columns - baseline_width(text), 0)


def pick_rows(strings, wanted=6):
    """Rows whose cells contain text the two width functions disagree on."""
    disputed = [s for s in strings
                if baseline_width(s) != rule.width(s) and len(s) <= WIDTH]
    rows = []
    for i in range(0, len(disputed) - COLUMNS, COLUMNS):
        rows.append(disputed[i:i + COLUMNS])
        if len(rows) == wanted:
            break
    return rows


def show(title, rows, pad_fn, oracle):
    intended = COLUMNS * WIDTH + (COLUMNS - 1) * len(SEPARATOR)
    print(title)
    print("  intended row width: %d cells" % intended)
    wrong = 0
    for row in rows:
        line = SEPARATOR.join(pad_fn(c, WIDTH) for c in row)
        actual = oracle.width(line)
        flag = "ok" if actual == intended else "off by %+d" % (actual - intended)
        if actual != intended:
            wrong += 1
        print("  |%s|  %s" % (line, flag))
    print("  rows landing in the wrong column: %d of %d" % (wrong, len(rows)))
    print()
    return wrong


def main():
    strings = corpus.native_strings()
    rows = pick_rows(strings)
    if not rows:
        print("no disputed strings on this machine")
        return

    with ConsoleOracle(1024) as oracle:
        a = show("wcwidth padding (UAX #11)", rows, baseline_pad, oracle)
        b = show("cellcensus padding", rows, layout.pad, oracle)

    print("The text is identical in both blocks. Only the padding differs.")
    print("wcwidth misplaced %d of %d rows; cellcensus misplaced %d."
          % (a, len(rows), b))


if __name__ == "__main__":
    main()
