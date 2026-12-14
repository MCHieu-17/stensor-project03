"""Copy an approved video into ``storage/accepted/<date>_<slug>/`` with everything needed to post it."""

import json
import shutil

from core import storage
from core.utils import slugify
from django.utils import timezone

from ..models import Post, Project
from . import formats

PLATFORM_LABEL = {"tiktok": "TikTok", "reels": "Instagram Reels", "shorts": "YouTube Shorts"}


def normalize_hashtags(tags: list[str]) -> list[str]:
    out: list[str] = []
    for tag in tags:
        clean = "#" + "".join(ch for ch in tag.strip().lstrip("#") if ch.isalnum() or ch == "_")
        if len(clean) > 1 and clean not in out:
            out.append(clean)
    return out


def _unique_dir(base: str) -> str:
    name = base
    for i in range(2, 50):
        if not storage.path("accepted", name).exists():
            return name
        name = f"{base}-{i}"
    return name


def publish_post(project: Project, post: Post) -> str:
    """Returns the folder name created under ``accepted/``."""
    from core.errors import DomainError

    if not post.video_file:
        raise DomainError("Post chưa có video để duyệt.")
    variant = post.variant
    now = timezone.localtime()
    name = _unique_dir(f"{now:%Y-%m-%d}_{slugify(variant['title'])}-{post.id[-4:]}")
    target = storage.path("accepted", name)
    target.mkdir(parents=True, exist_ok=True)

    for source, dest in (
        (post.video_file, "video.mp4"),
        (post.poster_file, "thumbnail.jpg"),
        (post.srt_file, "subtitles.srt"),
    ):
        if source and storage.path(source).is_file():
            shutil.copyfile(storage.path(source), target / dest)

    hashtags = normalize_hashtags(variant.get("hashtags", []))
    (target / "description.txt").write_text(
        f"{variant['caption']}\n\n{' '.join(hashtags)}\n", encoding="utf-8"
    )
    outline = "\n".join(
        f"{i}. **{c['label']}** — {c['narration']}" for i, c in enumerate(variant["outline"], 1)
    )
    (target / "caption.md").write_text(
        f"# {variant['title']}\n\n"
        f"**Nền tảng:** {PLATFORM_LABEL.get(variant['platform'], variant['platform'])}\n"
        f"**Hook:** {variant['hook']}\n**Góc tiếp cận:** {variant['angle']}\n"
        f"**Thời lượng:** {round(post.duration_sec or 0)} giây\n\n"
        f"## Caption\n\n{variant['caption']}\n\n{' '.join(hashtags)}\n\n## Dàn ý\n\n{outline}\n\n---\n"
        f"Được duyệt lúc {now.isoformat()} · project: {project.id} · post: {post.id}\n",
        encoding="utf-8",
    )
    profile = formats.resolve_profile(post.format_version or project.format_version)
    metadata = {
        "publishedAt": now.isoformat(),
        "projectId": project.id,
        "postId": post.id,
        "idea": project.idea,
        "platform": variant["platform"],
        "title": variant["title"],
        "hook": variant["hook"],
        "caption": variant["caption"],
        "hashtags": hashtags,
        "durationSec": post.duration_sec,
        "variant": variant,
        "spec": post.spec,
        "voice": post.voice,
        "audio": post.audio,
        "assets": {
            "video": "video.mp4",
            "thumbnail": "thumbnail.jpg",
            "subtitles": "subtitles.srt",
            "description": "description.txt",
        },
        "review": post.review,
        "format": {
            "version": profile["id"],
            "checksum": formats.checksum(profile),
            "profile": profile,
        },
    }
    (target / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return name
