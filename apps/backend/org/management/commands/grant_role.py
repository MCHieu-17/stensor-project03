from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from org.models import Department
from org.permissions import ROLES, ensure_groups, group_name


class Command(BaseCommand):
    help = "Give a user a role in a department: grant_role <username> <department> member|reviewer"

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("department")
        parser.add_argument("role", choices=ROLES)
        parser.add_argument("--revoke", action="store_true", help="Remove the role instead.")

    def handle(self, username, department, role, revoke, **options):
        user = get_user_model().objects.filter(username=username).first()
        if user is None:
            raise CommandError(f"Không có user {username!r}.")
        if not Department.objects.filter(slug=department).exists():
            raise CommandError(f"Không có phòng ban {department!r} (chạy sync_agents trước).")
        ensure_groups(department)
        group = user.groups.model.objects.get(name=group_name(department, role))
        (user.groups.remove if revoke else user.groups.add)(group)
        verb = "Đã bỏ" if revoke else "Đã cấp"
        self.stdout.write(f"{verb} quyền {role} phòng {department} cho {username}.")
