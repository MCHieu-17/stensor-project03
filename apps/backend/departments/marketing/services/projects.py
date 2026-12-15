"""Project lifecycle: create, plan, select, review, retry, cancel, delete."""

import shutil
from typing import Any

from core import storage
from core.errors import ConflictError, DomainError, NotFoundError
from core.utils import short_id, slugify
from django.db import transaction
from django.utils import timezone
from workflows import engine, gates
from workflows.models import ReviewGate

from ..models import PlanAttempt, Post, Project, ProjectEvent, RuleSignal, VoiceSetting
from . import formats, publish, signals
from .variants import with_captions

PLANNING_CONTEXT_VARIANTS = 6


# ---- helpers -----------------------------------------------------------------------------------


def lock_project(project_id: str) -> Project:
    project = Project.objects.select_for_update().filter(pk=project_id).first()
    if project is None:
        raise NotFoundError("Không tìm thấy project.")
    return project


def add_event(project: Project, message: str) -> None:
    ProjectEvent.objects.create(project=project, message=message[:500])


def derive_stage(project: Project) -> str:
    """Stage as a pure function of attempts and posts (ported from the legacy ``deriveStage``)."""
    attempts = list(project.attempts.all())
    posts = list(project.posts.all())
    stage = Project.Stage
    if any(a.status in (PlanAttempt.Status.PENDING, PlanAttempt.Status.RUNNING) for a in attempts):
        return stage.PLANNING
    if any(p.is_pending for p in posts):
        return stage.PRODUCING
    active = next((a for a in attempts if a.id == project.active_attempt_id), None)
    active_has_posts = any(p.attempt_id == project.active_attempt_id for p in posts)
    if active and active.status == PlanAttempt.Status.DONE and not active_has_posts:
        return stage.PLAN_REVIEW
    if not posts:
        return stage.PLAN_REVIEW
    done_states = {Post.Status.APPROVED, Post.Status.REJECTED}
    if all(p.status in done_states for p in posts):
        return stage.DONE
    if any(
        p.status in (Post.Status.READY, Post.Status.APPROVED, Post.Status.FAILED) for p in posts
    ):
        return stage.FINAL_REVIEW
    return stage.PLAN_REVIEW


def refresh_stage(project: Project) -> None:
    project.stage = derive_stage(project)
    project.save(update_fields=["stage", "active_attempt_id", "research", "updated_at"])
    if project.stage == Project.Stage.DONE and project.workflow_id:
        project.workflow.status = "completed"
        project.workflow.save(update_fields=["status", "updated_at"])


def _next_version(project: Project) -> int:
    last = project.attempts.order_by("-version").values_list("version", flat=True).first()
    return (last or 0) + 1


# ---- planning ----------------------------------------------------------------------------------


def _new_attempt(
    project: Project, mode: str, feedback: str = "", source_post_id: str = ""
) -> PlanAttempt:
    attempt = PlanAttempt.objects.create(
        id=f"att-{short_id(3)}",
        project=project,
        version=_next_version(project),
        mode=mode,
        feedback=feedback,
        source_post_id=source_post_id,
        format_version=project.format_version,
    )
    project.active_attempt_id = attempt.id
    project.save(update_fields=["active_attempt_id", "updated_at"])
    _queue_research(project, attempt)
    return attempt


def _queue_research(project: Project, attempt: PlanAttempt) -> None:
    engine.enqueue(
        "marketing.research",
        {"idea": project.idea, "feedback": attempt.feedback, "policy": project.research_policy},
        handler="marketing.research",
        context={"projectId": project.id, "attemptId": attempt.id},
        workflow=project.workflow,
    )


def planning_input(project: Project, attempt: PlanAttempt, research_bundle: dict | None) -> dict:
    previous = [
        with_captions(v)
        for a in project.attempts.exclude(pk=attempt.pk).order_by("version")
        for v in a.variants
    ][-PLANNING_CONTEXT_VARIANTS:]
    return {
        "idea": project.idea,
        "feedback": attempt.feedback,
        "previous": previous,
        "research": research_bundle,
        "formatProfile": formats.resolve_profile(attempt.format_version or project.format_version),
    }


@transaction.atomic
def create_project(idea: str, research_policy: str = "auto", user=None) -> Project:
    idea = idea.strip()
    slug = slugify(idea)
    project_id = f"{slug}-{short_id(2)}"
    while Project.objects.filter(pk=project_id).exists():
        project_id = f"{slug}-{short_id(3)}"
    workflow = engine.start_workflow("marketing", "video_from_idea", project_id, idea)
    active = formats.active_version()
    project = Project.objects.create(
        id=project_id,
        idea=idea,
        slug=slug,
        research_policy=research_policy,
        research={"policy": research_policy, "status": "pending"},
        format_version=active.id,
        workflow=workflow,
        created_by=user if getattr(user, "is_authenticated", False) else None,
    )
    add_event(project, "Đã nhận ý tưởng, chờ lên kế hoạch.")
    _new_attempt(project, PlanAttempt.Mode.INITIAL)
    return project


