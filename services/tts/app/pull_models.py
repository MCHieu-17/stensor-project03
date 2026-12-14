"""Download the weights used by the local TTS engines.

Usage:
    python -m app.pull_models                # all engines
    python -m app.pull_models vieneu aligner # a subset

Weights land in ``$MODELS_DIR/hf`` (mounted from ./data/models/tts).
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Dict, List

from .config import MODELS_DIR, ensure_dirs

REPOS: Dict[str, List[str]] = {
    "vieneu": [
        "pnnbao-ump/VieNeu-TTS-v3-Turbo",
        "OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano",
    ],
    "zerotts": ["zeroweight-ai/ZeroTTS"],
    "omnivoice": [os.getenv("OMNIVOICE_MODEL", "k2-fsa/OmniVoice")],
    "aligner": [f"Systran/faster-whisper-{os.getenv('WHISPER_MODEL', 'small')}"],
}


def human(size: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f}{unit}"
        size /= 1024
    return f"{size:.1f}TB"


def directory_size(path: Path) -> int:
    total = 0
    for root, dirs, files in os.walk(path):
        # HF hub snapshots are symlinks into ../blobs; following them double-counts.
        dirs[:] = [name for name in dirs if not os.path.islink(os.path.join(root, name))]
        for name in files:
            full = os.path.join(root, name)
            if os.path.islink(full):
                continue
            try:
                total += os.path.getsize(full)
            except OSError:
                pass
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Tải weights cho TTS sidecar")
    parser.add_argument(
        "engines",
        nargs="*",
        default=list(REPOS),
        help=f"engine cần tải: {', '.join(REPOS)}",
    )
    args = parser.parse_args()

    from huggingface_hub import snapshot_download

    ensure_dirs()
    cache = MODELS_DIR / "hf" / "hub"
    cache.mkdir(parents=True, exist_ok=True)

    selected: List[str] = [name for name in (args.engines or list(REPOS)) if name in REPOS]
    unknown = [name for name in args.engines if name not in REPOS]
    if unknown:
        raise SystemExit(f"engine không hợp lệ: {', '.join(unknown)}")

    for engine in selected:
        for repo in REPOS[engine]:
            print(f"\n== {engine}: {repo}")
            path = snapshot_download(repo_id=repo, cache_dir=str(cache))
            print(f"   -> {path}")

    print(f"\nTổng dung lượng cache: {human(directory_size(cache))}")
    print(f"Cache: {cache}")


if __name__ == "__main__":
    main()
