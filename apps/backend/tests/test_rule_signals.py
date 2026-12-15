"""Reviewer corrections feed proposals to change the format rules (always reviewed by a human)."""

import pytest
from departments.marketing.models import FormatDraft, Project, RuleSignal
from departments.marketing.services import signals
from workflows.models import TaskRun

from tests.test_marketing_flow import _ready_post, create_planned_project

pytestmark = pytest.mark.django_db


def test_each_kind_of_correction_is_kept_as_a_signal(api, agents, storage_root):
    pid, post = _ready_post(api, storage_root)
    url = f"/api/v1/marketing/projects/{pid}/posts/{post.id}/review"
    api.post(url, {"decision": "rejected", "mode": "quick_fix", "feedback": "Chữ trên hình quá nhỏ"}, format="json")
    assert list(RuleSignal.objects.values_list("source", "text")) == [("quick_fix", "Chữ trên hình quá nhỏ")]

    plan_url = f"/api/v1/marketing/projects/{pid}/plan"
    assert api.post(plan_url, {"feedback": "Mỗi chương ngắn hơn nữa"}, format="json").status_code == 200
    assert RuleSignal.objects.filter(source="replan_request", text="Mỗi chương ngắn hơn nữa").exists()


def test_too_short_feedback_and_approvals_leave_no_signal(api, agents, storage_root):
    pid = create_planned_project(api, variants=1)
    project = Project.objects.get(pk=pid)
    signals.record(project, "replan", "ngắn")
    signals.record(project, "replan", "   ")
    assert RuleSignal.objects.count() == 0


def test_suggest_from_feedback_queues_a_draft_without_samples_and_claims_the_signals(api, agents, storage_root):
    pid = create_planned_project(api, variants=1)
    project = Project.objects.get(pk=pid)
    for text in ("Chữ trên hình quá nhỏ", "Phụ đề dài quá khó đọc"):
        signals.record(project, "quick_fix", text)

    res = api.post("/api/v1/marketing/formats/drafts/from-feedback", {}, format="json")
    assert res.status_code == 201
    draft = FormatDraft.objects.get(pk=res.json()["draft"]["id"])
    assert "Chữ trên hình quá nhỏ" in draft.instruction and "từ 2 góp ý" in draft.instruction
    task = TaskRun.objects.get(capability="marketing.format.draft", status="queued")
    assert task.input["samples"] == [] and task.input["baseProfile"]["id"] == "v1"
    assert RuleSignal.objects.filter(draft_id=draft.id).count() == 2 and signals.open_signals().count() == 0

    # a second click has nothing left to send (and no second draft runs at once)
    again = api.post("/api/v1/marketing/formats/drafts/from-feedback", {}, format="json")
    assert again.status_code == 400


def test_discarding_the_draft_gives_the_signals_back(api, agents, storage_root):
    project = Project.objects.get(pk=create_planned_project(api, variants=1))
    signals.record(project, "quick_fix", "Chữ trên hình quá nhỏ")
    draft_id = api.post("/api/v1/marketing/formats/drafts/from-feedback", {}, format="json").json()["draft"]["id"]
    assert signals.open_signals().count() == 0
    assert api.delete(f"/api/v1/marketing/formats/drafts/{draft_id}").status_code == 200
    assert signals.open_signals().count() == 1


def test_overview_reports_open_signals_and_rule_health(api, agents, storage_root):
    project = Project.objects.get(pk=create_planned_project(api, variants=2))
    signals.record(project, "replan", "Làm lại theo hướng khác hẳn")
    data = api.get("/api/v1/marketing/formats").json()
    assert [s["text"] for s in data["signals"]] == ["Làm lại theo hướng khác hẳn"]
    assert data["signals"][0]["label"] and data["health"]["signalsOpen"] == 1
    assert data["health"]["attempts"] >= 1 and data["health"]["failed"] == 0


def test_instruction_is_capped_and_asks_for_agreement_between_signals(db):
    project = Project.objects.create(id="p", idea="x", slug="x")
    for i in range(30):
        signals.record(project, "quick_fix", f"Góp ý số {i} " + "rất dài " * 60)
    text = signals.build_instruction(list(signals.open_signals()))
    assert len(text) <= 2000 and text.count("\n- [") <= signals.MAX_IN_INSTRUCTION


# ------------------------------------------------------------------ captions arrive after the pick


def test_captions_written_by_the_producer_land_on_the_post(api, agents, storage_root):
    from departments.marketing.models import Post

    pid, post = _ready_post(api, storage_root)
    post.variant = {k: v for k, v in post.variant.items() if k != "captions"}  # a plan without captions
    post.save()
    task = TaskRun.objects.get(pk=post.task_id)
    captions = [
        {"platform": p, "caption": f"Caption {p} viết sau khi chọn", "hashtags": ["ai", "congnghe", "stensor"]}
        for p in ("tiktok", "reels", "shorts")
    ]
    task.status = "running"
    task.save()
    post.status = "synthesizing"
    post.save()
    from tests.conftest import emit

    emit(task, "progress", progress=0.08, message="Đã viết caption đăng bài.", data={"captions": captions})
    post = Post.objects.get(pk=post.pk)
    assert [c["platform"] for c in post.variant["captions"]] == ["tiktok", "reels", "shorts"]
    shown = api.get(f"/api/v1/marketing/projects/{pid}").json()["project"]["posts"][0]["variant"]
    assert shown["captions"][0]["caption"].startswith("Caption tiktok")
