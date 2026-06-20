"""Validación y guardado de imágenes descargadas."""

from __future__ import annotations

import io
from datetime import datetime, timezone

from PIL import Image, UnidentifiedImageError

from config import ALLOWED_FMT, DIRS, INBOX, JPEG_QUALITY, MIN_PX, PENDING_LABEL
from storage import store


def _normalize(data: bytes) -> tuple[bytes, str] | None:
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            width, height = img.size
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_FMT or width < MIN_PX or height < MIN_PX:
                return None
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            ext = ".jpg" if fmt == "JPEG" else ".png"
            out = io.BytesIO()
            img.save(
                out,
                format="JPEG" if fmt == "JPEG" else "PNG",
                quality=JPEG_QUALITY if fmt == "JPEG" else None,
            )
            return out.getvalue(), ext
    except (UnidentifiedImageError, OSError, ValueError):
        return None


def _save_file(
    data: bytes,
    ext: str,
    folder,
    name_prefix: str,
    index: int,
    label: str,
    source: str,
    query: str,
    url: str,
) -> bool:
    if store.duplicate(data):
        return False

    folder.mkdir(parents=True, exist_ok=True)

    store._save_seq += 1
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"{name_prefix}_{index:04d}_{stamp}_{store._save_seq:04d}{ext}"
    path = folder / filename

    try:
        path.write_bytes(data)
    except OSError:
        return False

    store.register(data)
    store.append(filename, label, source, query, url)
    return True


def save_inbox(
    raw: bytes,
    index: int,
    source: str,
    query: str,
    url: str = "",
) -> bool:
    normalized = _normalize(raw)
    if normalized is None:
        return False
    data, ext = normalized
    return _save_file(
        data, ext, INBOX, "inbox", index, PENDING_LABEL, source, query, url
    )


def process_bytes(
    raw: bytes,
    label: str,
    index: int,
    source: str,
    query: str,
    url: str = "",
) -> bool:
    normalized = _normalize(raw)
    if normalized is None:
        return False

    data, ext = normalized
    folder = DIRS[label]
    return _save_file(data, ext, folder, label, index, label, source, query, url)
