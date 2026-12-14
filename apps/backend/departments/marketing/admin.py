from django.contrib import admin

from .models import FormatDraft, FormatVersion, PlanAttempt, Post, Project, Sample


class AttemptInline(admin.TabularInline):
    model = PlanAttempt
    extra = 0
    fields = ("id", "version", "mode", "status")
    readonly_fields = fields
    can_delete = False


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("id", "stage", "format_version", "created_at")
    list_filter = ("stage",)
    search_fields = ("id", "idea")
    inlines = [AttemptInline]


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("id", "project", "status", "progress", "updated_at")
    list_filter = ("status",)


admin.site.register(FormatVersion)
admin.site.register(FormatDraft)
admin.site.register(Sample)
