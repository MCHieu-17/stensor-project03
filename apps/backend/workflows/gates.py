"""Human review gates, reusable by every department."""

from django.utils import timezone

from .models import ReviewGate, WorkflowRun


def open_gate(
    workflow: WorkflowRun,
    name: str,
    subject_id: str,
    *,
    title: str = "",
    payload: dict | None = None,
) -> ReviewGate:
    """Idempotent: re-opening a pending gate for the same subject returns the existing one."""
    gate = workflow.gates.filter(
        name=name, subject_id=subject_id, status=ReviewGate.Status.PENDING
    ).first()
    if gate:
        return gate
    return ReviewGate.objects.create(
        workflow=workflow,
        name=name,
        subject_id=subject_id,
        title=title[:200],
        payload=payload or {},
    )


def resolve_gate(
    workflow: WorkflowRun,
    name: str,
    subject_id: str,
    status: str,
    *,
    decision: dict | None = None,
    user=None,
) -> int:
    """Close pending gates for a subject. Returns the number of gates closed."""
    return workflow.gates.filter(
        name=name, subject_id=subject_id, status=ReviewGate.Status.PENDING
    ).update(
        status=status,
        decision=decision,
        decided_at=timezone.now(),
        decided_by=user if getattr(user, "is_authenticated", False) else None,
    )
