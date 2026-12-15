"""End-to-end marketing workflow with simulated agents (no network)."""

import json

import pytest
from departments.marketing.models import PlanAttempt, Post, Project
from workflows.models import ReviewGate, TaskRun

from tests.conftest import emit, make_variant

pytestmark = pytest.mark.django_db


def task_for(capability, status="queued"):
    return (
        TaskRun.objects.filter(capability=capability, status=status).order_by("-created_at").first()
    )


def create_planned_project(api, variants=2):
    """Idea -> research -> plan done, waiting for the human to pick."""
    response = api.post("/api/v1/marketing/projects", {"idea": "World model là gì"}, format="json")
    assert response.status_code == 201
    pid = response.json()["project"]["id"]
    research = task_for("marketing.research")
    emit(research, "progress", progress=0.1)
    emit(
        research,
        "succeeded",
        output={"meta": {"policy": "auto", "status": "skipped", "needsSearch": False}},
    )
    plan = task_for("marketing.plan")
    assert plan.input["idea"] == "World model là gì" and plan.input["formatProfile"]["id"] == "v1"
    emit(
        plan, "succeeded", output={"variants": [make_variant(f"Bản {i}") for i in range(variants)]}
    )
    return pid


def finish_post(post, storage_root):
    """Agent writes files then reports success."""
    task = TaskRun.objects.get(pk=post.task_id)
    emit(
        task,
        "progress",
        progress=0.05,
        message="Đang thiết kế hình ảnh…",
        data={"step": "writing_spec"},
    )
    emit(
        task,
        "progress",
        progress=0.1,
        data={"step": "synthesizing", "spec": {"title": "t", "chapters": []}},
    )
    emit(task, "progress", progress=0.5, message="Đang dựng", data={"step": "rendering"})
    base = storage_root / "projects" / post.project_id / "renders"
    base.mkdir(parents=True, exist_ok=True)
    for name in (f"{post.id}.mp4", f"{post.id}-1.jpg", f"{post.id}.srt"):
        (base / name).write_bytes(b"data-" + name.encode())
    rel = f"projects/{post.project_id}/renders/{post.id}"
    emit(
        task, "succeeded",
        output={
            "spec": {"title": "t", "chapters": []}, "audio": [],
            "videoFile": f"{rel}.mp4", "posterFile": f"{rel}-1.jpg", "thumbFiles": [f"{rel}-1.jpg"],
            "srtFile": f"{rel}.srt", "durationSec": 61.5,
        },
    )  # fmt: skip


def test_idea_to_approved_video(api, agents, storage_root):
    pid = create_planned_project(api)
    detail = api.get(f"/api/v1/marketing/projects/{pid}").json()["project"]
    assert detail["stage"] == "plan_review"
    attempt = detail["attempts"][0]
    assert attempt["status"] == "done" and len(attempt["variants"]) == 2
    gate = ReviewGate.objects.get(name="plan_review")
    assert gate.status == "pending" and gate.subject_id == attempt["id"]

    chosen = api.post(
        f"/api/v1/marketing/projects/{pid}/select",
        {"attemptId": attempt["id"], "indexes": [0, 1]}, format="json",
    ).json()  # fmt: skip
    assert len(chosen["postIds"]) == 2 and chosen["project"]["stage"] == "producing"
    gate.refresh_from_db()
    assert gate.status == "approved"
    # voice is snapshotted on the post and the produce task carries it
    produce = task_for("marketing.produce_video")
    assert (
        produce.input["voice"]["engine"] == "vieneu" and produce.storage_prefix == f"projects/{pid}"
    )

    posts = list(Post.objects.filter(project_id=pid))
    for post in posts:
        finish_post(post, storage_root)
    project = api.get(f"/api/v1/marketing/projects/{pid}").json()["project"]
    assert project["stage"] == "final_review"
    first = project["posts"][0]
    assert first["status"] == "ready" and first["videoUrl"].startswith("/api/v1/media?f=projects")
    assert ReviewGate.objects.filter(name="final_review", status="pending").count() == 2

    review = api.post(
        f"/api/v1/marketing/projects/{pid}/posts/{first['id']}/review",
        {"decision": "approved"},
        format="json",
    )
    assert review.status_code == 200
    approved = review.json()["project"]["posts"][0]
    accepted = storage_root / "accepted" / approved["acceptedDir"]
    assert (accepted / "video.mp4").read_bytes().startswith(b"data-")
    assert {"caption.md", "description.txt", "metadata.json", "subtitles.srt"} <= {
        p.name for p in accepted.iterdir()
    }
    description = (accepted / "description.txt").read_text()
    for label in ("TikTok", "Instagram Reels", "YouTube Shorts"):  # one video, one caption each
        assert label in description
    assert "Caption tiktok đủ dài" in description and "#ai #tech" in description
    caption_md = (accepted / "caption.md").read_text()
    assert "## Caption theo nền tảng" in caption_md and "### YouTube Shorts" in caption_md
    metadata = json.loads((accepted / "metadata.json").read_text())
    assert [c["platform"] for c in metadata["captions"]] == ["tiktok", "reels", "shorts"]
    assert "caption" not in metadata and "platform" not in metadata["variant"]


