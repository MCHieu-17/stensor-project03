"""Safe access to the shared ``storage/`` volume."""

from __future__ import annotations

from pathlib import Path


class Storage:
    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()

    def path(self, *parts: str, create_parent: bool = False) -> Path:
        """Resolve ``parts`` under the root; refuse anything that escapes it."""
        target = self.root.joinpath(*parts).resolve()
        if target != self.root and self.root not in target.parents:
            raise ValueError(f"path escapes storage root: {'/'.join(parts)}")
        if create_parent:
            target.parent.mkdir(parents=True, exist_ok=True)
        return target

    def dir(self, *parts: str) -> Path:
        target = self.path(*parts)
        target.mkdir(parents=True, exist_ok=True)
        return target

    def relative(self, file: Path) -> str:
        """Path stored in the DB: relative to the root, with forward slashes."""
        return file.resolve().relative_to(self.root).as_posix()
