# cellcensus

Exact terminal cell widths for the Windows console, measured from the console host itself instead of assumed from a Unicode table.

## The problem

Every command line tool that prints a table has to answer one question: how many cells does this string occupy? The standard answer is UAX #11, as implemented by `wcwidth`: look up East_Asian_Width, score combining marks as zero, fold grapheme clusters, add it up.

The Windows console host does not implement that function. It scores a combining mark as a full cell, it does not fold clusters at all, and its East_Asian_Width table is older than the one in your Python. So the padding your program computes and the cell grid the host actually maintains drift apart, and once they do, every column boundary after the offending character lands in the wrong place.

This is not a rare edge case. Measured on this machine, against real locale text that Windows itself ships:

- `wcwidth` scores 3,035 of 287,313 assigned codepoints differently from the host (1.06 percent)
- those codepoints are common enough in real text that 208 of 1,120 non-ASCII strings get the wrong width (18.57 percent)
- which breaks 87 of 280 rendered table rows (31.07 percent)

A 1 percent error rate per codepoint becomes a 31 percent error rate per row, because a row only has to contain one bad character to come out crooked.

## What it does

`cellcensus` treats the console host as the authority and measures it.

The console host keeps the cell grid, so the cursor column after a write is a direct readout of the host's own width function. `oracle.py` creates a detached screen buffer with `CreateConsoleScreenBuffer`, writes a string into it, and reads the cursor back. The buffer is never shown, so the probe works in a redirected or headless process and prints nothing.

`census.py` runs that probe over every assigned codepoint, 287,313 of them, in 87 seconds. The result collapses to a rule with no shipped table at all:

> The host spends two cells on a codepoint whose East_Asian_Width is Wide or Fullwidth, and one cell on everything else. Nothing is ever zero. Width is additive over codepoints, because the host does no grapheme clustering.

That rule reproduces the host on all 287,313 codepoints with exactly 31 exceptions, which the library stores as three ranges:

| Range | Cells | Why |
|---|---|---|
| U+2FFC to U+2FFF | 1 | Ideographic description characters that became Wide in Unicode 15.1. The host's table predates it. |
| U+31EF | 1 | Added in Unicode 15.1, same reason. |
| U+1F1E6 to U+1F1FF | 2 | Regional indicators, which UAX #11 calls Neutral and the host renders double width. |

Everything else comes from `unicodedata`, which Python already ships. `layout.py` then provides `pad`, `clip`, `render_row` and `column_widths` built on that width function, so a table lands where the layout said it would.

## Why this is interesting

Terminal width is normally treated as a property of Unicode. It is not: it is a property of the terminal, and the terminal is sitting right there and will answer if you ask it. Nobody asks, because the obvious way to ask involves printing test characters to the user's screen. A detached screen buffer removes that objection entirely, which makes an exhaustive census cheap: 3,286 probes per second, the whole of Unicode in under two minutes.

What the census finds is more useful than a table. The host's behaviour has a closed form, so the library ships a rule plus 31 exception codepoints rather than a 16 KB width table, and the two Unicode 15.1 ranges in that exception list are a direct measurement of how far the host's Unicode version lags the running interpreter's.

To be precise about the baseline: `wcwidth` is not buggy. It correctly implements UAX #11 with grapheme clustering, which is right for a terminal that clusters. The Windows console host does not cluster, so on this host the correct answer is a different one.

## Architecture

FigJam board: https://www.figma.com/board/eXoVc4ibVPz5lNeU56prMF

The diagram shows the measurement path: the detached screen buffer feeds the oracle, the oracle feeds the exhaustive census, the census reduces to the closed-form rule, and the rule feeds both the layout API and the benchmark, with the oracle also serving as ground truth for every claim the benchmark makes.

```mermaid
graph TD
  A["Detached screen buffer"] --> B["oracle.width(text)"]
  B --> C["census over 287,313 codepoints"]
  C --> D["closed form plus 31 exceptions"]
  D --> E["layout.pad / clip / render_row"]
  B -. "verifies" .-> D
  B -. "verifies" .-> E
```

