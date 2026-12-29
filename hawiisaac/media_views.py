"""Range-capable static file serving for local media.

Django's built-in ``serve`` view ignores Range requests, which breaks
progressive playback/seeking in mobile video players (ExoPlayer/AVPlayer).
This view serves files from a fixed document root with single-range
support (206 Partial Content) and path-traversal protection.
"""
import mimetypes
import os
import re
from pathlib import Path

from django.http import Http404, HttpResponse, StreamingHttpResponse
from django.utils.http import http_date

_RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")


def _file_iterator(file_obj, start, length, chunk_size=65536):
    file_obj.seek(start)
    remaining = length
    try:
        while remaining > 0:
            chunk = file_obj.read(min(chunk_size, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk
    finally:
        file_obj.close()


def range_serve(request, path, document_root):
    root = Path(document_root).resolve()
    target = (root / path).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise Http404("File not found")

    size = target.stat().st_size
    content_type, encoding = mimetypes.guess_type(str(target))
    content_type = content_type or "application/octet-stream"

    start, end = 0, size - 1
    status = 200
    range_header = request.headers.get("Range", "").strip()
    if range_header:
        match = _RANGE_RE.match(range_header)
        if match and (match.group(1) or match.group(2)):
            if match.group(1) == "":
                # Suffix range: last N bytes
                suffix = int(match.group(2))
                if suffix <= 0:
                    return _range_not_satisfiable(size)
                start = max(size - suffix, 0)
            else:
                start = int(match.group(1))
                if match.group(2):
                    end = min(int(match.group(2)), size - 1)
            if start > end or start >= size:
                return _range_not_satisfiable(size)
            status = 206

    length = end - start + 1
    headers = {
        "Content-Type": content_type,
        "Content-Length": str(length),
        "Accept-Ranges": "bytes",
        "Content-Disposition": f'inline; filename="{target.name}"',
        "Last-Modified": http_date(target.stat().st_mtime),
    }
    if encoding:
        headers["Content-Encoding"] = encoding
    if status == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"

    if request.method == "HEAD":
        response = HttpResponse(status=status)
        for key, value in headers.items():
            response[key] = value
        return response

    file_obj = open(target, "rb")
    response = StreamingHttpResponse(
        _file_iterator(file_obj, start, length), status=status
    )
    for key, value in headers.items():
        response[key] = value
    return response


def _range_not_satisfiable(size):
    response = HttpResponse(status=416)
    response["Content-Range"] = f"bytes */{size}"
    response["Accept-Ranges"] = "bytes"
    return response
