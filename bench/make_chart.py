"""Render docs/before_after.png from bench/results.json.

One axis, one unit: the share of items each width function scores
differently from the console host. The three groups are the same question
asked at three grains, so a reader can see a small per-codepoint error
rate turn into a large share of broken table rows.
"""

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

SURFACE = "#fcfcfb"
TEXT_PRIMARY = "#0b0b0b"
TEXT_SECONDARY = "#52514e"
GRID = "#dcdbd6"
BASELINE_COLOR = "#2a78d6"
RULE_COLOR = "#eb6834"


def load_results():
    with open(os.path.join(HERE, "results.json"), encoding="utf-8") as fh:
        return json.load(fh)


def build_groups(r):
    """Three grains of the same comparison, each as a percentage."""
    cp, st, tb = r["codepoints"], r["strings"], r["table"]
    return [
        ("Codepoints\n%s assigned" % format(cp["total"], ","),
         cp["wcwidth_wrong"], cp["rule_wrong"], cp["total"]),
        ("Locale strings\n%s non-ASCII" % format(st["non_ascii"], ","),
         st["wcwidth_wrong_non_ascii"], st["rule_wrong"], st["non_ascii"]),
        ("Table rows\n%s rendered" % format(tb["rows"], ","),
         tb["wcwidth_misaligned"], tb["rule_misaligned"], tb["rows"]),
    ]


def main():
    results = load_results()
    groups = build_groups(results)

    labels = [g[0] for g in groups]
    baseline_pct = [100.0 * g[1] / g[3] for g in groups]
    rule_pct = [100.0 * g[2] / g[3] for g in groups]

    fig, ax = plt.subplots(figsize=(9.6, 5.4), dpi=170)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)

    x = range(len(groups))
    bar_w = 0.34
    gap = 0.012  # keeps a surface gap between the two bars of a group
    left = [i - bar_w / 2 - gap for i in x]
    right = [i + bar_w / 2 + gap for i in x]

    ax.bar(left, baseline_pct, bar_w, color=BASELINE_COLOR,
           label="wcwidth (UAX #11)", zorder=3)
    ax.bar(right, rule_pct, bar_w, color=RULE_COLOR,
           label="cellcensus rule", zorder=3)

    # With six marks, every one is labelled, because the three that matter
    # most are zero and would otherwise be invisible.
    for xi, pct, group in zip(left, baseline_pct, groups):
        ax.annotate("%.2f%%\n%s of %s"
                    % (pct, format(group[1], ","), format(group[3], ",")),
                    (xi, pct), textcoords="offset points", xytext=(0, 7),
                    ha="center", fontsize=9, color=TEXT_PRIMARY, zorder=4)
    for xi, pct, group in zip(right, rule_pct, groups):
        ax.annotate("0%%\n0 of %s" % format(group[3], ","), (xi, pct),
                    textcoords="offset points", xytext=(0, 7), ha="center",
                    fontsize=9, color=TEXT_PRIMARY, zorder=4)
        # A zero-height bar draws nothing; mark the baseline so the reader
        # sees a measured zero rather than a missing bar.
        ax.plot([xi - bar_w / 2, xi + bar_w / 2], [0, 0], color=RULE_COLOR,
                linewidth=2.4, solid_capstyle="butt", zorder=4)

    ax.set_ylabel("Scored differently from the console host",
                  fontsize=10, color=TEXT_SECONDARY)
    ax.set_title("Terminal width on the Windows console host: "
                 "measured, not assumed",
                 fontsize=13, color=TEXT_PRIMARY, pad=16, loc="left")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=10, color=TEXT_PRIMARY)
    ax.set_ylim(0, max(baseline_pct) * 1.34)
    ax.yaxis.set_major_formatter(PercentFormatter())
    ax.tick_params(axis="y", colors=TEXT_SECONDARY, labelsize=9)
    ax.tick_params(axis="x", length=0)

    ax.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)

    legend = ax.legend(frameon=False, fontsize=10, loc="upper left", ncol=2)
    for text in legend.get_texts():
        text.set_color(TEXT_PRIMARY)

    fig.text(0.013, 0.015,
             "Ground truth is the cursor position the console host reports "
             "after writing the text. Lower is better.",
             fontsize=8.5, color=TEXT_SECONDARY)

    fig.tight_layout(rect=(0, 0.03, 1, 1))
    out_dir = os.path.join(ROOT, "docs")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "before_after.png")
    fig.savefig(out, facecolor=SURFACE)
    print("wrote", out)
    for label, pct_a, pct_b in zip(labels, baseline_pct, rule_pct):
        print("  %-30s wcwidth %6.2f%%  rule %.2f%%"
              % (label.replace("\n", " "), pct_a, pct_b))


if __name__ == "__main__":
    main()