## Results

![Before vs After](docs/before_after.png)

The metric is the share of items whose width is scored differently from the console host, measured at three grains. Ground truth in every case is the cursor column the host reports after the text is written, so neither side is being graded against a table.

The baseline is `wcwidth` 0.7.0 used the way command line tools use it, falling back to the character count when `wcswidth` returns -1. The comparison is the closed-form rule derived from the census. The corpus is the machine's own NLS data: native language, country, month and day names for all 928 installed locales, which is real text in the scripts those locales actually use.

Per codepoint the gap looks small, 1.06 percent, because most of Unicode is unaffected. The gap grows at each grain because the affected codepoints are combining marks, and combining marks are not exotic: they are how Vietnamese, Bambara, Dioula and dozens of other Latin-script orthographies are written. One mark in one cell is enough to push a whole row off its column, which is why 31.07 percent of rendered rows break. The rule side is zero at every grain by construction and by check: the census is exhaustive, so there is no codepoint left over to be wrong about.

## How to run it

```
pip install -r requirements.txt

python tests/test_cellcensus.py                       # 17 tests, including live host checks
python examples/demo_table.py                         # the failure, side by side
python -m cellcensus.census data/conhost_width.json   # re-run the full census
python bench/run_bench.py                             # regenerate bench/results.json
python bench/make_chart.py                            # regenerate docs/before_after.png
```

The census takes about 90 seconds. Everything else is immediate. All of it requires a Windows console host; on any other platform the oracle raises `ConsoleUnavailable` and the host-dependent tests skip themselves.

Using it in a program:

```python
from cellcensus import width, pad, render_row

width("Bɛ̀nɛ̀")      # 6, which is what the host does
render_row(["Thứ Tư", "mɔ́s"], [12, 12])
```

## Example outputs

`python examples/demo_table.py`, padding six rows of real locale names to three columns of 16 cells each:

```
wcwidth padding (UAX #11)
  intended row width: 54 cells
  |Bɛ̀nɛ̀             | Diɔ̱k lätni       | Kàmɛ̀rûn         |  off by +4
  |Mɔ́ndi            | Mọ́n              | Oladalʉ́         |  off by +3
  |Shɛ́rɛ́            | Tháng Giêng      | Thứ Tư          |  off by +4
  |Wɛ́nɛsɛdɛ         | Wẹ́nẹ́zdè          | dimɔ́di          |  off by +4
  |mukɔ́sú           | mvfò lyɛ̌ʼ        | mɔ́n             |  off by +3
  |mɔ́s              | ndzɔ̀ŋɔ̀nùm        | saŋ tsetsɛ̀ɛ lùm |  off by +4
  rows landing in the wrong column: 6 of 6

cellcensus padding
  intended row width: 54 cells
  |Bɛ̀nɛ̀           | Diɔ̱k lätni      | Kàmɛ̀rûn        |  ok
  |Mɔ́ndi           | Mọ́n             | Oladalʉ́        |  ok
  |Shɛ́rɛ́          | Tháng Giêng     | Thứ Tư         |  ok
  rows landing in the wrong column: 0 of 6
```

Read that block in a browser and the second half will look wrong and the first half right. That is the whole point: this page is rendered by something that folds grapheme clusters, and the console host is not. The "off by" numbers come from the host, not from a table, and on the host the second block is the one that lines up.

`python bench/run_bench.py`:

```
codepoints  wcwidth wrong 3035/287313, rule wrong 0/287313
strings     wcwidth wrong 208/2127 (208/1120 non-ascii), rule wrong 0
table rows  wcwidth misaligned 87/280, rule misaligned 0/280
```

## Scope

Measured on Windows 11 with Python 3.13 (UCD 15.1.0) and `wcwidth` 0.7.0. The authority being measured is the console host that backs the screen buffer, which is what cursor arithmetic after `WriteConsoleW` and anything reading `ReadConsoleOutput` will see. A terminal emulator that renders the host's buffer with its own grapheme clustering can place glyphs differently; `oracle.py` is the tool for checking that, since it reports whatever the host on the current machine actually does.
