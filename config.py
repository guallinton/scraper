"""Configuración central del pipeline fall / not_fall."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent

# ── Rutas ────────────────────────────────────────────────────────────────────
DATASET = ROOT / "dataset"
DIRS = {
    "fall": DATASET / "fall",
    "not_fall": DATASET / "not_fall",
}
VIDEOS = ROOT / "videos"
VIDEO_CACHE = VIDEOS / "cache"
METADATA = DATASET / "metadata.csv"
HASHES = DATASET / ".hashes.json"

# ── Objetivo ─────────────────────────────────────────────────────────────────
TARGET = 150          # imágenes por clase → 300 total
LABELS = ("fall", "not_fall")

# ── Captura CCTV ─────────────────────────────────────────────────────────────
FRAME_INTERVAL = 2.0
CAPTURE_MAX_WIDTH = 1280
CAPTURE_MAX_HEIGHT = 720
JPEG_QUALITY = 85

# ── Imagen (validación al guardar) ───────────────────────────────────────────
MIN_PX = 200
MAX_MB = 15
MAX_BYTES = MAX_MB * 1024 * 1024
ALLOWED_FMT = {"JPEG", "PNG"}
IMAGE_EXT = {".jpg", ".jpeg", ".png"}
