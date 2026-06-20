"""Configuracion: scrape sin etiqueta -> inbox -> etiquetado manual -> fall/not_fall."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Rutas
DATASET = ROOT / "dataset"
INBOX = DATASET / "inbox"
DIRS = {
    "fall": DATASET / "fall",
    "not_fall": DATASET / "not_fall",
}
PEOPLE_QUERIES = ROOT / "queries" / "people.txt"
METADATA = DATASET / "metadata.csv"
HASHES = DATASET / ".hashes.json"

# Dataset
SCRAPE_TARGET = 200
LABELS = ("fall", "not_fall")
PENDING_LABEL = "pending"
SCRAPE_PROVIDERS = ("pexels", "pixabay", "shutterstock")

# Imagen
JPEG_QUALITY = 85
MIN_PX = 200
MAX_MB = 15
MAX_BYTES = MAX_MB * 1024 * 1024
ALLOWED_FMT = {"JPEG", "PNG"}
IMAGE_EXT = {".jpg", ".jpeg", ".png"}

# Scrapeo HTTP
SCRAPE_MAX_PER_QUERY = 30
SCRAPE_SLEEP = 0.3
SCRAPE_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
SCRAPE_VERIFY_SSL = os.getenv("SCRAPE_VERIFY_SSL", "false").lower() in ("1", "true", "yes")
