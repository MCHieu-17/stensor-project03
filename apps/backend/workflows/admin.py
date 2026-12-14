from django.contrib import admin

from .models import ReviewGate, TaskLog, TaskRun, WorkflowRun


class TaskLogInline(admin.TabularInline):
    model = TaskLog
    extra = 0
    readonly_fields = ("at", "message")
    can_delete = False


@admin.register(TaskRun)
class TaskRunAdmin(admin.ModelAdmin):
    list_display = ("id", "capability", "status", "progress", "attempts", "created_at")
    list_filter = ("status", "capability")
    readonly_fields = ("created_at", "updated_at", "dispatched_at", "finished_at", "heartbeat_at")
    inlines = [TaskLogInline]


@admin.register(WorkflowRun)
class WorkflowRunAdmin(admin.ModelAdmin):
    list_display = ("kind", "subject_id", "department", "status", "created_at")
    list_filter = ("department", "status")


@admin.register(ReviewGate)
class ReviewGateAdmin(admin.ModelAdmin):
    list_display = ("name", "title", "status", "workflow", "created_at")
    list_filter = ("status", "name")
