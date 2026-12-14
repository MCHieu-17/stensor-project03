from django.db import models


class Department(models.Model):
    slug = models.SlugField(primary_key=True)
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True)

    def __str__(self) -> str:
        return self.name


class AgentService(models.Model):
    """A running agent/tool service that follows the Agent Contract."""

    slug = models.SlugField(primary_key=True)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="agents")
    base_url = models.URLField(help_text="e.g. http://planner:8000")
    enabled = models.BooleanField(default=True)
    version = models.CharField(max_length=40, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)

    def __str__(self) -> str:
        return self.slug


class Capability(models.Model):
    """What an agent can do, mirrored from its ``/manifest``."""

    name = models.CharField(max_length=80, primary_key=True)
    agent = models.ForeignKey(AgentService, on_delete=models.CASCADE, related_name="capabilities")
    description = models.TextField(blank=True)
    manifest_concurrency = models.PositiveIntegerField(default=1)
    concurrency_override = models.PositiveIntegerField(
        null=True, blank=True, help_text="Overrides the agent's own limit when set."
    )
    input_schema = models.JSONField(default=dict, blank=True)
    output_schema = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name_plural = "capabilities"

    @property
    def max_concurrency(self) -> int:
        return self.concurrency_override or self.manifest_concurrency

    def __str__(self) -> str:
        return self.name
