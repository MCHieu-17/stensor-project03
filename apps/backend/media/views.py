"""Authenticated file serving from ``storage/`` with HTTP Range support (video seeking)."""

import re

from core import storage
from core.errors import NotFoundError
from django.http import FileResponse, HttpResponse
from org.permissions import has_role
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied

# ---- media -------------------------------------------------------------------------------------

# Served storage roots and the department that owns each (its members may read them).
MEDIA_ROOTS = {"projects/": "marketing", "accepted/": "marketing", "samples/": "marketing"}
MIME = {
    ".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm", ".mkv": "video/x-matroska",
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".srt": "text/plain; charset=utf-8", ".txt": "text/plain; charset=utf-8",
    ".md": "text/plain; charset=utf-8", ".json": "application/json; charset=utf-8",
}  # fmt: skip


def file_response(request, relative: str):
    """Serve a file from storage with HTTP Range support (needed for video seeking)."""
    clean = relative.replace("\\", "/").lstrip("/")
    owner = next((dept for root, dept in MEDIA_ROOTS.items() if clean.startswith(root)), None)
    if owner is None:
        raise NotFoundError("Not found.")
    if not has_role(request.user, owner):
        raise PermissionDenied(f"Bạn cần quyền thành viên của phòng {owner} để xem tệp này.")
    try:
        file = storage.path(clean)
    except ValueError as exc:
        raise NotFoundError("Not found.") from exc
    if not file.is_file():
        raise NotFoundError("Not found.")
    size = file.stat().st_size
    content_type = MIME.get(file.suffix.lower(), "application/octet-stream")
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", request.headers.get("Range", "").strip())
    if match and (match[1] or match[2]):
        if match[1]:
            start = int(match[1])
            end = min(int(match[2]) if match[2] else size - 1, size - 1)
        else:  # suffix range: last N bytes
            start, end = max(size - int(match[2]), 0), size - 1
        if start > end or start >= size:
            response = HttpResponse(status=416)
            response["Content-Range"] = f"bytes */{size}"
            return response
        handle = file.open("rb")
        handle.seek(start)
        length = end - start + 1
        response = FileResponse(_limited(handle, length), status=206, content_type=content_type)
        response["Content-Range"] = f"bytes {start}-{end}/{size}"
        response["Content-Length"] = str(length)
    else:
        response = FileResponse(file.open("rb"), content_type=content_type)
        response["Content-Length"] = str(size)
    response["Accept-Ranges"] = "bytes"
    response["Cache-Control"] = "private, no-cache"
    return response


def _limited(handle, remaining: int, chunk: int = 1 << 20):
    try:
        while remaining > 0:
            data = handle.read(min(chunk, remaining))
            if not data:
                break
            remaining -= len(data)
            yield data
    finally:
        handle.close()


@api_view(["GET"])
def media(request):
    return file_response(request, request.query_params.get("f", ""))
