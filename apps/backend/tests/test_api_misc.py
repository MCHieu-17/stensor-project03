import json
from pathlib import Path

import httpx
import pytest
from departments.marketing.models import FormatDraft, FormatVersion, Sample, VoiceSetting
from departments.marketing.services import formats, voices
from workflows.models import TaskRun

from tests.conftest import emit

pytestmark = pytest.mark.django_db
REPO = Path(__file__).resolve().parents[3]


# ---- auth + media ------------------------------------------------------------------------------


def test_login_logout_me(client, user):
    assert client.get("/api/v1/auth/me").status_code == 401
    bad = client.post(
        "/api/v1/auth/login",
        {"username": "tester", "password": "nope"},
        content_type="application/json",
    )
    assert bad.status_code == 400
    ok = client.post(
        "/api/v1/auth/login",
        {"username": "tester", "password": "pw"},
        content_type="application/json",
    )
    assert ok.json()["username"] == "tester"
    assert client.get("/api/v1/auth/me").status_code == 200


@pytest.mark.parametrize(
    ("origin", "csrf_ok"),
    [("http://127.0.0.1:3000", True), ("http://localhost:3000", True), ("http://evil.test", False)],
)
def test_csrf_accepts_the_web_origin_behind_the_next_proxy(user, origin, csrf_ok):
    """Next.js proxies /api/* with Host=backend:8000, so only CSRF_TRUSTED_ORIGINS can match."""
    from django.test import Client

    client = Client(enforce_csrf_checks=True, HTTP_HOST="backend:8000")
    client.force_login(user)
    token = client.get("/api/v1/auth/csrf").cookies["csrftoken"].value
    res = client.post(
        "/api/v1/marketing/projects",
        {},
        content_type="application/json",
        HTTP_X_CSRFTOKEN=token,
        HTTP_ORIGIN=origin,
    )
    assert ("CSRF" not in res.content.decode()) is csrf_ok


def test_media_range_and_path_safety(api, storage_root):
    video = storage_root / "projects" / "p1" / "renders"
    video.mkdir(parents=True)
    (video / "a.mp4").write_bytes(bytes(range(100)))
    url = "/api/v1/media?f=projects/p1/renders/a.mp4"
    full = api.get(url)
    assert full.status_code == 200 and full["Accept-Ranges"] == "bytes"
    assert b"".join(full.streaming_content) == bytes(range(100))
    part = api.get(url, HTTP_RANGE="bytes=10-19")
    assert part.status_code == 206 and part["Content-Range"] == "bytes 10-19/100"
    assert b"".join(part.streaming_content) == bytes(range(10, 20))
    assert api.get(url, HTTP_RANGE="bytes=-5").status_code == 206
    assert api.get(url, HTTP_RANGE="bytes=500-600").status_code == 416
    assert api.get("/api/v1/media?f=../../etc/passwd").status_code == 404
    assert api.get("/api/v1/media?f=cache/tts/x.wav").status_code == 404  # not a served root
    assert api.get("/api/v1/media?f=projects/none.mp4").status_code == 404


# ---- voices ------------------------------------------------------------------------------------

CATALOG = {
    "engines": [
        {"id": "vieneu", "available": True, "voices": [{"id": "Mai Anh"}, {"id": "Binh"}]},
        {"id": "omnivoice", "available": False, "reason": "Cần GPU", "voices": [{"id": "x"}]},
    ]
}


def test_voice_selection_validates_against_catalog(api, monkeypatch):
    monkeypatch.setattr(voices, "fetch_catalog", lambda: CATALOG)
    body = {"engine": "vieneu", "voice": "Binh", "speed": 1.2}
    assert api.post("/api/v1/marketing/voices/select", body, format="json").status_code == 200
    assert VoiceSetting.current().voice == "Binh"
    bad_voice = api.post(
        "/api/v1/marketing/voices/select", {**body, "voice": "Nope"}, format="json"
    )
    assert bad_voice.status_code == 400
    gpu = api.post(
        "/api/v1/marketing/voices/select", {"engine": "omnivoice", "voice": "x"}, format="json"
    )
    assert gpu.status_code == 400 and "GPU" in gpu.json()["error"]


def test_voice_catalog_offline_and_preview_proxy(api, monkeypatch):
    monkeypatch.setattr(voices, "fetch_catalog", lambda: None)
    data = api.get("/api/v1/marketing/voices").json()
    assert data["catalog"]["online"] is False and data["settings"]["tts"]["engine"] == "vieneu"

    seen = {}

    def fake_post(url, json, headers, timeout):
        seen.update(url=url, json=json)
        return httpx.Response(200, content=b"RIFFwav")

    monkeypatch.setattr(httpx, "post", fake_post)
    res = api.get("/api/v1/marketing/voices/preview?engine=vieneu&voice=Binh&speed=1.1")
    assert (
        res.status_code == 200 and res["Content-Type"] == "audio/wav" and res.content == b"RIFFwav"
    )
    assert seen["json"] == {"engine": "vieneu", "voice": "Binh", "speed": 1.1}
    assert api.get("/api/v1/marketing/voices/preview").status_code == 400


