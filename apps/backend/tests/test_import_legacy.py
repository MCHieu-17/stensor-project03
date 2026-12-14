import json
from pathlib import Path

import pytest
from departments.marketing.models import (
    FormatVersion,
    PlanAttempt,
    Post,
    Project,
    ResearchRecord,
    Sample,
    VoiceSetting,
)
from django.core.management import call_command
from workflows.models import ReviewGate

from tests.conftest import make_variant

pytestmark = pytest.mark.django_db
REPO = Path(__file__).resolve().parents[3]
AT = "2026-12-01T08:00:00.000Z"


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data) if not isinstance(data, str) else data, encoding="utf-8")


def post_json(post_id, status, **extra):
    return {
        "id": post_id, "attemptId": "att-1", "createdAt": AT, "updatedAt": AT,
        "variant": make_variant(), "status": status, "queuedReason": "generate", "progress": 0.5,
        "note": "x", "generationAttempt": 1, "formatVersion": "v1",
        "voice": {"provider": "local", "engine": "vieneu", "voice": "Mai Anh", "speed": 1},
        **extra,
    }  # fmt: skip


@pytest.fixture
def legacy(tmp_path):
    data = tmp_path / "data"
    project = {
        "id": "demo-ab", "idea": "World model", "slug": "demo", "createdAt": AT, "updatedAt": AT,
        "stage": "final_review", "activeAttemptId": "att-1",
        "attempts": [{
            "id": "att-1", "version": 1, "mode": "initial", "feedback": "", "status": "done",
            "createdAt": AT, "updatedAt": AT, "variants": [make_variant()], "formatVersion": "v1",
        }],
        "posts": [
            post_json("post-ready", "ready", videoFile="renders/post-ready.mp4", posterFile="renders/post-ready-1.jpg",
                      thumbFiles=["renders/post-ready-1.jpg"], durationSec=50.0,
                      audio=[{"index": 0, "cacheKey": "k1", "file": "/app/data/cache/tts/k1.wav", "durationSec": 3, "alignment": None}]),
            post_json("post-busy", "rendering"),
        ],
        "events": [{"at": AT, "message": "Đã nhận ý tưởng"}],
        "research": {"policy": "auto", "status": "done", "sourceCount": 2},
        "formatVersion": "v1",
    }  # fmt: skip
    base = data / "projects" / "demo-ab"
    write(base / "project.json", project)
    write(base / "research" / "att-1.json", {"version": 1, "decision": {}, "createdAt": AT})
    (base / "renders").mkdir()
    (base / "renders" / "post-ready.mp4").write_bytes(b"mp4")
    (base / "renders" / "post-ready-1.jpg").write_bytes(b"jpg")
    write(
        data / "settings.json",
        {"tts": {"provider": "local", "engine": "zerotts", "voice": "maichi", "speed": 1.1}},
    )
    write(data / "cache" / "tts" / "k1.wav", "RIFF")
    sample = {"schemaVersion": 1, "id": "sample-aaaaaaaa", "fileName": "t.mp4", "relativePath": "videos/t.mp4",
              "hash": "a" * 64, "size": 3, "uploadedAt": AT, "status": "processing"}  # fmt: skip
    write(data / "samples" / "index.json", {"schemaVersion": 1, "samples": [sample]})
    write(data / "samples" / "sample-aaaaaaaa" / "frames" / "1.jpg", "jpg")
    videos = tmp_path / "videos"
    write(videos / "t.mp4", "vid")
    accepted = tmp_path / "accepted"
    write(accepted / "2026-12-01_demo" / "video.mp4", "final")
    return {"data": data, "videos": videos, "accepted": accepted}


def run(legacy, *extra):
    call_command(
        "import_legacy", "--data-dir", legacy["data"], "--videos-dir", legacy["videos"],
        "--accepted-dir", legacy["accepted"], "--formats-dir", REPO / "apps/backend/departments/marketing/fixtures/legacy_formats", *extra,
    )  # fmt: skip


def test_import_everything(legacy, storage_root):
    run(legacy)
    project = Project.objects.get(pk="demo-ab")
    assert project.stage == "final_review" and project.events.count() == 1
    assert project.created_at.isoformat().startswith("2026-12-01T08:00:00")
    assert ResearchRecord.objects.filter(project=project, attempt_id="att-1").exists()

    ready, busy = Post.objects.get(pk="post-ready"), Post.objects.get(pk="post-busy")
    assert ready.status == "ready" and ready.video_file == "projects/demo-ab/renders/post-ready.mp4"
    assert (storage_root / ready.video_file).read_bytes() == b"mp4"
    assert (
        ready.audio[0]["file"] == "cache/tts/k1.wav"
        and (storage_root / "cache/tts/k1.wav").exists()
    )
    assert busy.status == "failed" and "gián đoạn" in busy.error  # in-flight work is retryable

    assert ReviewGate.objects.filter(
        name="final_review", subject_id="post-ready", status="pending"
    ).exists()
    assert FormatVersion.objects.get(pk="v1").status == "active"
    voice = VoiceSetting.current()
    assert (voice.engine, voice.voice, voice.speed) == ("zerotts", "maichi", 1.1)
    sample = Sample.objects.get()
    assert sample.status == "failed" and sample.relative_path == "samples/t.mp4"
    assert (storage_root / "samples/sample-aaaaaaaa/frames/1.jpg").exists()
    assert (storage_root / "accepted/2026-12-01_demo/video.mp4").read_bytes() == b"final"


def test_import_is_idempotent_and_dry_run_rolls_back(legacy, storage_root):
    run(legacy, "--dry-run")
    assert not Project.objects.exists() and not (storage_root / "projects").exists()
    run(legacy)
    run(legacy)
    assert (
        Project.objects.count() == 1
        and Post.objects.count() == 2
        and PlanAttempt.objects.count() == 1
    )
