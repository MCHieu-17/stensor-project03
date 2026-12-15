"""Reactions to agent task events (registered with the workflow engine)."""

import logging

from stensor_contracts import TaskEvent
from workflows import gates
from workflows.models import TaskRun
from workflows.registry import task_handler

from .models import FormatDraft, PlanAttempt, Post, Project, ResearchRecord, Sample
from .services import projects

log = logging.getLogger(__name__)


def _error_message(task: TaskRun) -> str:
    return ((task.error or {}).get("message") or "Tác vụ thất bại.")[:2000]


# ---- planning ----------------------------------------------------------------------------------


def _research_event(meta: dict) -> str:
    status, reason = meta.get("status"), meta.get("reason") or ""
    if status == "done":
        return f"Đã tham khảo {meta.get('sourceCount', 0)} nguồn cho kịch bản."
    if status == "failed":
        return "Chưa tìm được thông tin mới; vẫn viết kịch bản từ kiến thức sẵn có."
    if "hạn mức" in reason:
        return "Đã chạm hạn mức tìm kiếm; vẫn viết kịch bản từ kiến thức sẵn có."
    if "Chưa cấu hình" in reason:
        return "Chưa cấu hình tìm kiếm web; viết từ kiến thức sẵn có."
    if meta.get("policy") == "off":
        return "Đã tắt tìm thông tin web cho dự án này."
    if meta.get("needsSearch") is False:
        return "Đã kiểm tra: chủ đề này không cần thêm nguồn."
    return "Đã bỏ qua bước tìm thông tin web."


def _mark_running(attempt: PlanAttempt, project: Project) -> None:
    if attempt.status == PlanAttempt.Status.PENDING:
        attempt.status = PlanAttempt.Status.RUNNING
        attempt.save(update_fields=["status", "updated_at"])
        projects.add_event(project, f"Đang viết kế hoạch (v{attempt.version})…")


def _planning_context(task: TaskRun):
    project = projects.lock_project(task.context["projectId"])
    attempt = project.attempts.filter(pk=task.context["attemptId"]).first()
    if attempt is None or attempt.status in (PlanAttempt.Status.DONE, PlanAttempt.Status.FAILED):
        return project, None  # stale event (attempt already settled)
    return project, attempt


def _fail_attempt(project: Project, attempt: PlanAttempt, task: TaskRun) -> None:
    attempt.status, attempt.error = PlanAttempt.Status.FAILED, _error_message(task)
    attempt.save(update_fields=["status", "error", "updated_at"])
    projects.add_event(project, "Không tạo được kế hoạch.")
    projects.refresh_stage(project)


@task_handler("marketing.research")
def on_research(task: TaskRun, event: TaskEvent) -> None:
    from workflows import engine

    project, attempt = _planning_context(task)
    if attempt is None:
        return
    if event.type == "progress":
        _mark_running(attempt, project)
        return
    if event.type != "succeeded":
        _fail_attempt(project, attempt, task)
        return

    output = task.output or {}
    meta = {**(output.get("meta") or {}), "attemptId": attempt.id}
    project.research = meta
    projects.add_event(project, _research_event(meta))
    bundle = None
    if record := output.get("record"):
        ResearchRecord.objects.update_or_create(
            project=project, attempt_id=attempt.id, defaults={"record": record}
        )
        bundle = record.get("bundle")
    _mark_running(attempt, project)
    engine.enqueue(
        "marketing.plan",
        projects.planning_input(project, attempt, bundle),
        handler="marketing.plan",
        context=task.context,
        workflow=project.workflow,
    )
    projects.refresh_stage(project)


@task_handler("marketing.plan")
def on_plan(task: TaskRun, event: TaskEvent) -> None:
    project, attempt = _planning_context(task)
    if attempt is None:
        return
    if event.type == "progress":
        _mark_running(attempt, project)
        return
    if event.type != "succeeded":
        _fail_attempt(project, attempt, task)
        return

    output = task.output or {}
    variants, failures = output.get("variants") or [], output.get("failures") or []
    if not variants:
        task.error = {
            "message": "Không tạo được phương án nào đạt yêu cầu.\n" + "\n".join(failures)
        }
        _fail_attempt(project, attempt, task)
        return
    attempt.status, attempt.variants = PlanAttempt.Status.DONE, variants
    attempt.error = (
        f"Chỉ tạo được {len(variants)} phương án:\n" + "\n".join(failures) if failures else ""
    )
    attempt.save()
    project.active_attempt_id = attempt.id
    projects.add_event(project, f"Đã xong {len(variants)} phương án — chờ bạn chọn.")
    if project.workflow_id:
        gates.open_gate(
            project.workflow,
            "plan_review",
            attempt.id,
            title=f"Chọn phương án: {project.idea[:80]}",
            payload={"projectId": project.id, "attemptId": attempt.id},
        )
    projects.refresh_stage(project)


