"""Validación y guardado de imágenes capturadas."""

from __future__ import annotations

import io
from datetime import datetime, timezone

from PIL import Image, UnidentifiedImageError

from config import ALLOWED_FMT, DIRS, JPEG_QUALITY, MIN_PX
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
    label: str,
    index: int,
    source: str,
    query: str,
    url: str,
) -> bool:
    if store.duplicate(data):
        return False

    folder = DIRS[label]
    folder.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"{label}_{index:04d}_{stamp}{ext}"
    path = folder / filename

    try:
        path.write_bytes(data)
    except OSError:
        return False

    store.register(data)
    store.append(filename, label, source, query, url)
    return True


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
    return _save_file(data, ext, label, index, source, query, url)
