"""Plain functions turning models into the JSON the web UI consumes (camelCase)."""

from urllib.parse import quote

from ..models import FormatDraft, FormatVersion, PlanAttempt, Post, Project, Sample
from ..services.variants import with_captions


def media_url(relative: str | None) -> str | None:
    return f"/api/v1/media?f={quote(relative)}" if relative else None


def _iso(value) -> str:
    return value.isoformat()


def attempt_json(a: PlanAttempt) -> dict:
    return {
        "id": a.id,
        "version": a.version,
        "mode": a.mode,
        "feedback": a.feedback,
        "sourcePostId": a.source_post_id or None,
        "status": a.status,
        "createdAt": _iso(a.created_at),
        "updatedAt": _iso(a.updated_at),
        "variants": [with_captions(v) for v in a.variants],
        "error": a.error or None,
        "formatVersion": a.format_version,
    }


def post_json(p: Post) -> dict:
    return {
        "id": p.id,
        "attemptId": p.attempt_id,
        "createdAt": _iso(p.created_at),
        "updatedAt": _iso(p.updated_at),
        "variant": with_captions(p.variant),
        "status": p.status,
        "queuedReason": p.queued_reason,
        "progress": p.progress,
        "note": p.note,
        "error": p.error or None,
        "spec": p.spec,
        "audio": p.audio,
        "voice": p.voice,
        "durationSec": p.duration_sec,
        "videoFile": p.video_file or None,
        "posterFile": p.poster_file or None,
        "srtFile": p.srt_file or None,
        "thumbFiles": p.thumb_files,
        "videoUrl": media_url(p.video_file),
        "posterUrl": media_url(p.poster_file),
        "srtUrl": media_url(p.srt_file),
        "thumbUrls": [media_url(f) for f in p.thumb_files],
        "review": p.review,
        "acceptedDir": p.accepted_dir or None,
        "acceptedUrls": _accepted_urls(p),
        "generationAttempt": p.generation_attempt,
        "cancelRequested": p.cancel_requested,
        "formatVersion": p.format_version,
    }


def _accepted_urls(p: Post) -> dict | None:
    if not p.accepted_dir:
        return None
    base = f"accepted/{p.accepted_dir}"
    return {
        "video": media_url(f"{base}/video.mp4"),
        "thumbnail": media_url(f"{base}/thumbnail.jpg"),
        "subtitles": media_url(f"{base}/subtitles.srt"),
        "description": media_url(f"{base}/description.txt"),
        "caption": media_url(f"{base}/caption.md"),
    }


def project_json(project: Project) -> dict:
    return {
        "id": project.id,
        "createdBy": project.created_by.get_username() if project.created_by else None,
        "idea": project.idea,
        "slug": project.slug,
        "createdAt": _iso(project.created_at),
        "updatedAt": _iso(project.updated_at),
        "stage": project.stage,
        "attempts": [attempt_json(a) for a in project.attempts.all()],
        "activeAttemptId": project.active_attempt_id or None,
        "posts": [post_json(p) for p in project.posts.all()],
        "events": [
            {"at": _iso(e.at), "message": e.message}
            for e in project.events.all().order_by("-at")[:200][::-1]
        ],
        "research": project.research,
        "formatVersion": project.format_version,
    }


def project_summary(project: Project) -> dict:
    attempts = list(project.attempts.all())
    posts = list(project.posts.all())
    active = next((a for a in attempts if a.id == project.active_attempt_id), None)
    cover = next((p for p in posts if p.poster_file or p.video_file), None)
    return {
        "id": project.id,
        "createdBy": project.created_by.get_username() if project.created_by else None,
        "idea": project.idea,
        "stage": project.stage,
        "createdAt": _iso(project.created_at),
        "updatedAt": _iso(project.updated_at),
        "variants": len(active.variants) if active else 0,
        "posts": len(posts),
        "approved": sum(1 for p in posts if p.status == Post.Status.APPROVED),
        "coverUrl": media_url(cover.poster_file or None) if cover else None,
        "coverPostId": cover.id if cover else None,
    }


def sample_json(s: Sample) -> dict:
    return {
        "schemaVersion": 1,
        "id": s.id,
        "fileName": s.file_name,
        "relativePath": s.relative_path,
        "hash": s.hash,
        "size": s.size,
        "uploadedAt": _iso(s.uploaded_at),
        "status": s.status,
        "error": s.error or None,
        "analysis": s.analysis,
        "frameCount": len(s.frame_files),
        "videoUrl": media_url(s.relative_path),
    }


def draft_json(d: FormatDraft) -> dict:
    return {
        "schemaVersion": 1,
        "id": d.id,
        "status": d.status,
        "instruction": d.instruction,
        "baseVersion": d.base_version,
        "sampleHashes": d.sample_hashes,
        "createdAt": _iso(d.created_at),
        "updatedAt": _iso(d.updated_at),
        "error": d.error or None,
        "proposed": d.proposed,
        "rationale": d.rationale or None,
        "warnings": d.warnings,
        "changeNotes": d.change_notes,
    }


def signal_json(x) -> dict:
    return {
        "id": x.id,
        "source": x.source,
        "label": x.get_source_display(),
        "text": x.text,
        "projectId": x.project_id,
        "formatVersion": x.format_version,
        "at": _iso(x.created_at),
    }


def version_json(v: FormatVersion) -> dict:
    return {
        "id": v.id,
        "status": v.status,
        "createdAt": v.created_at,
        "publishedAt": v.published_at or None,
        "checksum": v.checksum,
        "sampleHashes": v.sample_hashes,
        "summary": v.summary,
    }
