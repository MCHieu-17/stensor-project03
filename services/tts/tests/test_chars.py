from __future__ import annotations

import unittest

from app.chars import expand_to_chars, proportional_times, word_spans


class CharAlignmentTest(unittest.TestCase):
    def test_spans_match_tokens(self) -> None:
        text = "Hôm nay team mình demo feature mới."
        spans = word_spans(text)
        self.assertEqual(len(spans), 7)
        self.assertEqual(text[spans[0][0] : spans[0][1]], "Hôm")
        self.assertEqual(text[spans[-1][0] : spans[-1][1]], "mới.")

    def test_expand_keeps_exact_length(self) -> None:
        text = "Xin chào, đây là VieNeu và ZeroTTS."
        times = proportional_times(text, 3.5)
        characters, starts, ends = expand_to_chars(text, times, 3.5)
        self.assertEqual("".join(characters), text)
        self.assertEqual(len(characters), len(text))
        self.assertEqual(len(starts), len(text))
        self.assertEqual(len(ends), len(text))
        self.assertTrue(all(end >= start for start, end in zip(starts, ends)))
        self.assertGreater(ends[0], starts[0])

    def test_word_boundaries_carry_word_times(self) -> None:
        text = "deploy lên AWS"
        spans = word_spans(text)
        times = [(0.0, 1.0), (1.0, 1.6), (1.6, 2.2)]
        characters, starts, ends = expand_to_chars(text, times, 2.3)
        self.assertEqual("".join(characters), text)
        self.assertAlmostEqual(starts[spans[0][0]], 0.0, places=3)
        self.assertAlmostEqual(ends[spans[0][1] - 1], 1.0, places=3)
        self.assertAlmostEqual(starts[spans[1][0]], 1.0, places=3)
        self.assertAlmostEqual(starts[spans[2][0]], 1.6, places=3)

    def test_missing_alignment_falls_back_to_proportional(self) -> None:
        text = "một hai ba bốn"
        characters, starts, ends = expand_to_chars(text, [(0.0, 0.1)], 2.0)
        self.assertEqual("".join(characters), text)
        self.assertGreater(ends[-1], 1.5)

    def test_empty_text(self) -> None:
        characters, starts, ends = expand_to_chars("", [], 1.0)
        self.assertEqual(characters, [])
        self.assertEqual(starts, [])
        self.assertEqual(ends, [])


if __name__ == "__main__":
    unittest.main()
