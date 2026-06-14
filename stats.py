#!/usr/bin/env python3
"""Estadísticas del dataset. Uso: python stats.py"""

from __future__ import annotations

import csv

from config import DIRS, METADATA, LABELS

IMAGE_EXT = {".jpg", ".jpeg", ".png"}


def count_images(label: str) -> int:
    folder = DIRS[label]
    if not folder.exists():
        return 0
    return sum(1 for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXT)


def count_csv_rows() -> int:
    if not METADATA.exists():
        return 0
    with METADATA.open(encoding="utf-8") as fh:
        return sum(1 for _ in csv.DictReader(fh))


def main() -> None:
    print("\n=== DATASET ===")
    for label in LABELS:
        print(f"  {label}: {count_images(label)} imágenes")
    print(f"  metadata.csv: {count_csv_rows()} filas\n")


if __name__ == "__main__":
    main()
