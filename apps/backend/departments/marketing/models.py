"""Marketing department domain: idea -> plan attempts -> posts (videos) -> accepted output."""

from core.models import TimeStamped
from django.conf import settings
from django.db import models
from workflows.models import WorkflowRun


class Project(TimeStamped):
    class Stage(models.TextChoices):
        PLANNING = "planning"
        PLAN_REVIEW = "plan_review"
        PRODUCING = "producing"
        FINAL_REVIEW = "final_review"
        DONE = "done"

    id = models.CharField(max_length=80, primary_key=True)
    idea = models.TextField()
    slug = models.CharField(max_length=60)
    stage = models.CharField(max_length=14, choices=Stage, default=Stage.PLANNING, db_index=True)
    active_attempt_id = models.CharField(max_length=40, blank=True)
    research_policy = models.CharField(max_length=8, default="auto")
    research = models.JSONField(null=True, blank=True)  # ResearchMeta (camelCase)
    format_version = models.CharField(max_length=12, default="v1")
    workflow = models.ForeignKey(
        WorkflowRun, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="marketing_projects",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.id


class ProjectEvent(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="events")
    at = models.DateTimeField(auto_now_add=True)
    message = models.CharField(max_length=500)

    class Meta:
        ordering = ["at", "id"]


class PlanAttempt(TimeStamped):
    class Mode(models.TextChoices):
        INITIAL = "initial"
        FEEDBACK = "feedback"
        REPLAN = "replan_after_reject"

    class Status(models.TextChoices):
        PENDING = "pending"
        RUNNING = "running"
        DONE = "done"
        FAILED = "failed"

    id = models.CharField(max_length=40, primary_key=True)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="attempts")
    version = models.PositiveIntegerField()
    mode = models.CharField(max_length=20, choices=Mode, default=Mode.INITIAL)
    feedback = models.TextField(blank=True)
    source_post_id = models.CharField(max_length=40, blank=True)
    status = models.CharField(max_length=8, choices=Status, default=Status.PENDING, db_index=True)
    variants = models.JSONField(default=list)  # list[PlanVariant] (camelCase)
    error = models.TextField(blank=True)
    format_version = models.CharField(max_length=12, default="v1")

    class Meta:
        ordering = ["version"]
        constraints = [
            models.UniqueConstraint(fields=["project", "version"], name="uniq_attempt_version")
        ]


class Post(TimeStamped):
    class Status(models.TextChoices):
        QUEUED = "queued"
        WRITING_SPEC = "writing_spec"
        SYNTHESIZING = "synthesizing"
        RENDERING = "rendering"
        READY = "ready"
        APPROVED = "approved"
        REJECTED = "rejected"
        FAILED = "failed"

    class Reason(models.TextChoices):
        GENERATE = "generate"
        QUICK_FIX = "quick_fix"
        RETRY = "retry"

    PENDING = (Status.QUEUED, Status.WRITING_SPEC, Status.SYNTHESIZING, Status.RENDERING)

    id = models.CharField(max_length=40, primary_key=True)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="posts")
    attempt = models.ForeignKey(PlanAttempt, on_delete=models.CASCADE, related_name="posts")
    variant = models.JSONField()
    status = models.CharField(max_length=14, choices=Status, default=Status.QUEUED, db_index=True)
    queued_reason = models.CharField(max_length=10, choices=Reason, default=Reason.GENERATE)
    progress = models.FloatField(default=0)
    note = models.CharField(max_length=300, blank=True)
    error = models.TextField(blank=True)
    spec = models.JSONField(null=True, blank=True)
    audio = models.JSONField(null=True, blank=True)
    voice = models.JSONField(null=True, blank=True)
    duration_sec = models.FloatField(null=True, blank=True)
    video_file = models.CharField(max_length=300, blank=True)
    poster_file = models.CharField(max_length=300, blank=True)
    srt_file = models.CharField(max_length=300, blank=True)
    thumb_files = models.JSONField(default=list)
    review = models.JSONField(null=True, blank=True)
    accepted_dir = models.CharField(max_length=200, blank=True)
    generation_attempt = models.PositiveIntegerField(default=1)
    cancel_requested = models.BooleanField(default=False)
    format_version = models.CharField(max_length=12, default="v1")
    task_id = models.UUIDField(null=True, blank=True)  # current TaskRun

    class Meta:
        ordering = ["created_at"]

    @property
    def is_pending(self) -> bool:
        return self.status in self.PENDING


