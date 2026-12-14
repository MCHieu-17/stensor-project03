import uuid

from core.models import TimeStamped
from django.conf import settings
from django.db import models


class WorkflowRun(TimeStamped):
    """One execution of a department workflow (e.g. ``marketing.video_from_idea``)."""

    class Status(models.TextChoices):
        ACTIVE = "active"
        COMPLETED = "completed"
        CANCELLED = "cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    department = models.CharField(max_length=40, db_index=True)
    kind = models.CharField(max_length=80)
    subject_id = models.CharField(max_length=120, db_index=True)
    title = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=12, choices=Status, default=Status.ACTIVE)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.kind}:{self.subject_id}"


class ReviewGate(TimeStamped):
    """A point where the workflow waits for a human decision (shared by all departments)."""

    class Status(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        REJECTED = "rejected"
        SUPERSEDED = "superseded"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workflow = models.ForeignKey(WorkflowRun, on_delete=models.CASCADE, related_name="gates")
    name = models.CharField(max_length=60)  # e.g. plan_review, final_review
    subject_id = models.CharField(max_length=120)  # attempt id, post id...
    title = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=12, choices=Status, default=Status.PENDING, db_index=True)
    payload = models.JSONField(default=dict, blank=True)
    decision = models.JSONField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["workflow", "name", "subject_id"])]


class TaskRun(TimeStamped):
    """A unit of work executed by an agent capability; the orchestrator's queue item."""

    class Status(models.TextChoices):
        QUEUED = "queued"
        DISPATCHED = "dispatched"
        RUNNING = "running"
        SUCCEEDED = "succeeded"
        FAILED = "failed"
        CANCELLED = "cancelled"

    ACTIVE = (Status.DISPATCHED, Status.RUNNING)
    TERMINAL = (Status.SUCCEEDED, Status.FAILED, Status.CANCELLED)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workflow = models.ForeignKey(
        WorkflowRun, null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks"
    )
    capability = models.CharField(max_length=80)
    handler = models.CharField(max_length=80, help_text="Registered result handler")
    context = models.JSONField(default=dict, blank=True)  # ids the handler needs (project, post...)
    input = models.JSONField(default=dict)
    storage_prefix = models.CharField(max_length=200, blank=True)

    status = models.CharField(max_length=12, choices=Status, default=Status.QUEUED)
    progress = models.FloatField(default=0)
    message = models.CharField(max_length=300, blank=True)
    output = models.JSONField(null=True, blank=True)
    error = models.JSONField(null=True, blank=True)

    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(null=True, blank=True)
    dispatched_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    heartbeat_at = models.DateTimeField(null=True, blank=True)
    cancel_requested = models.BooleanField(default=False)
    cancel_sent = models.BooleanField(default=False)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["status", "capability", "created_at"]),
            models.Index(fields=["handler", "status"]),
        ]

    @property
    def is_terminal(self) -> bool:
        return self.status in self.TERMINAL

    def __str__(self) -> str:
        return f"{self.capability}:{self.id}"


class TaskLog(models.Model):
    task = models.ForeignKey(TaskRun, on_delete=models.CASCADE, related_name="logs")
    at = models.DateTimeField()
    message = models.TextField()

    class Meta:
        ordering = ["at", "id"]
