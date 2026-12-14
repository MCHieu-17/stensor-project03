"""Department access: who may use a department's API, and who may approve its work.

Roles are plain Django groups named ``dept:<slug>:<role>`` so they can be managed in the admin
or with ``manage.py grant_role``. Superusers pass every check.

* ``member``   – use the department's API (create, view, retry, cancel...).
* ``reviewer`` – also take the human decisions: review gates, publishing.  Implies ``member``.
"""

from __future__ import annotations

from collections.abc import Iterable

from django.contrib.auth.models import Group
from rest_framework.permissions import BasePermission

ROLES = ("member", "reviewer")
IMPLIED = {"member": ("member", "reviewer"), "reviewer": ("reviewer",)}  # role -> groups granting it
ROLE_LABEL = {"member": "thành viên", "reviewer": "người duyệt"}


def group_name(department: str, role: str) -> str:
    if role not in ROLES:
        raise ValueError(f"unknown role: {role}")
    return f"dept:{department}:{role}"


def ensure_groups(department: str) -> list[Group]:
    return [Group.objects.get_or_create(name=group_name(department, r))[0] for r in ROLES]


def _group_names(user) -> set[str]:
    return set(user.groups.filter(name__startswith="dept:").values_list("name", flat=True))


def has_role(user, department: str, role: str = "member") -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    granting = {group_name(department, r) for r in IMPLIED[role]}
    return bool(granting & _group_names(user))


def roles_of(user) -> dict[str, list[str]]:
    """``{"marketing": ["member", "reviewer"]}`` — what the web UI may show (superuser: ``{"*": ...}``)."""
    if not getattr(user, "is_authenticated", False):
        return {}
    if user.is_superuser:
        return {"*": list(ROLES)}
    out: dict[str, set[str]] = {}
    for name in _group_names(user):
        parts = name.split(":")
        if len(parts) == 3 and parts[0] == "dept" and parts[2] in ROLES:
            out.setdefault(parts[1], set()).add(parts[2])
    for roles in out.values():
        if "reviewer" in roles:
            roles.add("member")
    return {dept: sorted(roles) for dept, roles in sorted(out.items())}


def departments_of(user, all_departments: Iterable[str]) -> list[str]:
    return [d for d in all_departments if has_role(user, d)]


def department_role(department: str, role: str = "member") -> type[BasePermission]:
    """DRF permission class requiring ``role`` in ``department``."""

    class DepartmentRole(BasePermission):
        message = f"Bạn cần quyền {ROLE_LABEL[role]} của phòng {department} để làm việc này."

        def has_permission(self, request, view) -> bool:
            return has_role(request.user, department, role)

    DepartmentRole.__name__ = f"{department.title()}{role.title()}"
    return DepartmentRole
