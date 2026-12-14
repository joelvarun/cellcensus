"""Column layout that lands where the console host puts it.

Every function here measures with `rule.width`, so padding and clipping
agree with the host's cell grid instead of with UAX #11.
"""

from .rule import char_width, width


def clip(text, columns, marker="..."):
    """Shorten `text` to at most `columns` cells without splitting a cell.

    A wide character is never half written: if it would straddle the limit
    it is dropped, and the freed cell is left to the caller's padding
    rather than being filled with half a character. When `marker` is given
    and the text does not fit, the result ends with the marker and still
    fits in `columns`.
    """
    if columns < 0:
        raise ValueError("columns must not be negative")
    if width(text) <= columns:
        return text
    budget = columns - width(marker) if marker else columns
    if budget < 0:
        return ""
    out = []
    used = 0
    for ch in text:
        w = char_width(ch)
        if used + w > budget:
            break
        out.append(ch)
        used += w
    return "".join(out) + (marker if marker else "")


def pad(text, columns, align="left", fill=" "):
    """Pad `text` to exactly `columns` cells, clipping it if it overflows."""
    if char_width(fill) != 1:
        raise ValueError("fill character must be one cell wide")
    text = clip(text, columns)
    short = columns - width(text)
    if align == "left":
        return text + fill * short
    if align == "right":
        return fill * short + text
    if align == "center":
        left = short // 2
        return fill * left + text + fill * (short - left)
    raise ValueError("align must be left, right or center")


def render_row(cells, columns, aligns=None, sep=" | "):
    """Lay out one table row across fixed column widths."""
    aligns = aligns or ["left"] * len(cells)
    return sep.join(pad(c, w, a) for c, w, a in zip(cells, columns, aligns))


def column_widths(rows, minimum=1):
    """Widest cell per column, in cells."""
    n = max(len(r) for r in rows)
    return [max([minimum] + [width(r[i]) for r in rows if i < len(r)])
            for i in range(n)]
