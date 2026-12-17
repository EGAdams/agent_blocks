import os
import unittest
from unittest.mock import patch

from dad_pty_demo import CLEAR, format_display


class DisplayMarginTests(unittest.TestCase):
    def test_default_preserves_clear_and_blank_lines(self):
        with patch.dict(os.environ, clear=True):
            self.assertEqual(
                format_display(CLEAR + b"\r\n\r\n$ ls -l\r\ntotal 0\r\n", columns=80),
                CLEAR + b"\r\n" * 4 + b"        $ ls -l\r\n        total 0\r\n",
            )

    def test_eight_columns_preserves_prompt_continuation(self):
        with patch.dict(os.environ, clear=True):
            self.assertEqual(
                format_display(b"pwd\r\n/home/adamsl\r\ndad-pty$ ", columns=80, preceding_columns=9),
                b"pwd\r\n        /home/adamsl\r\n        dad-pty$ ",
            )

    def test_zero_columns_preserves_the_transcript_verbatim(self):
        transcript = CLEAR + b"\r\n\r\ndad-pty$ "
        with patch.dict(os.environ, DAD_TTY_MARGIN="0", DAD_TTY_RIGHT_MARGIN="0", DAD_TTY_TOP_MARGIN="0"):
            self.assertEqual(format_display(transcript, columns=80), transcript)
            self.assertEqual(format_display(b"abcd", columns=3), b"abc\r\nd")

    def test_redraw_fits_after_wrapping_and_reserves_top_rows_every_time(self):
        content = b"x" * 64 + b"tail\nthird\nfourth\n"
        with patch.dict(os.environ, {"DAD_TTY_TOP_MARGIN": "1", "DAD_TTY_BOTTOM_MARGIN": "0"}, clear=True):
            expected = CLEAR + b"\r\n        " + b"x" * 64 + b"\r\n        tail\n        third"
            for _ in range(2):
                self.assertEqual(format_display(CLEAR + content, columns=80, rows=4), expected)
            self.assertEqual(format_display(b"next", columns=80), b"        next")

    def test_two_bottom_rows_are_reserved_after_wrapping(self):
        with patch.dict(os.environ, clear=True):
            content = b"x" * 64 + b"tail\nthird\nfourth"
            expected = CLEAR + b"\r\n" * 2 + b"        " + b"x" * 64 + b"\r\n        tail"
            self.assertEqual(format_display(CLEAR + content, columns=80, rows=6), expected)

    def test_invalid_bottom_margin_is_rejected(self):
        with patch.dict(os.environ, DAD_TTY_BOTTOM_MARGIN="-1"):
            with self.assertRaisesRegex(ValueError, "DAD_TTY_BOTTOM_MARGIN must be"):
                format_display(CLEAR, columns=80, rows=30)

    def test_top_margin_leaves_room_for_content(self):
        with patch.dict(os.environ, {"DAD_TTY_TOP_MARGIN": "2"}, clear=True):
            with self.assertRaisesRegex(ValueError, "no usable height"):
                format_display(CLEAR, columns=80, rows=2)
        with patch.dict(os.environ, {"DAD_TTY_TOP_MARGIN": "-1"}, clear=True):
            with self.assertRaisesRegex(ValueError, "nonnegative row count"):
                format_display(CLEAR, columns=80)

    def test_invalid_margin_is_rejected(self):
        with patch.dict(os.environ, DAD_TTY_RIGHT_MARGIN="-1"):
            with self.assertRaisesRegex(ValueError, "DAD_TTY_RIGHT_MARGIN must be"):
                format_display(b"dad-pty$ ", columns=80)
        with patch.dict(os.environ, clear=True):
            with self.assertRaisesRegex(ValueError, "no usable width"):
                format_display(b"dad-pty$ ", columns=16)

    def test_default_wraps_a_long_line_at_64_content_columns(self):
        raw = b"x" * 64 + b"tail\r\n"
        with patch.dict(os.environ, clear=True):
            self.assertEqual(
                format_display(raw, columns=80),
                b"        " + b"x" * 64 + b"\r\n        tail\r\n",
            )

    def test_custom_margins_wrap_prompt_continuation(self):
        with patch.dict(os.environ, DAD_TTY_MARGIN="2", DAD_TTY_RIGHT_MARGIN="3"):
            self.assertEqual(
                format_display(b"abcdef", columns=10, preceding_columns=2),
                b"abc\r\n  def",
            )

    def test_color_wide_characters_and_cursor_controls(self):
        raw = "\x1b[31mA界e\u0301\x1b[0m\x1b[2J\x1b]0;hidden\x07f".encode()
        with patch.dict(os.environ, DAD_TTY_MARGIN="1", DAD_TTY_RIGHT_MARGIN="1"):
            self.assertEqual(
                format_display(raw, columns=6),
                "\x1b[31m A界e\u0301\x1b[0m\r\n f".encode(),
            )
