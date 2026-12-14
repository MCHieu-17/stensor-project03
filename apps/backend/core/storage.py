"""Access to the shared ``storage/`` volume (same layout the agents write to)."""

from pathlib import Path

from django.conf import settings


def root() -> Path:
    return Path(settings.STORAGE_ROOT).resolve()


def path(*parts: str) -> Path:
    """Resolve under the storage root; refuse anything that escapes it."""
    base = root()
    target = base.joinpath(*parts).resolve()
    if target != base and base not in target.parents:
        raise ValueError(f"path escapes storage root: {'/'.join(parts)}")
    return target


def relative(file: Path) -> str:
    return file.resolve().relative_to(root()).as_posix()