@transaction.atomic
def request_replan(project_id: str, feedback: str = "") -> Project:
    project = lock_project(project_id)
    if project.attempts.filter(status__in=["pending", "running"]).exists():
        raise ConflictError("Agent đang lập kế hoạch, vui lòng chờ.")
    attempt = _new_attempt(project, PlanAttempt.Mode.FEEDBACK, feedback.strip())
    signals.record(project, RuleSignal.Source.REPLAN_REQUEST, feedback)
    add_event(
        project,
        f"Yêu cầu lên kế hoạch lại (v{attempt.version})" + (" kèm feedback." if feedback else "."),
    )
    refresh_stage(project)
    return project


@transaction.atomic
def select_variants(
    project_id: str, attempt_id: str, indexes: list[int], feedback: str = ""
) -> tuple[Project, list[str]]:
    """Pick 1-3 variants to produce. Picking none requires feedback and triggers a re-plan."""
    project = lock_project(project_id)
    attempt = project.attempts.filter(pk=attempt_id).first()
    if attempt is None:
        raise NotFoundError("Không tìm thấy lần lên kế hoạch này.")
    if attempt.status != PlanAttempt.Status.DONE or not attempt.variants:
        raise DomainError("Lần lên kế hoạch này chưa sẵn sàng.")
    if attempt.posts.exists():
        raise ConflictError("Bạn đã chọn phương án cho lần lên kế hoạch này rồi.")
    if attempt.id != project.active_attempt_id:
        raise ConflictError("Kế hoạch này đã được thay bằng lần lên kế hoạch mới.")

    gate_decision = {"indexes": indexes, "feedback": feedback}
    if not indexes:
        feedback = feedback.strip()
        if len(feedback) < 10:
            raise DomainError(
                "Bắt buộc nhập feedback (ít nhất 10 ký tự) khi không chọn phương án nào."
            )
        new = _new_attempt(project, PlanAttempt.Mode.FEEDBACK, feedback)
        signals.record(project, RuleSignal.Source.RESELECT, feedback)
        add_event(project, f"Không chọn phương án — lên lại kế hoạch (v{new.version}).")
        _resolve_plan_gate(project, attempt, ReviewGate.Status.REJECTED, gate_decision)
        refresh_stage(project)
        return project, []

    voice = VoiceSetting.current().snapshot()  # snapshot: later changes must not alter retries
    post_ids = []
    for index in sorted(set(indexes)):
        if index >= len(attempt.variants):
            raise DomainError(f"Phương án #{index + 1} không tồn tại.")
        post = Post.objects.create(
            id=f"post-{short_id(3)}",
            project=project,
            attempt=attempt,
            variant=with_captions(attempt.variants[index]),
            voice=voice,
            note="Đang chờ agent…",
            format_version=attempt.format_version or project.format_version,
        )
        queue_post(project, post)
        post_ids.append(post.id)
    add_event(project, f"Đã chọn {len(post_ids)} phương án — bắt đầu sản xuất.")
    _resolve_plan_gate(project, attempt, ReviewGate.Status.APPROVED, gate_decision)
    refresh_stage(project)
    return project, post_ids


def _resolve_plan_gate(project: Project, attempt: PlanAttempt, status: str, decision: dict) -> None:
    if project.workflow_id:
        gates.resolve_gate(project.workflow, "plan_review", attempt.id, status, decision=decision)


# ---- production --------------------------------------------------------------------------------


def queue_post(project: Project, post: Post, *, feedback: str | None = None) -> None:
    """Create the ``marketing.produce_video`` task for a post (spec reused unless quick-fixing)."""
    payload: dict[str, Any] = {
        "projectId": project.id,
        "postId": post.id,
        "variant": with_captions(post.variant),
        "formatProfile": formats.resolve_profile(post.format_version or project.format_version),
        "voice": post.voice or VoiceSetting.current().snapshot(),
    }
    if feedback:
        payload["feedback"] = feedback
    elif post.spec:
        payload["spec"] = post.spec
    task = engine.enqueue(
        "marketing.produce_video",
        payload,
        handler="marketing.produce",
        context={"projectId": project.id, "postId": post.id},
        storage_prefix=f"projects/{project.id}",
        workflow=project.workflow,
    )
    post.task_id = task.id
    post.status = Post.Status.QUEUED
    post.save(update_fields=["task_id", "status", "updated_at"])


def _get_post(project: Project, post_id: str) -> Post:
    post = project.posts.filter(pk=post_id).first()
    if post is None:
        raise NotFoundError("Không tìm thấy video này.")
    return post


@transaction.atomic
def retry_post(project_id: str, post_id: str) -> Project:
    project = lock_project(project_id)
    post = _get_post(project, post_id)
    if post.status != Post.Status.FAILED:
        raise DomainError("Chỉ thử lại được video đang lỗi.")
    post.queued_reason, post.progress, post.error = Post.Reason.RETRY, 0, ""
    post.note, post.cancel_requested = "Đang thử lại…", False
    post.save()
    queue_post(project, post)
    add_event(project, f'Thử lại video "{post.variant["title"]}".')
    refresh_stage(project)
    return project


