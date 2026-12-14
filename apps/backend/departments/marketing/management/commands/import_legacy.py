"""Import data created by the old Next.js monolith (JSON files + folders) into Postgres.

    python manage.py import_legacy --data-dir ../../data [--dry-run]

Idempotent: existing projects, versions and samples are skipped. Work that was in flight when the
old worker stopped is marked failed so it can be retried from the UI.
"""

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from core import storage
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from workflows import engine, gates
from workflows.models import ReviewGate

from ...models import (
    FormatDraft,
    FormatVersion,
    PlanAttempt,
    Post,
    Project,
    ProjectEvent,
    ResearchRecord,
    Sample,
    VoiceSetting,
)
from ...services import formats

REPO_ROOT = Path(__file__).resolve().parents[5]
INTERRUPTED = "Bị gián đoạn khi chuyển hệ thống; hãy thử lại."


def _dt(value: str | None) -> datetime:
    if not value:
        return datetime.now(UTC)
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _read(file: Path):
    return json.loads(file.read_text("utf-8"))


class Command(BaseCommand):
    help = "Import legacy JSON data (projects, formats, samples, settings, accepted videos)."

    def add_arguments(self, parser):
        parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "data")
        parser.add_argument(
            "--formats-dir", type=Path, default=REPO_ROOT / "apps/backend/departments/marketing/fixtures/legacy_formats"
        )
        parser.add_argument("--videos-dir", type=Path, default=REPO_ROOT / "videos")
        parser.add_argument(
            "--accepted-dir", type=Path, default=REPO_ROOT / "output/accepted"
        )
        parser.add_argument(
            "--skip-cache", action="store_true", help="Do not copy the TTS audio cache."
        )
        parser.add_argument(
            "--dry-run", action="store_true", help="Parse and report, then roll back."
        )

    def handle(self, *args, **opts):
        self.opts = opts
        self.counts: dict[str, int] = {}
        try:
            with transaction.atomic():
                self._formats(opts["formats_dir"], opts["data_dir"])
                self._settings(opts["data_dir"])
                self._samples(opts["data_dir"], opts["videos_dir"])
                self._projects(opts["data_dir"])
                self._accepted(opts["accepted_dir"])
                if not opts["skip_cache"]:
                    self._tts_cache(opts["data_dir"])
                if opts["dry_run"]:
                    transaction.set_rollback(True)
        except (OSError, ValueError, KeyError) as exc:
            raise CommandError(f"Import failed: {exc!r}") from exc
        suffix = " (dry run, rolled back)" if opts["dry_run"] else ""
        self.stdout.write(
            self.style.SUCCESS(f"Imported{suffix}: {self.counts or 'nothing to import'}")
        )

    def _count(self, key: str, n: int = 1) -> None:
        self.counts[key] = self.counts.get(key, 0) + n

    def _copy(self, source: Path, dest: Path) -> bool:
        if not source.is_file() or self.opts["dry_run"]:
            return source.is_file()
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            shutil.copyfile(source, dest)
        return True

    # ---- formats ----------------------------------------------------------------------------

    def _formats(self, formats_dir: Path, data_dir: Path) -> None:
        index_file = formats_dir / "index.json"
        if not index_file.is_file():
            return
        index = _read(index_file)
        entries = {e["id"]: e for e in index["versions"]}
        for version_id, entry in entries.items():
            file = formats_dir / f"{version_id}.json"
            if not file.is_file() or FormatVersion.objects.filter(pk=version_id).exists():
                continue
            profile = _read(file)
            FormatVersion.objects.create(
                id=version_id,
                status="archived",
                profile=profile,
                checksum=entry.get("checksum") or formats.checksum(profile),
                sample_hashes=profile.get("sampleHashes", []),
                summary=profile.get("summary", ""),
                created_at=profile["createdAt"],
                published_at=profile.get("publishedAt", ""),
            )
            self._count("formatVersions")
        FormatVersion.objects.update(status="archived")
        FormatVersion.objects.filter(pk=index["active"]).update(status="active")

        drafts_dir = data_dir / "formats" / "drafts"
        for file in sorted(drafts_dir.glob("*.json")) if drafts_dir.is_dir() else []:
            raw = _read(file)
            if FormatDraft.objects.filter(pk=raw["id"]).exists():
                continue
            status = raw["status"]
            failed = status in ("queued", "running")
            FormatDraft.objects.create(
                id=raw["id"],
                status="failed" if failed else status,
                instruction=raw["instruction"],
                base_version=raw["baseVersion"],
                sample_hashes=raw.get("sampleHashes", []),
                error=INTERRUPTED if failed else raw.get("error", ""),
                proposed=raw.get("proposed"),
                rationale=raw.get("rationale", ""),
                warnings=raw.get("warnings", []),
                change_notes=raw.get("changeNotes", []),
            )
            self._count("formatDrafts")

    def _settings(self, data_dir: Path) -> None:
        file = data_dir / "settings.json"
        if file.is_file() and (tts := _read(file).get("tts")):
            VoiceSetting.objects.update_or_create(
                pk=1,
                defaults={k: tts[k] for k in ("provider", "engine", "voice", "speed") if k in tts},
            )
            self._count("voiceSettings")

    # ---- samples ----------------------------------------------------------------------------

    def _samples(self, data_dir: Path, videos_dir: Path) -> None:
        index_file = data_dir / "samples" / "index.json"
        if not index_file.is_file():
            return
        for raw in _read(index_file).get("samples", []):
            if Sample.objects.filter(hash=raw["hash"]).exists():
                continue
            name = Path(raw["relativePath"]).name
            relative = f"samples/{name}"
            self._copy(videos_dir / name, storage.root() / relative)
            frames = []
            frames_dir = data_dir / "samples" / raw["id"] / "frames"
            for frame in (
                sorted(frames_dir.glob("*.jpg"), key=lambda f: int(f.stem))
                if frames_dir.is_dir()
                else []
            ):
                target = f"samples/{raw['id']}/frames/{frame.name}"
                self._copy(frame, storage.root() / target)
                frames.append(target)
            interrupted = raw["status"] == "processing"
            sample = Sample.objects.create(
                id=raw["id"],
                file_name=raw["fileName"],
                relative_path=relative,
                hash=raw["hash"],
                size=raw["size"],
                status="failed" if interrupted else raw["status"],
                error=INTERRUPTED if interrupted else raw.get("error", ""),
                analysis=raw.get("analysis"),
                frame_files=frames,
            )
            Sample.objects.filter(pk=sample.pk).update(uploaded_at=_dt(raw.get("uploadedAt")))
            self._count("samples")

    # ---- projects ---------------------------------------------------------------------------

    def _projects(self, data_dir: Path) -> None:
        root = data_dir / "projects"
        for file in sorted(root.glob("*/project.json")) if root.is_dir() else []:
            raw = _read(file)
            if Project.objects.filter(pk=raw["id"]).exists():
                continue
            self._project(raw, file.parent)
            self._count("projects")

    def _project(self, raw: dict, folder: Path) -> None:
        pid = raw["id"]
        research = raw.get("research") or {"policy": "auto", "status": "skipped"}
        workflow = engine.start_workflow("marketing", "video_from_idea", pid, raw["idea"])
        project = Project.objects.create(
            id=pid,
            idea=raw["idea"],
            slug=raw.get("slug", pid),
            stage=raw["stage"],
            active_attempt_id=raw.get("activeAttemptId") or "",
            research_policy=research.get("policy", "auto"),
            research=research,
            format_version=raw.get("formatVersion") or "v1",
            workflow=workflow,
        )
        Project.objects.filter(pk=pid).update(
            created_at=_dt(raw["createdAt"]), updated_at=_dt(raw["updatedAt"])
        )
        for event in raw.get("events", []):
            row = ProjectEvent.objects.create(project=project, message=event["message"])
            ProjectEvent.objects.filter(pk=row.pk).update(at=_dt(event["at"]))

        for a in raw.get("attempts", []):
            interrupted = a["status"] in ("pending", "running")
            attempt = PlanAttempt.objects.create(
                id=a["id"],
                project=project,
                version=a["version"],
                mode=a["mode"],
                feedback=a.get("feedback", ""),
                source_post_id=a.get("sourcePostId", ""),
                status="failed" if interrupted else a["status"],
                variants=a.get("variants", []),
                error=INTERRUPTED if interrupted else a.get("error", ""),
                format_version=a.get("formatVersion") or project.format_version,
            )
            PlanAttempt.objects.filter(pk=attempt.pk).update(
                created_at=_dt(a["createdAt"]), updated_at=_dt(a["updatedAt"])
            )
            research_file = folder / "research" / f"{a['id']}.json"
            if research_file.is_file():
                ResearchRecord.objects.create(
                    project=project, attempt_id=a["id"], record=_read(research_file)
                )

        for p in raw.get("posts", []):
            self._post(project, p, folder)

        self._gates(project)
        if project.stage == "done":
            workflow.status = "completed"
            workflow.save(update_fields=["status", "updated_at"])

    def _post(self, project: Project, p: dict, folder: Path) -> None:
        def move(rel: str | None) -> str:
            """Copy ``renders/x`` from the old project folder to ``projects/<id>/renders/x``."""
            if not rel:
                return ""
            target = f"projects/{project.id}/{rel}"
            self._copy(folder / rel, storage.root() / target)
            return target

        interrupted = p["status"] in ("queued", "writing_spec", "synthesizing", "rendering")
        audio = p.get("audio")
        if audio:
            audio = [{**a, "file": f"cache/tts/{Path(a['file']).name}"} for a in audio]
        post = Post.objects.create(
            id=p["id"],
            project=project,
            attempt_id=p["attemptId"],
            variant=p["variant"],
            status="failed" if interrupted else p["status"],
            queued_reason=p.get("queuedReason", "generate"),
            progress=0 if interrupted else p.get("progress", 0),
            note="Dựng video thất bại." if interrupted else p.get("note", ""),
            error=INTERRUPTED if interrupted else p.get("error", ""),
            spec=p.get("spec"),
            audio=audio,
            voice=p.get("voice"),
            duration_sec=p.get("durationSec"),
            video_file=move(p.get("videoFile")),
            poster_file=move(p.get("posterFile")),
            srt_file=move(p.get("srtFile")),
            thumb_files=[move(f) for f in p.get("thumbFiles", [])],
            review=p.get("review"),
            accepted_dir=p.get("acceptedDir", ""),
            generation_attempt=p.get("generationAttempt", 1),
            format_version=p.get("formatVersion") or project.format_version,
        )
        Post.objects.filter(pk=post.pk).update(
            created_at=_dt(p["createdAt"]), updated_at=_dt(p["updatedAt"])
        )
        self._count("posts")

    def _gates(self, project: Project) -> None:
        """Re-create the pending human-review gates implied by the imported state."""
        wf = project.workflow
        for attempt in project.attempts.filter(status="done"):
            if not attempt.posts.exists() and project.active_attempt_id == attempt.id:
                gates.open_gate(
                    wf, "plan_review", attempt.id, title=f"Chọn phương án: {project.idea[:80]}"
                )
        for post in project.posts.filter(status="ready"):
            gates.open_gate(
                wf, "final_review", post.id, title=f"Duyệt video: {post.variant['title'][:80]}"
            )
        decided = {"approved": ReviewGate.Status.APPROVED, "rejected": ReviewGate.Status.REJECTED}
        for post in project.posts.filter(status__in=decided):
            gates.open_gate(wf, "final_review", post.id, title=post.variant["title"][:80])
            gates.resolve_gate(
                wf, "final_review", post.id, decided[post.status], decision=post.review
            )

    # ---- accepted output + audio cache --------------------------------------------------------

    def _accepted(self, accepted_dir: Path) -> None:
        if not accepted_dir.is_dir():
            return
        for folder in sorted(p for p in accepted_dir.iterdir() if p.is_dir()):
            target = storage.root() / "accepted" / folder.name
            if target.exists():
                continue
            self._count("acceptedDirs")
            if not self.opts["dry_run"]:
                shutil.copytree(folder, target)

    def _tts_cache(self, data_dir: Path) -> None:
        cache = data_dir / "cache" / "tts"
        if not cache.is_dir():
            return
        for file in cache.iterdir():
            if file.is_file() and file.suffix in {".wav", ".mp3", ".json"}:
                self._copy(file, storage.root() / "cache" / "tts" / file.name)
                self._count("ttsCacheFiles")
