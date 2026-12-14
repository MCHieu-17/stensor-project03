import secrets

from core.errors import DomainError, NotFoundError
from django.conf import settings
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
    """Internal endpoint agents call back (service token, not a user session)."""
    expected = f"Bearer {settings.INTERNAL_TOKEN}"
    given = request.headers.get("Authorization", "")
    if not secrets.compare_digest(given, expected):
        return Response({"error": "invalid internal token"}, status=401)
    try:
        event = TaskEvent.model_validate({**request.data, "task_id": str(task_id)})
    except ValidationError as exc:
        raise DomainError(str(exc.errors(include_url=False)[:1])) from exc
    if apply_event(task_id, event) is None:
        raise NotFoundError("unknown task")
    return Response(status=204)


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
    """Inbox of everything waiting for a human decision, across departments."""
    queryset = ReviewGate.objects.select_related("workflow").filter(
        status=request.query_params.get("status", ReviewGate.Status.PENDING)
    )
    if department := request.query_params.get("department"):
        queryset = queryset.filter(workflow__department=department)
    return Response({"gates": [_gate(g) for g in queryset[:200]]})


@api_view(["GET"])
def tasks(request):
    queryset = TaskRun.objects.order_by("-created_at")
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
