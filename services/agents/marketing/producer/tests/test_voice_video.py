import json

import httpx
import pytest
from marketing_producer.settings import ProducerSettings
from marketing_producer.video.build import build_explainer_props, total_seconds
from marketing_producer.video.srt import build_srt, timecode
from marketing_producer.video.timing import build_word_timings
from marketing_producer.voice.silence import silent_wav
from marketing_producer.voice.tts import Synthesizer, apply_overrides, js_json, parse_overrides
from stensor_agent_kit import AgentTaskError, ToolClient
from stensor_contracts.marketing import Alignment, SceneAudio, VoiceSnapshot

from .conftest import NARRATION, make_variant

# ------------------------------------------------------------------ cache-key compatibility


def synth(storage, http=None, tools=None, **settings) -> Synthesizer:
    tts = None
    if tools is not None:
        tts = ToolClient("http://tts", "tts-token", poll_interval=0.001, transport=httpx.MockTransport(tools))
    return Synthesizer(ProducerSettings(**settings), storage, http, tts)


def test_cache_key_matches_the_typescript_implementation(storage):
    """Hashes produced by Node's crypto + JSON.stringify for the same recipe (keeps old caches valid)."""
    local = VoiceSnapshot(provider="local", engine="vieneu", voice="binh", speed=1.0)
    key = synth(storage).cache_key("Xin chào các bạn.", "Xin chào các bạn.", local)
    assert key == "74da13052e4f7a8d0c7a4b666c3bafb9194afb645094716174c3da45cab7bb83"

    eleven = VoiceSnapshot(provider="elevenlabs", engine="x", voice="ignored", speed=0.9)
    key2 = synth(storage, elevenlabs_voice_id="vid").cache_key("GPU rất mạnh.", "GPU rất mạnh.", eleven)
    assert key2 == "894fce2fbc844b7041c6d6ab706adf9bffcb4e40e713e85a230045b8096757da"


def test_js_json_formats_like_json_stringify():
    assert js_json({"a": 1.0, "b": 0.05, "c": None, "d": "đ"}) == '{"a":1,"b":0.05,"c":null,"d":"đ"}'


def test_overrides_replace_whole_words_case_insensitively():
    pairs = parse_overrides("GPU=gờ pi diu; AI = ây ai;bad;=x")
    assert pairs == [("GPU", "gờ pi diu"), ("AI", "ây ai")]
    assert apply_overrides("Chạy gpu và AIR trên AI.", pairs) == "Chạy gờ pi diu và AIR trên ây ai."


# ------------------------------------------------------------------ synthesizer


async def test_mock_tts_writes_silent_audio_once(storage, voice):
    s = synth(storage, mock_tts=True)
    first = await s.synthesize(text=NARRATION, voice=voice, index=3)
    assert first.index == 3 and first.file.startswith("cache/tts/") and first.duration_sec >= 2.5
    assert storage.path(first.file).read_bytes()[:4] == b"RIFF"
    meta = storage.path("cache/tts", f"{first.cache_key}.json")
    stamp = meta.stat().st_mtime_ns
    again = await s.synthesize(text=NARRATION, voice=voice, index=0)
    assert again.cache_key == first.cache_key and again.index == 0
    assert meta.stat().st_mtime_ns == stamp  # served from cache


async def test_local_tts_stores_audio_alignment_and_caches(storage, voice, tools):
    text = "Xin chào."
    s = synth(storage, tools=tools, tts_overrides="Xin=Sin")
    out = await s.synthesize(text=text, voice=voice, index=0)
    cap, inp = tools.calls[0]
    assert cap == "tools.tts.synthesize"
    assert inp["text"] == "Sin chào." and inp["align_text"] == text  # override only spoken text
    assert inp["output_file"] == f"cache/tts/{out.cache_key}.wav" == out.file
    assert storage.path(out.file).read_bytes()[:4] == b"RIFF"  # written by the tool itself
    assert out.duration_sec == 1.25 and out.alignment and len(out.alignment.starts) == len(text)
    await s.synthesize(text=text, voice=voice, index=1)
    assert len(tools.calls) == 1  # second call served from the cache
    assert tools.tokens == {"Bearer tts-token"}


