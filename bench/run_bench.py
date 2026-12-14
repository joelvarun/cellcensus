"""Measure what a wcwidth-based CLI gets wrong on the Windows console.

Three questions are answered against the live console host, in order of
how much a user would notice:

1. Per codepoint, how many of the assigned codepoints does each width
   function score the way the host actually scores them?
2. Per string, over real multilingual text from the machine's own locale
   data, how many strings get the wrong width?
3. Per table row, how many rows end up with a column boundary in the
   wrong place, which is the visible failure.

Writes bench/results.json for make_chart.py.
"""

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from wcwidth import wcswidth, wcwidth as wcwidth_char

from cellcensus import corpus, layout, rule
from cellcensus.census import assigned_codepoints
from cellcensus.oracle import ConsoleOracle

HERE = os.path.dirname(os.path.abspath(__file__))
SEPARATOR = " | "


def baseline_width(text):
    """Width as a wcwidth-based CLI computes it.

    wcswidth returns -1 for text it declines to measure; real tools fall
    back to the character count there, so the baseline does the same.
    """
    w = wcswidth(text)
    return len(text) if w < 0 else w


def baseline_pad(text, columns):
    """Pad to `columns` using the baseline's idea of width."""
    return text + " " * max(columns - baseline_width(text), 0)


def measure_codepoints(oracle):
    """Agreement per codepoint over every assigned codepoint."""
    cps = assigned_codepoints()
    started = time.perf_counter()
    truth = {cp: oracle.width(chr(cp)) for cp in cps}
    elapsed = time.perf_counter() - started

    wc_wrong = rule_wrong = 0
    for cp, actual in truth.items():
        ch = chr(cp)
        w = wcwidth_char(ch)
        if (len(ch) if w < 0 else w) != actual:
            wc_wrong += 1
        if rule.char_width(ch) != actual:
            rule_wrong += 1
    return {
        "total": len(cps),
        "probe_seconds": round(elapsed, 2),
        "probes_per_second": int(len(cps) / elapsed),
        "wcwidth_wrong": wc_wrong,
        "rule_wrong": rule_wrong,
    }


def measure_strings(oracle, strings):
    """Agreement per string over real multilingual text."""
    ascii_only, non_ascii = corpus.split_by_script(strings)
    wc_wrong = rule_wrong = wc_wrong_na = 0
    examples = []
    for s in strings:
        actual = oracle.width(s)
        if baseline_width(s) != actual:
            wc_wrong += 1
            if any(ord(c) >= 128 for c in s):
                wc_wrong_na += 1
                if len(examples) < 12:
                    examples.append({"text": s, "host": actual,
                                     "wcwidth": baseline_width(s)})
        if rule.width(s) != actual:
            rule_wrong += 1
    return {
        "total": len(strings),
        "ascii": len(ascii_only),
        "non_ascii": len(non_ascii),
        "wcwidth_wrong": wc_wrong,
        "wcwidth_wrong_non_ascii": wc_wrong_na,
        "rule_wrong": rule_wrong,
        "examples": examples,
    }


def measure_table(oracle, strings, columns=4, rows=400):
    """Row alignment in a rendered table, checked against the host.

    A row is counted wrong when the host puts its right edge somewhere
    other than where the layout said it would be. That is exactly the
    condition under which the column rules of a table stop lining up.
    """
    cells = [s for s in strings if any(ord(c) >= 128 for c in s)]
    table = []
    for i in range(rows):
        row = cells[i * columns:(i + 1) * columns]
        if len(row) == columns:
            table.append(row)

    gutter = (columns - 1) * len(SEPARATOR)
    wc_bad = rule_bad = 0
    for row in table:
        wc_widths = [max(baseline_width(c) for c in row)] * columns
        rule_widths = [max(rule.width(c) for c in row)] * columns

        wc_row = SEPARATOR.join(baseline_pad(c, w)
                                for c, w in zip(row, wc_widths))
        rule_row = layout.render_row(row, rule_widths, sep=SEPARATOR)

        if oracle.width(wc_row) != sum(wc_widths) + gutter:
            wc_bad += 1
        if oracle.width(rule_row) != sum(rule_widths) + gutter:
            rule_bad += 1
    return {
        "rows": len(table),
        "columns": columns,
        "wcwidth_misaligned": wc_bad,
        "rule_misaligned": rule_bad,
    }


def main():
    strings = corpus.native_strings()
    locales = len(corpus.installed_locales())
    # Wide enough that a rendered table row never wraps during probing.
    with ConsoleOracle(1024) as oracle:
        print("probing every assigned codepoint against the console host...")
        cp_result = measure_codepoints(oracle)
        print("  %(total)d codepoints in %(probe_seconds)ss" % cp_result)

        print("measuring %d locale strings..." % len(strings))
        str_result = measure_strings(oracle, strings)

        print("rendering tables...")
        table_result = measure_table(oracle, strings)

    results = {"codepoints": cp_result, "strings": str_result,
               "table": table_result, "locales": locales}
    out = os.path.join(HERE, "results.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2, ensure_ascii=False)

    print()
    print("codepoints  wcwidth wrong %d/%d, rule wrong %d/%d"
          % (cp_result["wcwidth_wrong"], cp_result["total"],
             cp_result["rule_wrong"], cp_result["total"]))
    print("strings     wcwidth wrong %d/%d (%d/%d non-ascii), rule wrong %d"
          % (str_result["wcwidth_wrong"], str_result["total"],
             str_result["wcwidth_wrong_non_ascii"], str_result["non_ascii"],
             str_result["rule_wrong"]))
    print("table rows  wcwidth misaligned %d/%d, rule misaligned %d/%d"
          % (table_result["wcwidth_misaligned"], table_result["rows"],
             table_result["rule_misaligned"], table_result["rows"]))
    print("wrote", out)


if __name__ == "__main__":
    main()
