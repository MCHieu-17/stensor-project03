from __future__ import annotations

import unittest

import numpy as np

from app import align
from app.chars import expand_to_chars


class AlignWordsTest(unittest.TestCase):
    def setUp(self) -> None:
        self._original = align._transcribe_words
        self.audio = np.zeros(48000 * 3, dtype=np.float32)

    def tearDown(self) -> None:
        align._transcribe_words = self._original

    def test_matches_exact_words(self) -> None:
        text = "Xin chào team, nhớ backup trước khi update."
        align._transcribe_words = lambda *_args, **_kwargs: [
            ("xin", 0.0, 0.2),
            ("chào", 0.2, 0.45),
            ("team", 0.45, 0.7),
            ("nhớ", 0.7, 0.85),
            ("backup", 0.85, 1.2),
            ("trước", 1.2, 1.4),
            ("khi", 1.4, 1.55),
            ("update", 1.55, 1.9),
        ]
        times, info = align.align_words(self.audio, 48000, text)
        self.assertEqual(len(times), 8)
        self.assertEqual(info["coverage"], 1.0)
        self.assertAlmostEqual(times[0][0], 0.0, places=2)
        self.assertAlmostEqual(times[-1][1], 1.9, places=2)
        characters, starts, ends = expand_to_chars(text, times, 3.0)
        self.assertEqual("".join(characters), text)

    def test_interpolates_missing_word(self) -> None:
        text = "team mình demo feature mới"
        align._transcribe_words = lambda *_args, **_kwargs: [
            ("team", 0.0, 0.3),
            ("demo", 0.5, 0.8),
            ("feature", 0.8, 1.2),
            ("mới", 1.2, 1.4),
        ]
        times, info = align.align_words(self.audio, 48000, text)
        self.assertEqual(len(times), 5)
        self.assertLess(info["coverage"], 1.0)
        # "mình" has no ASR match and must be interpolated between 0.3 and 0.5.
        self.assertGreaterEqual(times[1][0], 0.3 - 1e-6)
        self.assertLessEqual(times[1][1], 0.5 + 1e-6)
        for (start, end), (next_start, _next_end) in zip(times, times[1:]):
            self.assertLessEqual(start, end)
            self.assertLessEqual(start, next_start)

    def test_falls_back_when_asr_is_empty(self) -> None:
        text = "một hai ba bốn năm"
        align._transcribe_words = lambda *_args, **_kwargs: []
        times, info = align.align_words(self.audio, 48000, text)
        self.assertEqual(len(times), 5)
        self.assertEqual(info["coverage"], 0.0)
        self.assertGreater(times[-1][1], 2.0)


if __name__ == "__main__":
    unittest.main()
