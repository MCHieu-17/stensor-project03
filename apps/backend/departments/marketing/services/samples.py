"""Sample videos (format references): register, dedupe by SHA-256, analyze via the producer agent."""

import hashlib
from pathlib import Path

from core import storage
from core.errors import ConflictError, DomainError
from core.utils import short_id, slugify
from django.conf import settings
from django.db import transaction
from workflows import engine

from ..models import Sample

VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
SAMPLES_DIR = "samples"
CHUNK = 1 << 20


def max_bytes() -> int:
    return settings.SAMPLE_MAX_MB * 1024 * 1024


def samples_root() -> Path:
    root = storage.path(SAMPLES_DIR)
    root.mkdir(parents=True, exist_ok=True)
    return root


def hash_file(file: Path) -> tuple[str, int]:
    digest, size = hashlib.sha256(), 0
    with file.open("rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def queue_analysis(sample: Sample) -> None:
    engine.enqueue(
        "marketing.format.analyze_sample",
        {
            "sampleId": sample.id,
            "file": sample.relative_path,
            "framesDir": f"{SAMPLES_DIR}/{sample.id}/frames",
        },
        handler="marketing.sample",
        context={"sampleId": sample.id},
    )
    Sample.objects.filter(pk=sample.pk).update(status=Sample.Status.QUEUED, error="")


@transaction.atomic
def register_file(file: Path) -> Sample:
    """Register a video that already lives inside ``storage/samples``; deduplicates by content."""
    absolute = file.resolve()
    if samples_root() not in absolute.parents:
        raise DomainError("Video mẫu phải nằm trong storage/samples.")
    digest, size = hash_file(absolute)
    existing = Sample.objects.filter(hash=digest).first()
    if existing:
        return existing
    sample = Sample.objects.create(
        id=f"sample-{digest[:8]}",
        file_name=absolute.name,
        relative_path=storage.relative(absolute),
        hash=digest,
        size=size,
    )
    queue_analysis(sample)
    return sample


def save_upload(stream, original_name: str, declared_length: int | None) -> Sample:
    """Stream an uploaded file to disk (never buffered in memory), then register it."""
    ext = Path(original_name).suffix.lower()
    if ext not in VIDEO_EXTENSIONS:
        raise DomainError("Chỉ nhận video .mp4, .mov, .m4v, .webm hoặc .mkv.")
    if declared_length and declared_length > max_bytes():
        raise DomainError(f"Video vượt giới hạn {settings.SAMPLE_MAX_MB}MB.")
    root = samples_root()
    final = root / f"{slugify(Path(original_name).stem, 'sample')}-{short_id(3)}{ext}"
    temp = root / f".upload-{short_id(4)}.tmp"
    written = 0
    try:
        with temp.open("wb") as out:
            for chunk in iter(lambda: stream.read(CHUNK), b""):
                written += len(chunk)
                if written > max_bytes():
                    raise DomainError("Video vượt giới hạn dung lượng.")
                out.write(chunk)
        if written == 0:
            raise DomainError("Tệp video rỗng.")
        temp.rename(final)
    finally:
        temp.unlink(missing_ok=True)
    sample = register_file(final)
    if sample.relative_path != storage.relative(final):
        final.unlink(missing_ok=True)  # identical bytes already in the library
    return sample


def scan_folder() -> list[Sample]:
    return [
        register_file(entry)
        for entry in sorted(samples_root().iterdir())
        if entry.is_file() and entry.suffix.lower() in VIDEO_EXTENSIONS
    ]


def retry(sample_id: str) -> Sample:
    sample = Sample.objects.filter(pk=sample_id).first()
    if sample is None:
        raise DomainError("Không tìm thấy video mẫu.")
    if sample.status not in (Sample.Status.FAILED, Sample.Status.READY):
        raise ConflictError("Video mẫu đang được xử lý.")
    queue_analysis(sample)
    sample.refresh_from_db()
    return sample


def delete(sample_id: str, remove_file: bool = True) -> None:
    sample = Sample.objects.filter(pk=sample_id).first()
    if sample is None:
        return
    import shutil

    shutil.rmtree(storage.path(SAMPLES_DIR, sample.id), ignore_errors=True)
    if remove_file:
        storage.path(sample.relative_path).unlink(missing_ok=True)
    sample.delete()