def test_plan_cards_carry_one_caption_per_platform(api, agents):
    pid = create_planned_project(api, variants=3)
    project = api.get(f"/api/v1/marketing/projects/{pid}").json()["project"]
    attempt = next(a for a in project["attempts"] if a["status"] == "done")
    assert len(attempt["variants"]) == 3
    for variant in attempt["variants"]:
        assert [c["platform"] for c in variant["captions"]] == ["tiktok", "reels", "shorts"]
        assert "caption" not in variant and "platform" not in variant


def test_legacy_plan_with_one_caption_still_selects_produces_and_publishes(
    api, agents, storage_root
):
    """Plans saved before per-platform captions have ``caption``/``hashtags`` (and a platform)."""
    pid = create_planned_project(api, variants=1)
    attempt = PlanAttempt.objects.get(project_id=pid)
    legacy = {k: v for k, v in attempt.variants[0].items() if k != "captions"}
    legacy.update(platform="reels", caption="Caption cũ đủ dài để hợp lệ", hashtags=["ai", "#tech"])
    attempt.variants = [legacy]
    attempt.save()

    shown = api.get(f"/api/v1/marketing/projects/{pid}").json()["project"]["attempts"][0]
    assert shown["variants"][0]["captions"] == [
        {"platform": "reels", "caption": "Caption cũ đủ dài để hợp lệ", "hashtags": ["ai", "#tech"]}
    ]
    api.post(
        f"/api/v1/marketing/projects/{pid}/select",
        {"attemptId": attempt.id, "indexes": [0]}, format="json",
    )  # fmt: skip
    produce = task_for("marketing.produce_video")
    assert produce.input["variant"]["captions"][0]["platform"] == "reels"  # producer can validate it

    post = Post.objects.get(project_id=pid)
    finish_post(post, storage_root)
    approved = api.post(
        f"/api/v1/marketing/projects/{pid}/posts/{post.id}/review", {"decision": "approved"}, format="json"
    )  # fmt: skip
    assert approved.status_code == 200
    accepted = storage_root / "accepted" / approved.json()["project"]["posts"][0]["acceptedDir"]
    text = (accepted / "description.txt").read_text()
    assert "Instagram Reels" in text and "TikTok" not in text and "#ai #tech" in text


def test_select_none_requires_feedback_and_replans(api, agents):
    pid = create_planned_project(api)
    attempt_id = Project.objects.get(pk=pid).active_attempt_id
    url = f"/api/v1/marketing/projects/{pid}/select"
    short = api.post(url, {"attemptId": attempt_id, "indexes": []}, format="json")
    assert short.status_code == 400 and "feedback" in short.json()["error"]
    again = api.post(
        url,
        {"attemptId": attempt_id, "indexes": [], "feedback": "Muốn góc nhìn hài hước hơn"},
        format="json",
    )
    assert again.json()["replanned"] is True
    assert Project.objects.get(pk=pid).attempts.count() == 2
    research = task_for("marketing.research")
    assert research.input["feedback"] == "Muốn góc nhìn hài hước hơn"
    # picking twice for the same attempt is refused
    dup = api.post(url, {"attemptId": attempt_id, "indexes": [0]}, format="json")
    assert dup.status_code in (400, 409)


def test_failed_plan_marks_attempt_failed(api, agents):
    api.post("/api/v1/marketing/projects", {"idea": "Ý tưởng sẽ lỗi"}, format="json")
    research = task_for("marketing.research")
    emit(research, "failed", error={"code": "x", "message": "LLM down"})
    attempt = PlanAttempt.objects.get()
    assert attempt.status == "failed" and "LLM down" in attempt.error
    assert Project.objects.get().stage == "plan_review"  # nothing pending -> user may replan
    assert (
        api.post(
            f"/api/v1/marketing/projects/{attempt.project_id}/plan", {}, format="json"
        ).status_code
        == 200
    )


def _ready_post(api, storage_root):
    pid = create_planned_project(api, variants=1)
    attempt_id = Project.objects.get(pk=pid).active_attempt_id
    api.post(
        f"/api/v1/marketing/projects/{pid}/select",
        {"attemptId": attempt_id, "indexes": [0]},
        format="json",
    )
    post = Post.objects.get(project_id=pid)
    finish_post(post, storage_root)
    post.refresh_from_db()
    return pid, post