async def test_local_tts_retries_retryable_failures_then_gives_up(storage, voice, tools, monkeypatch):
    async def no_sleep(_):
        return None

    monkeypatch.setattr("marketing_producer.voice.tts.asyncio.sleep", no_sleep)
    tools.fail["tools.tts.synthesize"] = {"code": "synthesis_failed", "message": "busy", "retryable": True}
    with pytest.raises(AgentTaskError) as err:
        await synth(storage, tools=tools).synthesize(text="Xin chào.", voice=voice, index=0)
    assert len(tools.calls) == 3 and err.value.retryable and err.value.code == "tts_unavailable"


async def test_local_tts_permanent_error_is_not_retried(storage, voice, tools):
    tools.fail["tools.tts.synthesize"] = {"code": "engine_unavailable", "message": "unknown voice"}
    with pytest.raises(AgentTaskError, match="unknown voice") as err:
        await synth(storage, tools=tools).synthesize(text="Xin chào.", voice=voice, index=0)
    assert len(tools.calls) == 1 and not err.value.retryable and err.value.code == "tts_failed"


async def test_elevenlabs_requires_credentials(storage):
    v = VoiceSnapshot(provider="elevenlabs", engine="x", voice="y", speed=1)
    with pytest.raises(AgentTaskError, match="ELEVENLABS_API_KEY"):
        await synth(storage).synthesize(text="Xin chào.", voice=v, index=0)


async def test_cache_survives_a_meta_file_from_another_machine(storage, voice):
    s = synth(storage, mock_tts=True)
    key = s.cache_key("Xin chào.", "Xin chào.", voice)
    storage.path("cache/tts", f"{key}.wav", create_parent=True).write_bytes(silent_wav(1))
    storage.path("cache/tts", f"{key}.json").write_text(
        json.dumps({"cacheKey": key, "file": f"/old/machine/data/{key}.wav", "durationSec": 4.5,
                    "alignment": None, "mocked": False})
    )  # fmt: skip
    out = await s.synthesize(text="Xin chào.", voice=voice, index=0)
    assert out.duration_sec == 4.5 and out.file == f"cache/tts/{key}.wav"


# ------------------------------------------------------------------ timing, props, srt


def test_word_timings_use_alignment_when_it_matches_the_caption():
    caption = "ab cd"
    al = Alignment(characters=list(caption), starts=[0, 0.1, 0.2, 0.5, 0.6], ends=[0.1, 0.2, 0.3, 0.6, 0.7])
    words = build_word_timings(caption, ["cd"], al, 1.0)
    assert [(w.text, w.start, w.end, w.highlight) for w in words] == [
        ("ab", 0.0, 0.2, False),
        ("cd", 0.5, 0.7, True),
    ]


def test_word_timings_fall_back_to_proportional_estimate():
    words = build_word_timings("aa bb", [], Alignment(characters=["x"], starts=[0], ends=[1]), 2.0)
    assert words[0].start == 0 and words[1].char_start == 3 and words[1].end <= 2.2


def audio_for(storage, voice, n=8, seconds=4.0):
    return [
        SceneAudio(index=i, cache_key="k", file=f"cache/tts/{i}.wav", duration_sec=seconds)
        for i in range(n)
    ]


async def test_props_budget_frames_and_keep_paths_relative(storage, voice, profile):
    from marketing_producer.spec.mock import mock_spec

    spec = mock_spec(make_variant())
    props = build_explainer_props(spec, audio_for(storage, voice), profile, bgm_src="bgm/a.mp3")
    first, second = props.chapters[0], props.chapters[1]
    assert first.lead_frames == round(0.35 * 30)
    assert first.duration_in_frames == round((0.35 + 4.0 + 0.6) * 30)
    assert second.start_frame == first.duration_in_frames
    assert first.audio_src == "cache/tts/0.wav" and props.bgm_src == "bgm/a.mp3"
    assert props.format and props.format.palette["periwinkleSoft"].startswith("#")
    assert abs(total_seconds(props) - 8 * 4.95) < 0.5


def test_srt_timecodes_and_cues(profile):
    from marketing_producer.spec.mock import mock_spec

    spec = mock_spec(make_variant())
    audio = [SceneAudio(index=i, cache_key="k", file="f", duration_sec=5) for i in range(8)]
    srt = build_srt(build_explainer_props(spec, audio, profile).chapters)
    first = srt.split("\n\n")[0].splitlines()
    assert first[0] == "1" and " --> " in first[1] and first[1].startswith("00:00:00,")
    assert timecode(59.9996) == "00:01:00,000" and timecode(3661.5) == "01:01:01,500"
    assert all(len(line) <= 42 for line in srt.splitlines() if "-->" not in line and not line.isdigit())
