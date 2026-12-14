"""Tests for the width rule, the layout helpers and the oracle.

The interesting tests compare against the live console host, so they are
skipped automatically on a machine where no console host is reachable.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cellcensus import layout, rule
from cellcensus.oracle import ConsoleOracle, ConsoleUnavailable


def _oracle():
    try:
        return ConsoleOracle(1024)
    except ConsoleUnavailable:
        return None


class TestRule(unittest.TestCase):
    def test_ascii_is_one_cell_each(self):
        self.assertEqual(rule.width("hello"), 5)

    def test_wide_is_two_cells(self):
        self.assertEqual(rule.char_width("一"), 2)
        self.assertEqual(rule.char_width("Ａ"), 2)

    def test_combining_mark_is_not_free(self):
        # UAX #11 scores a combining mark as zero cells. The host does not.
        self.assertEqual(rule.width("é"), 2)

    def test_regional_indicator_is_wide_despite_neutral_property(self):
        self.assertEqual(rule.char_width("\U0001f1fa"), 2)

    def test_exception_block_overrides_east_asian_width(self):
        self.assertEqual(rule.char_width("⿼"), 1)

    def test_astral_is_one_codepoint_not_two_units(self):
        self.assertEqual(rule.char_width("\U00010400"), 1)

    def test_control_characters_are_rejected(self):
        with self.assertRaises(ValueError):
            rule.width("a\tb")


class TestLayout(unittest.TestCase):
    def test_pad_reaches_exact_cell_count(self):
        self.assertEqual(rule.width(layout.pad("一x", 10)), 10)

    def test_clip_never_splits_a_wide_character(self):
        # Three wide characters cannot half-fill a 5 cell budget.
        self.assertEqual(layout.clip("一一一", 5, marker=""),
                         "一一")

    def test_clip_leaves_room_for_the_marker(self):
        out = layout.clip("abcdefghij", 6)
        self.assertEqual(rule.width(out), 6)
        self.assertTrue(out.endswith("..."))

    def test_short_text_is_returned_unchanged(self):
        self.assertEqual(layout.clip("abc", 10), "abc")

    def test_wide_fill_is_rejected(self):
        with self.assertRaises(ValueError):
            layout.pad("a", 4, fill="一")

    def test_column_widths_uses_cells_not_characters(self):
        self.assertEqual(layout.column_widths([["一"], ["ab"]]), [2])


class TestAgainstHost(unittest.TestCase):
    """The claims that only the console host can settle."""

    @classmethod
    def setUpClass(cls):
        cls.oracle = _oracle()
        if cls.oracle is None:
            raise unittest.SkipTest("no console host available")

    @classmethod
    def tearDownClass(cls):
        if cls.oracle is not None:
            cls.oracle.close()

    def test_rule_matches_host_on_a_sample_of_codepoints(self):
        # DEL and the C1 block are cursor control, not text with a width.
        sample = (list(range(0x20, 0x7F)) + list(range(0xA0, 0x500))
                  + list(range(0x4E00, 0x4F00)))
        self.assertEqual(rule.verify_codepoints(self.oracle, sample), [])

    def test_width_is_additive_over_codepoints(self):
        mixed = ["é", "a‍b", "\U0001f1fa\U0001f1f8",
                 "가", "กิ", "A一́"]
        self.assertEqual(rule.verify_strings(self.oracle, mixed), [])

    def test_padded_rows_land_where_layout_said(self):
        row = layout.render_row(["éx", "一", "ab"], [8, 8, 8])
        self.assertEqual(self.oracle.width(row), 24 + 2 * len(" | "))

    def test_cells_readback_length_matches_width(self):
        self.assertEqual(len(self.oracle.cells("一ab")), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