def cancel_post(project_id: str, post_id: str) -> Project:
    """Cancel a queued/running video.

    The task cancellation is requested *after* the project transaction commits: taking the TaskRun
    row lock while holding the project lock could deadlock with an incoming event, which locks
    task -> project.
    """
    project, task_id = _cancel_post_tx(project_id, post_id)
    if task_id:
        engine.request_cancel(task_id)
    return project


@transaction.atomic
def _cancel_post_tx(project_id: str, post_id: str):
    project = lock_project(project_id)
    post = _get_post(project, post_id)
    title = post.variant["title"]
    if not post.is_pending:
        raise DomainError("Không thể huỷ ở trạng thái này.")
    if post.status == Post.Status.QUEUED:
        post.status, post.error, post.note = Post.Status.FAILED, "Đã huỷ theo yêu cầu.", "Đã huỷ."
        add_event(project, f'Đã huỷ video "{title}".')
    else:
        post.cancel_requested, post.note = True, "Đang huỷ…"
        add_event(project, f'Yêu cầu huỷ video "{title}".')
    post.save()
    refresh_stage(project)
    return project, post.task_id


@transaction.atomic
def review_post(
    project_id: str, post_id: str, decision: str, mode: str | None, feedback: str, user=None
) -> Project:
    project = lock_project(project_id)
    post = _get_post(project, post_id)
    if post.status != Post.Status.READY:
        raise DomainError("Video chưa sẵn sàng để duyệt.")
    title = post.variant["title"]
    now = timezone.now().isoformat()
    gate_decision = {"decision": decision, "mode": mode, "feedback": feedback}

    if decision == "approved":
        post.accepted_dir = publish.publish_post(project, post)
        post.status = Post.Status.APPROVED
        post.review = {"decision": "approved", "at": now}
        post.save()
        add_event(project, f'Đã duyệt "{title}" → accepted/{post.accepted_dir}')
        _resolve_final_gate(project, post, ReviewGate.Status.APPROVED, gate_decision, user)
        refresh_stage(project)
        return project

    feedback = feedback.strip()
    if len(feedback) < 10:
        raise DomainError("Từ chối cần feedback cụ thể (ít nhất 10 ký tự).")
    mode = mode or "replan"
    post.review = {"decision": "rejected", "mode": mode, "feedback": feedback, "at": now}
    signals.record(
        project, RuleSignal.Source.QUICK_FIX if mode == "quick_fix" else RuleSignal.Source.REPLAN, feedback
    )
    if mode == "quick_fix":
        post.queued_reason, post.progress, post.error = Post.Reason.QUICK_FIX, 0, ""
        post.note, post.cancel_requested = "Chỉnh lại hình ảnh theo feedback…", False
        post.generation_attempt += 1
        post.save()
        queue_post(project, post, feedback=feedback)
        add_event(project, f'Sửa nhanh "{title}" theo feedback.')
        _resolve_final_gate(project, post, ReviewGate.Status.REJECTED, gate_decision, user)
    else:
        post.status = Post.Status.REJECTED
        post.save()
        attempt = _new_attempt(project, PlanAttempt.Mode.REPLAN, feedback, post.id)
        add_event(project, f'Từ chối "{title}" — lên kế hoạch lại (v{attempt.version}).')
        _resolve_final_gate(project, post, ReviewGate.Status.REJECTED, gate_decision, user)
    refresh_stage(project)
    return project


def _resolve_final_gate(project, post, status, decision, user) -> None:
    if project.workflow_id:
        gates.resolve_gate(
            project.workflow, "final_review", post.id, status, decision=decision, user=user
        )


# ---- deletion ----------------------------------------------------------------------------------


@transaction.atomic
def delete_project(project_id: str) -> list[str]:
    """Delete a project plus its accepted videos. Active work blocks deletion."""
    project = lock_project(project_id)
    if project.attempts.filter(status__in=["pending", "running"]).exists() or any(
        p.is_pending for p in project.posts.all()
    ):
        raise DomainError("Dự án đang chạy. Hãy đợi hoặc huỷ video trước khi xoá.")
    accepted = sorted({p.accepted_dir for p in project.posts.all() if p.accepted_dir})
    workflow = project.workflow
    project.delete()
    if workflow:
        workflow.delete()  # cascades review gates; tasks keep history (SET_NULL)

    folders = [storage.path("accepted", name) for name in accepted]
    removed = [target.name for target in folders if target.is_dir()]
    folders.append(storage.path("projects", project_id))

    def remove_files() -> None:  # only once the rows are really gone
        for target in folders:
            shutil.rmtree(target, ignore_errors=True)

    transaction.on_commit(remove_files)
    return removed
