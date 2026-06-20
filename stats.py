#!/usr/bin/env python3
"""Estadísticas del dataset. Uso: python stats.py"""

from __future__ import annotations

import argparse
import csv
from collections import Counter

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


def source_breakdown() -> dict[str, Counter[str]]:
    by_label: dict[str, Counter[str]] = {label: Counter() for label in LABELS}
    if not METADATA.exists():
        return by_label
    with METADATA.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            label = row.get("label", "")
            source = row.get("source", "unknown") or "unknown"
            if label in by_label:
                by_label[label][source] += 1
    return by_label


def print_stats() -> None:
    from storage import store

    print("\n=== DATASET ===")
    print(f"  inbox (sin etiquetar): {store.inbox_count()} imagenes")
    for label in LABELS:
        print(f"  {label}: {count_images(label)} imagenes")
    print(f"  metadata.csv: {count_csv_rows()} filas")

    breakdown = source_breakdown()
    has_sources = any(breakdown[label] for label in LABELS)
    if has_sources:
        print("\n=== Por proveedor ===")
        for label in LABELS:
            if not breakdown[label]:
                continue
            parts = ", ".join(f"{src}={n}" for src, n in sorted(breakdown[label].items()))
            print(f"  {label}: {parts}")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Estadísticas del dataset")
    parser.parse_args()
    print_stats()


if __name__ == "__main__":
    main()
