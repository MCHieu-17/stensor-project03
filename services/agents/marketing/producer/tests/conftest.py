import json
from pathlib import Path

import httpx
import pytest
from marketing_producer.deps import Deps, build_deps
from marketing_producer.settings import ProducerSettings
from stensor_agent_kit import LLMClient, Storage, ToolClient
from stensor_contracts.marketing import VoiceSnapshot
from stensor_contracts.marketing.format import default_format_profile
from stensor_contracts.marketing.video import PlanVariant

NARRATION = (
    "Đây là một câu giải thích ngắn gọn về công nghệ. Nó cho thấy cách hệ thống học từ dữ liệu, "
    "đưa ra dự đoán trong thực tế hằng ngày."
)


def make_variant(**over) -> PlanVariant:
    data = {
        "angle": "Giải thích cơ chế bằng ví dụ đời thường.",
        "title": "Hiểu nhanh trong hai phút",
        "hook": "Bạn có bao giờ tự hỏi công nghệ này hoạt động thế nào?",
        "captions": [
            {
                "platform": p,
                "caption": "Công nghệ này đơn giản hơn bạn tưởng. Xem hết để hiểu cơ chế và giới hạn.",
                "hashtags": ["ai", "congnghe", "stensor"],
            }
            for p in ("tiktok", "reels", "shorts")
        ],
        "whyItWorks": "Hook bằng câu hỏi và lời hứa giải thích rõ ràng.",
        "estDurationSec": 100,
        "outline": [
            {"label": f"CHƯƠNG {i + 1}", "narration": NARRATION, "visualIdea": "Card minh hoạ."}
            for i in range(8)
        ],
    }
    data.update(over)
    return PlanVariant.model_validate(data)


class FakeTools:
    """Renderer + TTS double speaking the task contract; 'works' by writing small files to storage."""

    def __init__(self, storage: Storage):
        self.storage, self.tasks, self.calls = storage, {}, []
        self.fail: dict[str, dict] = {}
        self.transcript: dict = {"text": "", "words": []}
        self.overflow: dict[int, list[dict]] = {}  # chapter number → what the renderer reports as overflowing
        self.tokens: set[str | None] = set()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.tokens.add(request.headers.get("Authorization"))
        if request.method == "POST" and path == "/v1/tasks":
            env = json.loads(request.content)
            cap, inp = env["capability"], env["input"]
            self.calls.append((cap, inp))
            if cap in self.fail:
                state = {"status": "failed", "error": self.fail[cap]}
            else:
                state = {"status": "succeeded", "progress": 1, "output": self._run(cap, inp)}
            self.tasks[env["task_id"]] = state
            return httpx.Response(202, json={"status": "queued"})
        if path.endswith("/cancel"):
            return httpx.Response(200, json={})
        return httpx.Response(200, json=self.tasks[path.rsplit("/", 1)[1]])

    def _run(self, cap: str, inp: dict) -> dict:
        if cap == "tools.render.video":
            self.storage.path(inp["output_file"], create_parent=True).write_bytes(b"mp4")
            return {"file": inp["output_file"], "duration_sec": 1, "frames": 30}
        if cap == "tools.render.still":
            self.storage.path(inp["output_file"], create_parent=True).write_bytes(b"jpg")
            if inp.get("measure"):
                chapter = int(inp["output_file"].rsplit("-probe-", 1)[1].split("-")[0].split(".")[0])
                if inp.get("scale", 1) < 1:
                    self.storage.path(inp["output_file"], create_parent=True).write_bytes(b"\xff\xd8jpg")
                return {"file": inp["output_file"], "overflow": self.overflow.get(chapter, [])}
            return {"file": inp["output_file"]}
        if cap == "tools.media.inspect":
            for i in (1, 2):
                self.storage.path(f"{inp['frames_dir']}/{i}.jpg", create_parent=True).write_bytes(b"jpg")
            self.storage.path(f"{inp['frames_dir']}/motion-1.jpg", create_parent=True).write_bytes(b"jpg")
            if inp.get("audio_file"):
                self.storage.path(inp["audio_file"], create_parent=True).write_bytes(b"wav")
            return {
                "tech": {"duration_sec": 100, "width": 1080, "height": 1920, "fps": 30,
                         "video_codec": "h264", "audio_codec": "aac", "bitrate": 2_000_000,
                         "size_bytes": 25_000_000},
                "frames": [{"at_sec": 10, "file": f"{inp['frames_dir']}/1.jpg"},
                           {"at_sec": 20, "file": f"{inp['frames_dir']}/2.jpg"}],
                "palette": ["#10203a", "#f55b2d"],
                "scene_cuts": [],
                "motion": {"moving_share": 0.42, "static_share": 0.58, "longest_static_sec": 4.5,
                           "static_long_sec": 9.0, "shot_changes": 6, "events_rate": 3.2,
                           "energy": [0.01, 0.2], "peaks": [12.5, 40.0]},
                "motion_strips": [{"at_sec": 12.5, "span_sec": 0.9, "file": f"{inp['frames_dir']}/motion-1.jpg"}],
                "audio_file": inp.get("audio_file"),
                "warnings": [],
            }  # fmt: skip
        if cap == "tools.tts.synthesize":
            from marketing_producer.voice.silence import silent_wav

            self.storage.path(inp["output_file"], create_parent=True).write_bytes(silent_wav(1))
            text = inp["align_text"]
            return {
                "file": inp["output_file"], "engine": inp["engine"], "voice": inp["voice"],
                "sample_rate": 24000, "duration_sec": 1.25,
                "alignment": {"characters": list(text),
                              "character_start_times_seconds": [i * 0.1 for i in range(len(text))],
                              "character_end_times_seconds": [i * 0.1 + 0.08 for i in range(len(text))]},
            }  # fmt: skip
        if cap == "tools.tts.transcribe":
            assert self.storage.path(inp["audio_file"]).is_file()
            return self.transcript
        raise AssertionError(cap)


class Ctx:
    """Stand-in for ``TaskContext``: records progress events, supports cancellation."""

    def __init__(self):
        self.events, self.cancelled = [], False

    async def progress(self, fraction, message=None, *, data=None):
        self.events.append((fraction, message, data))

    def check_cancelled(self):
        from stensor_agent_kit import TaskCancelled

        if self.cancelled:
            raise TaskCancelled

    def steps(self) -> list[str]:
        return [d["step"] for _, _, d in self.events if d and "step" in d]


@pytest.fixture
def storage(tmp_path: Path) -> Storage:
    return Storage(tmp_path)


@pytest.fixture
def tools(storage) -> FakeTools:
    return FakeTools(storage)


@pytest.fixture
def make_deps(storage, tools):
    def factory(*, llm: LLMClient | None = None, http=None, **settings) -> Deps:
        s = ProducerSettings(**{"mock_agents": True, "mock_tts": True, **settings})
        renderer = ToolClient(
            "http://renderer", "renderer-token", poll_interval=0.001, transport=httpx.MockTransport(tools)
        )
        tts = ToolClient(
            "http://tts", "tts-token", poll_interval=0.001, transport=httpx.MockTransport(tools)
        )
        return build_deps(s, storage, llm, renderer, http, tts)

    return factory


@pytest.fixture(scope="session")
def profile():
    return default_format_profile()


@pytest.fixture
def voice() -> VoiceSnapshot:
    return VoiceSnapshot(provider="local", engine="vieneu", voice="binh", speed=1.0)
