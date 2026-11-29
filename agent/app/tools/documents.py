"""Turn uploaded files into text. Docling for PDF/Office/images, stdlib for text and e-mail."""

from __future__ import annotations

import asyncio
import email
import logging
import os
import tempfile
from email import policy

log = logging.getLogger(__name__)

DOCLING_EXT = {".pdf", ".docx", ".pptx", ".xlsx", ".html", ".htm", ".png", ".jpg", ".jpeg"}
TEXT_EXT = {".txt", ".md", ".csv", ".json"}
MAIL_EXT = {".eml"}
ALLOWED_EXT = DOCLING_EXT | TEXT_EXT | MAIL_EXT

_converter = None


def _docling_convert(path: str) -> str:
    global _converter
    if _converter is None:
        from docling.document_converter import DocumentConverter  # heavy import, load once

        _converter = DocumentConverter()
    result = _converter.convert(path)
    return result.document.export_to_markdown()


def _decode(data: bytes) -> str:
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _mail_to_text(data: bytes) -> str:
    msg = email.message_from_bytes(data, policy=policy.default)
    body = msg.get_body(preferencelist=("plain", "html"))
    text = body.get_content() if body else ""
    return f"Van: {msg.get('from', '')}\nOnderwerp: {msg.get('subject', '')}\nDatum: {msg.get('date', '')}\n\n{text}"


async def document_to_text(filename: str, data: bytes) -> str:
    ext = os.path.splitext(filename.lower())[1]
    if ext not in ALLOWED_EXT:
        raise ValueError(f"Bestandstype {ext or '(onbekend)'} wordt (nog) niet ondersteund.")
    if ext in TEXT_EXT:
        return _decode(data)
    if ext in MAIL_EXT:
        return _mail_to_text(data)

    # Docling wants a path. The upload is deleted straight after conversion.
    fd, path = tempfile.mkstemp(suffix=ext, prefix="sk-upload-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        return await asyncio.wait_for(asyncio.to_thread(_docling_convert, path), timeout=120)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
