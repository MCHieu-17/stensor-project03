#!/usr/bin/env python3
"""Lập/cập nhật storage/audio/manifest.json cho nhạc nền (bgm) và hiệu ứng âm thanh (sfx).

Chỉ file có giấy phép rõ ràng mới được dùng. File mới thêm vào sẽ được ghi "CẦN XÁC MINH" và
agent sẽ BỎ QUA cho tới khi bạn sửa trường "license" (ví dụ "CC0", "đã mua – Epidemic Sound").

Cách đặt tên giúp đoán thể loại: bgm "calm-ten-bai.mp3" → mood "calm"; sfx "whoosh-1.wav" → kind "whoosh".

    python3 scripts/audio_manifest.py            # quét storage/audio và in bảng
    python3 scripts/audio_manifest.py --root /đường/dẫn/storage
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg"}
UNVERIFIED = "CẦN XÁC MINH"
GUESS = {"bgm": ("mood", "calm"), "sfx": ("kind", "whoosh")}


def scan(root: Path) -> dict[str, list[dict]]:
    manifest_file = root / "audio" / "manifest.json"
    known: dict[str, list[dict]] = {"bgm": [], "sfx": []}
    if manifest_file.is_file():
        data = json.loads(manifest_file.read_text("utf-8"))
        known = {k: list(data.get(k, [])) for k in known}
    for group, (tag_key, default_tag) in GUESS.items():
        listed = {e.get("file") for e in known[group]}
        folder = root / "audio" / group
        for path in sorted(folder.glob("*")) if folder.is_dir() else []:
            rel = f"audio/{group}/{path.name}"
            if path.suffix.lower() not in EXTENSIONS or rel in listed:
                continue
            tag = path.stem.split("-")[0].lower() or default_tag
            known[group].append({"id": path.stem, "file": rel, tag_key: tag, "license": UNVERIFIED, "source": ""})
        known[group] = [e for e in known[group] if (root / e["file"]).is_file()]  # drop deleted files
    return known


def usable(entry: dict) -> bool:
    text = str(entry.get("license", "")).strip()
    return bool(text) and UNVERIFIED.lower() not in text.lower()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default="storage", help="thư mục storage (mặc định: ./storage)")
    args = parser.parse_args()
    root = Path(args.root)
    manifest = scan(root)
    out = root / "audio" / "manifest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", "utf-8")
    pending = 0
    for group, entries in manifest.items():
        print(f"\n{group.upper()} ({len(entries)} file)")
        for e in entries:
            ok = usable(e)
            pending += not ok
            tag = e.get("mood") or e.get("kind")
            print(f"  {'dùng được' if ok else 'BỊ BỎ QUA':<10} {e['file']}  [{tag}]  giấy phép: {e.get('license') or '(trống)'}")
    print(f"\nĐã ghi {out}")
    if pending:
        print(f'{pending} file chưa rõ giấy phép: mở file trên, sửa "license" cho đúng nguồn rồi chạy lại để kiểm tra.')


if __name__ == "__main__":
    main()
