"""Workflow engine: enqueue tasks and fold agent events back into the database."""

import logging
from datetime import timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone
from stensor_contracts import TaskEvent

from .models import TaskLog, TaskRun, WorkflowRun
from .registry import get_handler

log = logging.getLogger(__name__)

MAX_LOGS_PER_TASK = 200


def start_workflow(department: str, kind: str, subject_id: str, title: str = "") -> WorkflowRun:
    return WorkflowRun.objects.create(
        department=department, kind=kind, subject_id=subject_id, title=title[:200]
    )


def enqueue(
    capability: str,
    input: dict[str, Any],  # noqa: A002
    *,
    handler: str,
    context: dict[str, Any] | None = None,
    storage_prefix: str = "",
    workflow: WorkflowRun | None = None,
    delay: timedelta | None = None,
) -> TaskRun:
    return TaskRun.objects.create(
        capability=capability,
        input=input,
        handler=handler,
        context=context or {},
        storage_prefix=storage_prefix,
        workflow=workflow,
        next_attempt_at=timezone.now() + delay if delay else None,
    )


def request_cancel(task_id) -> None:
    """Ask for cancellation; the orchestrator forwards it to the agent (or drops a queued task)."""
    TaskRun.objects.filter(pk=task_id).exclude(status__in=TaskRun.TERMINAL).update(
        cancel_requested=True
    )


def _call_handler(task: TaskRun, event: TaskEvent) -> None:
    handler = get_handler(task.handler)
    if handler is None:
        log.error("no handler %r registered for task %s", task.handler, task.id)
        return
    handler(task, event)


@transaction.atomic
def apply_event(task_id, event: TaskEvent) -> TaskRun | None:
    """Record an agent event. Idempotent: events for finished tasks are ignored."""
    task = TaskRun.objects.select_for_update().filter(pk=task_id).first()
    if task is None or task.is_terminal:
        return task
    now = timezone.now()
    task.heartbeat_at = now

    if event.type == "log":
        if event.message and task.logs.count() < MAX_LOGS_PER_TASK:
            TaskLog.objects.create(task=task, at=event.at, message=event.message)
        task.save(update_fields=["heartbeat_at", "updated_at"])
        return task

    if event.type == "progress":
        task.status = TaskRun.Status.RUNNING
        if event.progress is not None:
            task.progress = event.progress
        if event.message:
            task.message = event.message[:300]
        task.save(update_fields=["status", "progress", "message", "heartbeat_at", "updated_at"])
        _call_handler(task, event)
        return task

    task.finished_at = now
    if event.type == "succeeded":
        task.status, task.progress, task.output = TaskRun.Status.SUCCEEDED, 1.0, event.output
    elif event.type == "failed":
        task.status = TaskRun.Status.FAILED
        task.error = event.error.model_dump() if event.error else {"code": "unknown", "message": ""}
    else:
        task.status = TaskRun.Status.CANCELLED
    task.save()
    _call_handler(task, event)
    return task