# ---- production --------------------------------------------------------------------------------


def _current_post(task: TaskRun):
    project = projects.lock_project(task.context["projectId"])
    post = project.posts.filter(pk=task.context["postId"]).first()
    if post is None or post.task_id != task.id or not post.is_pending:
        return project, None  # superseded by a retry, cancelled, or deleted
    return project, post


@task_handler("marketing.produce")
def on_produce(task: TaskRun, event: TaskEvent) -> None:
    project, post = _current_post(task)
    if post is None:
        return
    title = post.variant["title"]

    if event.type == "progress":
        data = event.data or {}
        if step := data.get("step"):
            post.status = step
        if "spec" in data:
            post.spec = data["spec"]
        if "audio" in data:
            post.audio = data["audio"]
        if data.get("captions"):
            post.variant = {**post.variant, "captions": data["captions"]}
        post.progress = event.progress or post.progress
        if event.message and event.message != "started":
            post.note = event.message[:300]
        post.save()
        if "step" in data:
            projects.refresh_stage(project)
        return

    if event.type == "succeeded":
        out = task.output or {}
        post.status, post.progress, post.note = Post.Status.READY, 1.0, "Video đã sẵn sàng."
        post.spec, post.audio = out.get("spec", post.spec), out.get("audio", post.audio)
        if out.get("captions"):  # written by the producer after the plan was picked
            post.variant = {**post.variant, "captions": out["captions"]}
        post.video_file = out.get("videoFile", "")
        post.poster_file = out.get("posterFile") or ""
        post.srt_file = out.get("srtFile") or ""
        post.thumb_files = out.get("thumbFiles") or []
        post.duration_sec = out.get("durationSec")
        post.error, post.cancel_requested = "", False
        post.save()
        projects.add_event(project, f'Đã dựng xong video "{title}".')
        if project.workflow_id:
            gates.open_gate(
                project.workflow,
                "final_review",
                post.id,
                title=f"Duyệt video: {title[:80]}",
                payload={"projectId": project.id, "postId": post.id},
            )
    else:
        cancelled = event.type == "cancelled" or post.cancel_requested
        post.status, post.progress = Post.Status.FAILED, 0
        post.note = "Dựng video thất bại."
        post.error = "Đã huỷ theo yêu cầu." if cancelled else _error_message(task)
        post.cancel_requested = False
        post.save()
        projects.add_event(project, "Một video bị lỗi khi sản xuất.")
    projects.refresh_stage(project)


# ---- formats -----------------------------------------------------------------------------------


@task_handler("marketing.sample")
def on_sample(task: TaskRun, event: TaskEvent) -> None:
    sample = Sample.objects.select_for_update().filter(pk=task.context["sampleId"]).first()
    if sample is None:
        return
    if event.type == "progress":
        sample.status = Sample.Status.PROCESSING
    elif event.type == "succeeded":
        out = task.output or {}
        sample.status, sample.error = Sample.Status.READY, ""
        sample.analysis, sample.frame_files = out.get("analysis"), out.get("frameFiles") or []
    else:
        sample.status, sample.error = Sample.Status.FAILED, _error_message(task)
    sample.save()


@task_handler("marketing.format_draft")
def on_format_draft(task: TaskRun, event: TaskEvent) -> None:
    draft = FormatDraft.objects.select_for_update().filter(pk=task.context["draftId"]).first()
    if draft is None:
        return
    if event.type == "progress":
        draft.status = FormatDraft.Status.RUNNING
    elif event.type == "succeeded":
        out = task.output or {}
        draft.status, draft.error = FormatDraft.Status.READY, ""
        draft.proposed = out.get("proposed")
        draft.rationale = out.get("rationale", "")
        draft.warnings, draft.change_notes = out.get("warnings") or [], out.get("changeNotes") or []
    else:
        draft.status, draft.error = FormatDraft.Status.FAILED, _error_message(task)
    draft.save()