# ---- formats + samples -------------------------------------------------------------------------


def test_default_format_is_seeded_and_listed(api):
    overview = api.get("/api/v1/marketing/formats").json()
    assert overview["active"]["id"] == "v1" and overview["versions"][0]["status"] == "active"
    assert formats.resolve_profile("v999")["id"] == "v1"  # unknown pin falls back to active


def test_sample_upload_dedupes_and_analysis_result_is_stored(api, agents, storage_root):
    def upload(content: bytes, name="clip.mp4"):
        return api.generic(
            "POST", "/api/v1/marketing/formats/samples", content, content_type="video/mp4",
            HTTP_X_FILENAME=name,
        )  # fmt: skip

    first = upload(b"fake-video-bytes")
    assert first.status_code == 201
    sample = first.json()["sample"]
    assert (
        sample["status"] == "queued"
        and (storage_root / sample["relativePath"]).read_bytes() == b"fake-video-bytes"
    )
    again = upload(b"fake-video-bytes", "other.mp4").json()["sample"]
    assert again["id"] == sample["id"] and len(list(storage_root.glob("samples/*.mp4"))) == 1
    assert upload(b"x", "notes.txt").status_code == 400
    assert upload(b"").status_code == 400

    task = TaskRun.objects.get(capability="marketing.format.analyze_sample")
    assert task.input["file"] == sample["relativePath"]
    emit(task, "progress", progress=0.3)
    assert Sample.objects.get().status == "processing"
    emit(
        task,
        "succeeded",
        output={
            "analysis": {"durationSec": 60},
            "frameFiles": [f"samples/{sample['id']}/frames/1.jpg"],
        },
    )
    sample_row = Sample.objects.get()
    assert sample_row.status == "ready" and sample_row.analysis["durationSec"] == 60

    frame = storage_root / "samples" / sample["id"] / "frames"
    frame.mkdir(parents=True)
    (frame / "1.jpg").write_bytes(b"jpg")
    assert api.get(f"/api/v1/marketing/formats/samples/{sample['id']}/frames/0").status_code == 200
    assert api.delete(f"/api/v1/marketing/formats/samples/{sample['id']}").status_code == 200
    assert not Sample.objects.exists() and not list(storage_root.glob("samples/*.mp4"))


def test_draft_to_new_active_version(api, agents):
    Sample.objects.create(id="sample-00000000", file_name="a.mp4", relative_path="samples/a.mp4",
                          hash="0" * 64, size=1, status="ready", analysis={"durationSec": 1})  # fmt: skip
    short = api.post("/api/v1/marketing/formats/drafts", {"instruction": "ngắn"}, format="json")
    assert short.status_code == 400
    created = api.post(
        "/api/v1/marketing/formats/drafts",
        {"instruction": "Nhịp nhanh hơn, caption ngắn hơn"},
        format="json",
    )
    draft_id = created.json()["draft"]["id"]
    task = TaskRun.objects.get(capability="marketing.format.draft")
    assert task.input["nextVersion"] == "v2" and task.input["baseProfile"]["id"] == "v1"
    assert (
        api.post(
            "/api/v1/marketing/formats/drafts",
            {"instruction": "Một yêu cầu khác nữa"},
            format="json",
        ).status_code
        == 409
    )
    assert (
        api.post(f"/api/v1/marketing/formats/drafts/{draft_id}/publish").status_code == 400
    )  # not ready

    proposed = json.loads((REPO / "apps/backend/departments/marketing/fixtures/legacy_formats/v1.json").read_text())
    proposed.update(id="v2", status="draft", summary="Nhịp nhanh hơn")
    emit(
        task,
        "succeeded",
        output={"proposed": proposed, "rationale": "vì mẫu nhanh", "changeNotes": ["timing"]},
    )
    assert FormatDraft.objects.get().status == "ready"
    published = api.post(f"/api/v1/marketing/formats/drafts/{draft_id}/publish")
    assert published.status_code == 200 and published.json()["id"] == "v2"
    assert formats.active_version().id == "v2"
    assert FormatVersion.objects.get(pk="v1").status == "archived"
    assert not FormatDraft.objects.exists()
    assert any(
        "Xuất bản từ bản nháp" in n
        for n in formats.active_version().profile["metadata"]["changeNotes"]
    )
