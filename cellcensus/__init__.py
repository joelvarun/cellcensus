"""Exact terminal cell widths, measured from the Windows console host."""

from .layout import clip, column_widths, pad, render_row
from .oracle import ConsoleOracle, ConsoleUnavailable
from .rule import char_width, verify_codepoints, verify_strings, width

__all__ = [
    "ConsoleOracle", "ConsoleUnavailable",
    "char_width", "width", "verify_codepoints", "verify_strings",
    "clip", "pad", "render_row", "column_widths",
]
__version__ = "1.0.0"
