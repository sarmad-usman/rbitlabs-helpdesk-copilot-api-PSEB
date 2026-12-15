"""Validation rules for uploaded knowledge documents.

Pure Python (no web framework), so every rule can be unit tested directly.
Nothing is written to disk until ``validate_upload`` has accepted the file.

Status codes
------------
400  missing/unsafe filename, empty file, text that is not valid UTF-8
413  file larger than the configured limit
415  extension not allowed, declared content type does not match the extension,
     or the bytes do not look like the claimed type (spoofed file)
"""
from __future__ import annotations

import re
from dataclasses import dataclass

ALLOWED_TYPES: dict[str, set[str]] = {
    ".txt": {"text/plain", "application/octet-stream"},
    ".md": {"text/markdown", "text/x-markdown", "text/plain", "application/octet-stream"},
    ".pdf": {"application/pdf", "application/octet-stream"},
}
MAX_FILENAME_LENGTH = 255
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


class UploadRejected(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class ValidatedUpload:
    original_name: str   # safe display name (no directories, no control characters)
    suffix: str          # ".txt", ".md" or ".pdf"
    content: str         # extracted text stored for retrieval


def clean_filename(raw: str | None) -> str:
    """Return only the final path component, with control characters removed."""
    if not raw or not raw.strip():
        raise UploadRejected(400, "A file name is required")
    if "\x00" in raw:
        raise UploadRejected(400, "File name contains invalid characters")
    name = raw.replace("\\", "/").split("/")[-1]   # handles ../x and C:\dir\x
    name = _CONTROL_CHARS.sub("", name).strip()
    if not name or name in {".", ".."}:
        raise UploadRejected(400, "A file name is required")
    if len(name) > MAX_FILENAME_LENGTH:
        stem, dot, ext = name.rpartition(".")
        name = (stem[: MAX_FILENAME_LENGTH - len(ext) - 1] + dot + ext) if dot else name[:MAX_FILENAME_LENGTH]
    return name


def _suffix(name: str) -> str:
    dot = name.rfind(".")
    return name[dot:].lower() if dot > 0 else ""


def validate_upload(filename: str | None, content_type: str | None, data: bytes, max_bytes: int) -> ValidatedUpload:
    name = clean_filename(filename)

    suffix = _suffix(name)
    if suffix not in ALLOWED_TYPES:
        raise UploadRejected(415, "Only TXT, MD, and PDF files are accepted")

    if content_type:
        declared = content_type.split(";")[0].strip().lower()
        if declared not in ALLOWED_TYPES[suffix]:
            raise UploadRejected(415, f"Content type '{declared}' does not match a {suffix} file")

    if len(data) > max_bytes:
        raise UploadRejected(413, "File exceeds configured upload limit")
    if len(data) == 0:
        raise UploadRejected(400, "Uploaded file is empty")

    if suffix == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise UploadRejected(415, "File content is not a valid PDF")
        content = f"PDF document uploaded ({len(data)} bytes). Text extraction is not enabled in this demo."
        return ValidatedUpload(name, suffix, content)

    # .txt / .md must be plain UTF-8 text, not a renamed binary such as an .exe or .zip.
    if b"\x00" in data:
        raise UploadRejected(415, "File content looks binary, not text")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise UploadRejected(400, "Text files must use UTF-8 encoding") from None
    if not text.strip():
        raise UploadRejected(400, "Uploaded file contains no text")
    return ValidatedUpload(name, suffix, text)
