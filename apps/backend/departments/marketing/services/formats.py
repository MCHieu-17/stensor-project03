"""Versioned video-format profiles (the rules every plan/video must follow)."""

import hashlib
import json
from pathlib import Path

from core.errors import ConflictError, DomainError, NotFoundError
from django.db import transaction
from django.utils import timezone
from stensor_contracts.marketing.format import FormatProfile

from ..models import FormatDraft, FormatVersion

_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "format_v1.json"


def checksum(profile: dict) -> str:
    return hashlib.sha256(
        json.dumps(profile, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def ensure_default() -> FormatVersion:
    """Seed ``v1`` (shipped baseline) on first use."""
    existing = FormatVersion.objects.filter(status="active").first()
    if existing:
        return existing
    profile = json.loads(_FIXTURE.read_text("utf-8"))
    return FormatVersion.objects.create(
        id=profile["id"],
        status="active",
        profile=profile,
        checksum=checksum(profile),
        sample_hashes=profile.get("sampleHashes", []),
        summary=profile.get("summary", ""),
        created_at=profile["createdAt"],
        published_at=profile.get("publishedAt", ""),
    )


def active_version() -> FormatVersion:
    return FormatVersion.objects.filter(status="active").first() or ensure_default()


def resolve_profile(version_id: str | None) -> dict:
    """Profile JSON for a pinned version; falls back to the active one if it is unknown."""
    if version_id:
        found = FormatVersion.objects.filter(pk=version_id).first()
        if found:
            return found.profile
    return active_version().profile


def next_version_id() -> str:
    numbers = [v.number for v in FormatVersion.objects.all()]
    return f"v{max(numbers, default=0) + 1}"


@transaction.atomic
def publish_draft(draft_id: str) -> FormatVersion:
    draft = FormatDraft.objects.select_for_update().filter(pk=draft_id).first()
    if draft is None:
        raise NotFoundError("Không tìm thấy bản nháp.")
    if draft.status != FormatDraft.Status.READY or not draft.proposed:
        raise DomainError("Bản nháp chưa sẵn sàng để áp dụng.")
    list(FormatVersion.objects.select_for_update())  # serialize concurrent publishes
    version_id = next_version_id()
    now = timezone.now().isoformat()
    proposed = dict(draft.proposed)
    notes = [
        *proposed.get("metadata", {}).get("changeNotes", []),
        f"Xuất bản từ bản nháp {draft.id}.",
    ]
    proposed.update(
        {"id": version_id, "status": "active", "publishedAt": now},
        metadata={**proposed.get("metadata", {}), "changeNotes": notes[-12:]},
    )
    try:
        profile = FormatProfile.model_validate(proposed).wire()
    except ValueError as exc:
        raise DomainError(f"Bản nháp không hợp lệ: {exc}") from exc
    if FormatVersion.objects.filter(pk=version_id).exists():
        raise ConflictError(f"{version_id} đã tồn tại.")
    FormatVersion.objects.filter(status="active").update(status="archived")
    version = FormatVersion.objects.create(
        id=version_id,
        status="active",
        profile=profile,
        checksum=checksum(profile),
        sample_hashes=profile["sampleHashes"],
        summary=profile["summary"],
        created_at=profile["createdAt"],
        published_at=now,
    )
    draft.delete()
    return version


def create_draft(
    instruction: str, sample_hashes: list[str] | None = None, *, need_samples: bool = True
) -> FormatDraft:
    """Queue the format agent: propose new rules from the active profile + analyzed samples.

    ``need_samples=False`` is for proposals that come from reviewer feedback alone.
    """
    from core.utils import short_id
    from workflows import engine

    from ..models import Sample

    if FormatDraft.objects.filter(status__in=["queued", "running"]).exists():
        raise ConflictError("Đang có một bản nháp format chạy. Hãy chờ hoặc huỷ trước.")
    samples = (
        Sample.objects.filter(hash__in=sample_hashes)
        if sample_hashes
        else Sample.objects.filter(status=Sample.Status.READY)
    )
    samples = list(samples)
    if not samples and need_samples:
        raise DomainError("Cần ít nhất một video mẫu đã phân tích xong.")
    if any(s.status != Sample.Status.READY for s in samples):
        raise DomainError("Có video mẫu chưa phân tích xong. Hãy chờ thêm.")
    base = active_version()
    draft = FormatDraft.objects.create(
        id=f"draft-{short_id(4)}",
        instruction=instruction,
        base_version=base.id,
        sample_hashes=[s.hash for s in samples],
    )
    engine.enqueue(
        "marketing.format.draft",
        {
            "instruction": instruction,
            "baseProfile": base.profile,
            "nextVersion": next_version_id(),
            "samples": [s.analysis for s in samples],
            "sampleHashes": draft.sample_hashes,
        },
        handler="marketing.format_draft",
        context={"draftId": draft.id},
    )
    return draft


@transaction.atomic
def suggest_from_signals() -> FormatDraft:
    """Turn the open reviewer corrections into a draft. The reviewer still has to publish it."""
    from . import signals

    open_ = list(signals.open_signals().select_for_update()[: signals.MAX_IN_INSTRUCTION])
    if not open_:
        raise DomainError("Chưa có góp ý nào để đề xuất sửa luật.")
    draft = create_draft(signals.build_instruction(open_), None, need_samples=False)
    signals.RuleSignal.objects.filter(pk__in=[s.pk for s in open_]).update(draft_id=draft.id)
    return draft


def release_signals(draft_id: str) -> None:
    """A discarded draft gives its corrections back, so they are not lost."""
    from ..models import RuleSignal

    RuleSignal.objects.filter(draft_id=draft_id).update(draft_id="")
