from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from app import previews
from app.engines.base import Engine, Voice


class FakeEngine(Engine):
    id = "fake"
    label = "Fake TTS"
    sample_rate = 24000

    def __init__(self) -> None:
        self.calls: list[tuple[str | None, str, float]] = []

    def probe(self):
        return True, None

    def voices(self):
        return [
            Voice(id="v1", label="Giọng 1"),
            Voice(id="v2", label="Giọng 2"),
        ]

    def synth(self, text: str, voice: str | None, speed: float):
        self.calls.append((voice, text, speed))
        return np.zeros(2400, dtype=np.float32), self.sample_rate


class FakeRegistry:
    def __init__(self, engine: FakeEngine) -> None:
        self.engine = engine

    def describe(self, refresh: bool = False):
        return {
            "engines": [
                {
                    "id": self.engine.id,
                    "label": self.engine.label,
                    "available": True,
                    "voices": [voice.as_dict() for voice in self.engine.voices()],
                }
            ]
        }

    def get(self, engine_id: str) -> FakeEngine:
        if engine_id != self.engine.id:
            raise KeyError(engine_id)
        return self.engine


class PreviewWarmupTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.patch = mock.patch.object(previews, "PREVIEW_DIR", Path(self.tmp.name))
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.engine = FakeEngine()
        self.registry = FakeRegistry(self.engine)

    def test_warm_all_writes_every_voice_once(self) -> None:
        result = previews.warm_all(self.registry)

        self.assertEqual(result["total"], 2)
        self.assertEqual(result["done"], 2)
        self.assertEqual(result["failed"], [])
        self.assertEqual(len(self.engine.calls), 2)
        self.assertEqual(
            sorted(path.name.split("-")[0] for path in Path(self.tmp.name).glob("*.wav")),
            ["fake", "fake"],
        )

        # Second run must only stat the files and never touch the model.
        again = previews.warm_all(self.registry)
        self.assertEqual(again["done"], 2)
        self.assertEqual(len(self.engine.calls), 2)

    def test_resolve_voice_accepts_id_or_label(self) -> None:
        self.assertEqual(previews.resolve_voice(self.engine, "v1"), "v1")
        self.assertEqual(previews.resolve_voice(self.engine, "Giọng 1"), "v1")
        self.assertEqual(previews.resolve_voice(self.engine, "không có"), "không có")
        self.assertIsNone(previews.resolve_voice(self.engine, None))

    def test_status_reports_ready_files(self) -> None:
        before = previews.status(self.registry)
        self.assertEqual((before["total"], before["ready"], before["missing"]), (2, 0, 2))

        previews.warm_all(self.registry)
        after = previews.status(self.registry)
        self.assertEqual((after["total"], after["ready"], after["missing"]), (2, 2, 0))
        self.assertTrue(all(voice["ready"] for voice in after["engines"][0]["voices"]))

    def test_force_regenerates(self) -> None:
        previews.warm_all(self.registry)
        previews.warm_all(self.registry, force=True)
        self.assertEqual(len(self.engine.calls), 4)


if __name__ == "__main__":
    unittest.main()
