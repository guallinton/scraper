"""Persistencia: hashes MD5 y metadata.csv."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from config import DIRS, HASHES, METADATA

CSV_FIELDS = ("filename", "label", "source", "query", "url", "date")
IMAGE_EXT = {".jpg", ".jpeg", ".png"}


class Store:
    def __init__(self) -> None:
        self._hashes: set[str] = self._load_hashes()

    @staticmethod
    def _load_hashes() -> set[str]:
        if not HASHES.exists():
            return set()
        try:
            return set(json.loads(HASHES.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            return set()

    @staticmethod
    def digest(data: bytes) -> str:
        return hashlib.md5(data).hexdigest()

    def duplicate(self, data: bytes) -> bool:
        return self.digest(data) in self._hashes

    def register(self, data: bytes) -> None:
        self._hashes.add(self.digest(data))

    def count(self, label: str) -> int:
        folder = DIRS[label]
        on_disk = (
            sum(1 for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXT)
            if folder.exists()
            else 0
        )
        in_csv = 0
        if METADATA.exists():
            with METADATA.open(encoding="utf-8") as fh:
                in_csv = sum(1 for row in csv.DictReader(fh) if row.get("label") == label)
        return max(on_disk, in_csv)

    def append(
        self,
        filename: str,
        label: str,
        source: str,
        query: str,
        url: str,
    ) -> None:
        METADATA.parent.mkdir(parents=True, exist_ok=True)
        is_new = not METADATA.exists()
        with METADATA.open("a", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
            if is_new:
                writer.writeheader()
            writer.writerow({
                "filename": filename,
                "label": label,
                "source": source,
                "query": query,
                "url": url,
                "date": datetime.now(timezone.utc).isoformat(),
            })

    def flush(self) -> None:
        HASHES.parent.mkdir(parents=True, exist_ok=True)
        HASHES.write_text(
            json.dumps(sorted(self._hashes), indent=2),
            encoding="utf-8",
        )


# Instancia global
store = Store()
