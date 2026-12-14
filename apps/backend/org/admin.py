from django.contrib import admin, messages

from . import registry
from .models import AgentService, Capability, Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("slug", "name")


class CapabilityInline(admin.TabularInline):
    model = Capability
    extra = 0
    fields = ("name", "manifest_concurrency", "concurrency_override")
    readonly_fields = ("name", "manifest_concurrency")
    can_delete = False


@admin.register(AgentService)
class AgentServiceAdmin(admin.ModelAdmin):
    list_display = ("slug", "department", "base_url", "enabled", "version", "last_synced_at")
    list_filter = ("department", "enabled")
    inlines = [CapabilityInline]
    actions = ["sync_manifests"]

    @admin.action(description="Đồng bộ manifest từ service")
    def sync_manifests(self, request, queryset):
        for agent in queryset:
            error = registry.sync_agent(agent)
            level = messages.ERROR if error else messages.SUCCESS
            self.message_user(request, f"{agent.slug}: {error or 'ok'}", level)


@admin.register(Capability)
class CapabilityAdmin(admin.ModelAdmin):
    list_display = ("name", "agent", "manifest_concurrency", "concurrency_override")
    list_filter = ("agent",)