def test_quick_fix_requeues_with_feedback(api, agents, storage_root):
    pid, post = _ready_post(api, storage_root)
    url = f"/api/v1/marketing/projects/{pid}/posts/{post.id}/review"
    assert (
        api.post(url, {"decision": "rejected", "feedback": "ngắn"}, format="json").status_code
        == 400
    )
    ok = api.post(
        url,
        {"decision": "rejected", "mode": "quick_fix", "feedback": "Đổi hình minh hoạ chương 2"},
        format="json",
    )
    assert ok.status_code == 200
    post.refresh_from_db()
    assert post.status == "queued" and post.generation_attempt == 2
    task = TaskRun.objects.get(pk=post.task_id)
    assert task.input["feedback"] == "Đổi hình minh hoạ chương 2" and "spec" not in task.input


def test_reject_with_replan_creates_attempt(api, agents, storage_root):
    pid, post = _ready_post(api, storage_root)
    api.post(
        f"/api/v1/marketing/projects/{pid}/posts/{post.id}/review",
        {"decision": "rejected", "mode": "replan", "feedback": "Làm lại theo hướng khác hẳn"}, format="json",
    )  # fmt: skip
    post.refresh_from_db()
    attempt = Project.objects.get(pk=pid).attempts.order_by("-version").first()
    assert (
        post.status == "rejected"
        and attempt.mode == "replan_after_reject"
        and attempt.source_post_id == post.id
    )


def test_failure_retry_and_cancel(api, agents, storage_root):
    pid = create_planned_project(api, variants=1)
    attempt_id = Project.objects.get(pk=pid).active_attempt_id
    api.post(
        f"/api/v1/marketing/projects/{pid}/select",
        {"attemptId": attempt_id, "indexes": [0]},
        format="json",
    )
    post = Post.objects.get(project_id=pid)
    emit(TaskRun.objects.get(pk=post.task_id), "failed", error={"code": "x", "message": "TTS lỗi"})
    post.refresh_from_db()
    assert post.status == "failed" and post.error == "TTS lỗi"

    base = f"/api/v1/marketing/projects/{pid}/posts/{post.id}"
    assert api.post(f"{base}/retry").status_code == 200
    post.refresh_from_db()
    new_task = TaskRun.objects.get(pk=post.task_id)
    assert post.status == "queued" and new_task.input["postId"] == post.id

    cancel = api.post(f"{base}/cancel")  # queued -> immediately failed "cancelled"
    assert cancel.status_code == 200
    post.refresh_from_db()
    assert post.status == "failed" and post.error == "Đã huỷ theo yêu cầu."
    new_task.refresh_from_db()
    assert new_task.cancel_requested  # orchestrator will drop it
    assert api.post(f"{base}/cancel").status_code == 400  # not cancellable any more


def test_stale_events_from_superseded_task_are_ignored(api, agents, storage_root):
    pid = create_planned_project(api, variants=1)
    attempt_id = Project.objects.get(pk=pid).active_attempt_id
    api.post(
        f"/api/v1/marketing/projects/{pid}/select",
        {"attemptId": attempt_id, "indexes": [0]},
        format="json",
    )
    post = Post.objects.get(project_id=pid)
    old = TaskRun.objects.get(pk=post.task_id)
    emit(old, "failed", error={"code": "x", "message": "first"})
    api.post(f"/api/v1/marketing/projects/{pid}/posts/{post.id}/retry")
    post.refresh_from_db()
    assert post.task_id != old.id and post.status == "queued"


def test_delete_project_removes_files_unless_active(
    api, agents, storage_root, django_capture_on_commit_callbacks
):
    pid, post = _ready_post(api, storage_root)
    api.post(
        f"/api/v1/marketing/projects/{pid}/posts/{post.id}/review",
        {"decision": "approved"},
        format="json",
    )
    post.refresh_from_db()
    assert (storage_root / "accepted" / post.accepted_dir).is_dir()
    with django_capture_on_commit_callbacks(execute=True):
        assert api.delete(f"/api/v1/marketing/projects/{pid}").status_code == 200
    assert not (storage_root / "accepted" / post.accepted_dir).exists()
    assert not (storage_root / "projects" / pid).exists()
    assert not Project.objects.filter(pk=pid).exists()

    busy = api.post(
        "/api/v1/marketing/projects", {"idea": "Đang chạy dở dang"}, format="json"
    ).json()["project"]["id"]
    assert api.delete(f"/api/v1/marketing/projects/{busy}").status_code == 400


def test_project_list_and_gate_inbox(api, agents):
    pid = create_planned_project(api)
    listing = api.get("/api/v1/marketing/projects").json()["projects"]
    assert listing[0]["id"] == pid and listing[0]["variants"] == 2
    inbox = api.get("/api/v1/gates").json()["gates"]
    assert [g["name"] for g in inbox] == ["plan_review"] and inbox[0]["department"] == "marketing"


def test_api_requires_login(agents):
    from rest_framework.test import APIClient

    assert APIClient().get("/api/v1/marketing/projects").status_code in (401, 403)
