from core.errors import DomainError, NotFoundError
from django.db.models import Q
from org.models import Capability, Department
from org.permissions import departments_of
from org.registry import agent_for_token
from pydantic import ValidationError
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from stensor_contracts import TaskEvent

from .engine import apply_event
from .models import ReviewGate, TaskRun


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def task_event(request, task_id):
    """Internal endpoint agents call back (service token, not a user session).

    The caller must be the agent that owns the task's capability: one agent's token cannot
    report on another agent's tasks.
    """
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    caller = agent_for_token(token) if scheme == "Bearer" else None
    if caller is None:
        return Response({"error": "invalid service token"}, status=401)
    capability = TaskRun.objects.filter(pk=task_id).values_list("capability", flat=True).first()
    if capability is None:
        raise NotFoundError("unknown task")
    owner = Capability.objects.filter(name=capability).values_list("agent_id", flat=True).first()
    if owner != caller:
        return Response({"error": "task belongs to another service"}, status=403)
    try:
        event = TaskEvent.model_validate({**request.data, "task_id": str(task_id)})
    except ValidationError as exc:
        raise DomainError(str(exc.errors(include_url=False)[:1])) from exc
    if apply_event(task_id, event) is None:
        raise NotFoundError("unknown task")
    return Response(status=204)


def _my_departments(user) -> list[str]:
    return departments_of(user, Department.objects.values_list("slug", flat=True))


def _gate(gate: ReviewGate) -> dict:
    return {
        "id": str(gate.id),
        "workflow": str(gate.workflow_id),
        "department": gate.workflow.department,
        "name": gate.name,
        "subjectId": gate.subject_id,
        "title": gate.title,
        "status": gate.status,
        "payload": gate.payload,
        "createdAt": gate.created_at.isoformat(),
    }


@api_view(["GET"])
def gates(request):
    """Inbox of everything waiting for a human decision, in the departments the user belongs to."""
    queryset = ReviewGate.objects.select_related("workflow").filter(
        status=request.query_params.get("status", ReviewGate.Status.PENDING),
        workflow__department__in=_my_departments(request.user),
    )
    if department := request.query_params.get("department"):
        queryset = queryset.filter(workflow__department=department)
    return Response({"gates": [_gate(g) for g in queryset[:200]]})


@api_view(["GET"])
def tasks(request):
    mine = Q(pk__in=[])  # capabilities are named "<department>.<action>"
    for department in _my_departments(request.user):
        mine |= Q(capability__startswith=f"{department}.")
    queryset = TaskRun.objects.filter(mine).order_by("-created_at")
    if status := request.query_params.get("status"):
        queryset = queryset.filter(status=status)
    return Response(
        {
            "tasks": [
                {
                    "id": str(t.id),
                    "capability": t.capability,
                    "status": t.status,
                    "progress": t.progress,
                    "message": t.message,
                    "error": t.error,
                    "attempts": t.attempts,
                    "createdAt": t.created_at.isoformat(),
                }
                for t in queryset[:100]
            ]
        }
    )