class ResearchRecord(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="research_records")
    attempt_id = models.CharField(max_length=40)
    record = models.JSONField()  # stensor_contracts.marketing.research.ResearchRecord (camelCase)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "attempt_id"], name="uniq_research")
        ]


class FormatVersion(models.Model):
    """Published, immutable video rules. Exactly one version is active."""

    id = models.CharField(max_length=12, primary_key=True)  # "v1", "v2"...
    status = models.CharField(max_length=8, default="archived")  # active | archived
    profile = models.JSONField()  # FormatProfile (camelCase)
    checksum = models.CharField(max_length=64)
    sample_hashes = models.JSONField(default=list)
    summary = models.CharField(max_length=800, blank=True)
    created_at = models.CharField(max_length=40)
    published_at = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["id"]

    @property
    def number(self) -> int:
        return int(self.id[1:])


class FormatDraft(TimeStamped):
    class Status(models.TextChoices):
        QUEUED = "queued"
        RUNNING = "running"
        READY = "ready"
        FAILED = "failed"

    id = models.CharField(max_length=40, primary_key=True)
    status = models.CharField(max_length=8, choices=Status, default=Status.QUEUED)
    instruction = models.TextField()
    base_version = models.CharField(max_length=12)
    sample_hashes = models.JSONField(default=list)
    error = models.TextField(blank=True)
    proposed = models.JSONField(null=True, blank=True)
    rationale = models.TextField(blank=True)
    warnings = models.JSONField(default=list)
    change_notes = models.JSONField(default=list)

    class Meta:
        ordering = ["-created_at"]


class Sample(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued"
        PROCESSING = "processing"
        READY = "ready"
        FAILED = "failed"

    id = models.CharField(max_length=20, primary_key=True)  # sample-xxxxxxxx
    file_name = models.CharField(max_length=200)
    relative_path = models.CharField(max_length=300)  # relative to the storage root
    hash = models.CharField(max_length=64, unique=True)
    size = models.BigIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.QUEUED)
    error = models.TextField(blank=True)
    analysis = models.JSONField(null=True, blank=True)  # SampleAnalysis (camelCase)
    frame_files = models.JSONField(default=list)

    class Meta:
        ordering = ["-uploaded_at"]


class RuleSignal(models.Model):
    """A reviewer's correction, kept so repeated ones can become a proposal to change the rules.

    Feedback used to fix exactly one video and then vanish. Several signals pointing the same way are
    evidence that a FORMAT rule is wrong, not just one video.
    """

    class Source(models.TextChoices):
        QUICK_FIX = "quick_fix", "Sửa nhanh video"
        REPLAN = "replan", "Từ chối, lên lại kế hoạch"
        REPLAN_REQUEST = "replan_request", "Yêu cầu viết lại phương án"
        RESELECT = "reselect", "Không chọn phương án nào"

    project = models.ForeignKey(
        Project, null=True, blank=True, on_delete=models.SET_NULL, related_name="rule_signals"
    )
    source = models.CharField(max_length=16, choices=Source)
    text = models.CharField(max_length=2000)
    format_version = models.CharField(max_length=12, default="v1")
    created_at = models.DateTimeField(auto_now_add=True)
    draft_id = models.CharField(max_length=40, blank=True, db_index=True)  # set once it was used

    class Meta:
        ordering = ["-created_at"]


class VoiceSetting(models.Model):
    """Singleton (pk=1): default narration voice for new videos."""

    provider = models.CharField(max_length=12, default="local")
    engine = models.CharField(max_length=40, default="vieneu")
    voice = models.CharField(max_length=120, default="Mai Anh")
    speed = models.FloatField(default=1.0)

    @classmethod
    def current(cls) -> "VoiceSetting":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def snapshot(self) -> dict:
        return {
            "provider": self.provider,
            "engine": self.engine,
            "voice": self.voice,
            "speed": self.speed,
        }
