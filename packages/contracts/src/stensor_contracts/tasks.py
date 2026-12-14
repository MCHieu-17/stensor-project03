"""Task protocol between the Django orchestrator and agent/tool services."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import Field

from .base import Model


def utcnow() -> datetime:
    return datetime.now(UTC)


class TaskStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def terminal(self) -> bool:
        return self in {TaskStatus.SUCCEEDED, TaskStatus.FAILED, TaskStatus.CANCELLED}


class TaskEnvelope(Model):
    """Sent by the orchestrator to ``POST /v1/tasks``."""

    task_id: str = Field(min_length=1, max_length=64)
    capability: str
    input: dict[str, Any] = Field(default_factory=dict)
    callback_url: str | None = None
    storage_prefix: str = Field(default="", max_length=200)


class TaskError(Model):
    code: str
    message: str
    retryable: bool = False


EventType = Literal["progress", "log", "succeeded", "failed", "cancelled"]


class TaskEvent(Model):
    """Posted by agents to the task's ``callback_url``."""

    task_id: str
    type: EventType
    at: datetime = Field(default_factory=utcnow)
    progress: float | None = Field(default=None, ge=0, le=1)
    message: str | None = None
    data: dict[str, Any] | None = None  # step-specific payload carried by progress events
    output: dict[str, Any] | None = None
    error: TaskError | None = None


class TaskState(Model):
    """Returned by ``GET /v1/tasks/{id}``; lets the orchestrator reconcile lost callbacks."""

    task_id: str
    capability: str
    status: TaskStatus
    progress: float = 0.0
    message: str | None = None
    output: dict[str, Any] | None = None
    error: TaskError | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
