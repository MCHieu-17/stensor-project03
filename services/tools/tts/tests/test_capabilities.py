"""The Agent Contract surface of the TTS tool: auth, synthesize-to-storage, transcribe-from-storage."""

from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("INTERNAL_TOKEN", "tts-test-token-0123456789abcdef")
os.environ["TTS_PREWARM"] = "off"

import numpy as np  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.audio import wav_bytes  # noqa: E402
from app.engines.base import Engine, EngineError, Voice  # noqa: E402

AUTH = {"Authorization": f"Bearer {os.environ['INTERNAL_TOKEN']}"}


class FakeEngine(Engine):
    id = "fake"
    label = "Fake TTS"
    sample_rate = 24000
    fail = False

    def probe(self):
        return True, None

    def voices(self):
        return [Voice(id="v1", label="Giọng 1")]

    def synth(self, text, voice, speed):
        if self.fail:
            raise EngineError("GPU bận")
        return np.zeros(24000, dtype=np.float32), self.sample_rate


class FakeRegistry:
    def __init__(self):
        self.engine = FakeEngine()

    def get(self, engine_id):
        if engine_id != "fake":
            raise EngineError(f"Engine '{engine_id}' không bật.")
        return self.engine

    def ids(self):
        return ["fake"]

    def describe(self, refresh=False):
        return {"engines": []}


class CapabilitiesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.registry = FakeRegistry()
        patches = [
            mock.patch.object(main, "registry", self.registry),
            mock.patch.object(main.align, "align_words", return_value=([], {"ok": False})),
            mock.patch.object(main.align, "transcribe", return_value={"text": "xin chào", "words": [{"w": "xin"}]}),
            mock.patch.dict(os.environ, {"STORAGE_ROOT": str(self.root)}),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        main.get_settings.cache_clear()
        self.addCleanup(main.get_settings.cache_clear)
        settings = main.get_settings()
        self.client = TestClient(main.agent.build_app(settings=settings, sink=_NoSink()))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.addCleanup(self.tmp.cleanup)

    def run_task(self, capability, data):
        task_id = f"t-{time.monotonic_ns()}"
        res = self.client.post("/v1/tasks", json={"task_id": task_id, "capability": capability, "input": data}, headers=AUTH)
        self.assertEqual(res.status_code, 202, res.text)
        for _ in range(200):
            state = self.client.get(f"/v1/tasks/{task_id}", headers=AUTH).json()
            if state["status"] in {"succeeded", "failed", "cancelled"}:
                return state
            time.sleep(0.01)
        self.fail("task did not finish")

    def test_manifest_lists_both_capabilities(self):
        names = {c["name"] for c in self.client.get("/manifest").json()["capabilities"]}
        self.assertEqual(names, {"tools.tts.synthesize", "tools.tts.transcribe"})

    def test_tasks_require_the_token(self):
        res = self.client.post("/v1/tasks", json={"task_id": "x", "capability": "tools.tts.synthesize", "input": {}})
        self.assertEqual(res.status_code, 401)

    def test_synthesize_writes_the_wav_into_storage(self):
        state = self.run_task("tools.tts.synthesize", {"engine": "fake", "voice": "v1", "text": "Xin chào", "output_file": "cache/tts/k.wav"})
        self.assertEqual(state["status"], "succeeded", state)
        out = state["output"]
        self.assertEqual((out["file"], out["sample_rate"], out["duration_sec"]), ("cache/tts/k.wav", 24000, 1.0))
        self.assertEqual((self.root / "cache/tts/k.wav").read_bytes()[:4], b"RIFF")
        self.assertFalse((self.root / "cache/tts/k.wav.part").exists())

    def test_engine_errors_map_to_retryable_and_permanent_failures(self):
        state = self.run_task("tools.tts.synthesize", {"engine": "nope", "text": "x", "output_file": "a.wav"})
        self.assertEqual((state["error"]["code"], state["error"]["retryable"]), ("engine_unavailable", False))
        self.registry.engine.fail = True
        state = self.run_task("tools.tts.synthesize", {"engine": "fake", "text": "x", "output_file": "a.wav"})
        self.assertEqual((state["error"]["code"], state["error"]["retryable"]), ("synthesis_failed", True))

    def test_synthesize_refuses_paths_outside_storage(self):
        state = self.run_task("tools.tts.synthesize", {"engine": "fake", "text": "x", "output_file": "../escape.wav"})
        self.assertEqual(state["status"], "failed")
        self.assertFalse((self.root.parent / "escape.wav").exists())

    def test_transcribe_reads_a_wav_from_storage(self):
        (self.root / "samples").mkdir()
        (self.root / "samples/a.wav").write_bytes(wav_bytes(np.zeros(1600, dtype=np.float32), 16000))
        state = self.run_task("tools.tts.transcribe", {"audio_file": "samples/a.wav"})
        self.assertEqual(state["status"], "succeeded", state)
        self.assertEqual(state["output"]["text"], "xin chào")
        missing = self.run_task("tools.tts.transcribe", {"audio_file": "samples/none.wav"})
        self.assertEqual(missing["error"]["code"], "not_found")


class _NoSink:
    async def send(self, url, event):
        return None

    async def close(self):
        return None


if __name__ == "__main__":
    unittest.main()
