"""Persistencia: hashes MD5 y metadata.csv."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from config import DIRS, HASHES, IMAGE_EXT, INBOX, METADATA, PENDING_LABEL

CSV_FIELDS = ("filename", "label", "source", "query", "url", "date")


class Store:
    def __init__(self) -> None:
        self._hashes: set[str] = self._load_hashes()
        self._save_seq = 0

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

    @staticmethod
    def _count_folder(folder: Path) -> int:
        if not folder.exists():
            return 0
        return sum(1 for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXT)

    def disk_count(self, label: str) -> int:
        return self._count_folder(DIRS[label])

    def inbox_count(self) -> int:
        return self._count_folder(INBOX)

    def count(self, label: str) -> int:
        return self.disk_count(label)

    def list_inbox_files(self) -> list[Path]:
        if not INBOX.exists():
            return []
        return sorted(
            p for p in INBOX.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXT
        )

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

    def read_rows(self) -> list[dict[str, str]]:
        if not METADATA.exists():
            return []
        with METADATA.open(encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    def write_rows(self, rows: list[dict[str, str]]) -> None:
        METADATA.parent.mkdir(parents=True, exist_ok=True)
        with METADATA.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(rows)

    def row_for(self, filename: str) -> dict[str, str] | None:
        for row in self.read_rows():
            if row.get("filename") == filename:
                return row
        return None

    def remove_row(self, filename: str) -> None:
        rows = [r for r in self.read_rows() if r.get("filename") != filename]
        self.write_rows(rows)

    def update_row(self, old_filename: str, new_filename: str, new_label: str) -> None:
        rows = self.read_rows()
        for row in rows:
            if row.get("filename") == old_filename:
                row["filename"] = new_filename
                row["label"] = new_label
        self.write_rows(rows)

    def flush(self) -> None:
        HASHES.parent.mkdir(parents=True, exist_ok=True)
        HASHES.write_text(
            json.dumps(sorted(self._hashes), indent=2),
            encoding="utf-8",
        )


store = Store()
