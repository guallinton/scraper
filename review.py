#!/usr/bin/env python3
"""
Revisar y limpiar el dataset.

Uso:
  python review.py sync                              # reconstruir metadata.csv y hashes
  python review.py move fall not_fall img1.jpg ...   # mover imágenes a otra clase
  python review.py delete fall img1.jpg ...          # borrar imágenes
  python review.py open fall                           # abrir carpeta en el explorador
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from config import DIRS, HASHES, LABELS, METADATA

IMAGE_EXT = {".jpg", ".jpeg", ".png"}
CSV_FIELDS = ("filename", "label", "source", "query", "url", "date")


def _digest(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def sync_from_disk() -> None:
    """Regenera metadata.csv y .hashes.json según los archivos que quedan."""
    rows: list[dict[str, str]] = []
    old_rows: dict[str, dict[str, str]] = {}

    if METADATA.exists():
        with METADATA.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                old_rows[row["filename"]] = row

    hashes: set[str] = set()

    for label in LABELS:
        folder = DIRS[label]
        if not folder.exists():
            continue
        for path in sorted(folder.iterdir()):
            if path.suffix.lower() not in IMAGE_EXT:
                continue
            hashes.add(_digest(path))
            if path.name in old_rows:
                row = dict(old_rows[path.name])
                row["label"] = label
                rows.append(row)
            else:
                rows.append({
                    "filename": path.name,
                    "label": label,
                    "source": "manual",
                    "query": "",
                    "url": "",
                    "date": "",
                })

    METADATA.parent.mkdir(parents=True, exist_ok=True)
    with METADATA.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    HASHES.write_text(json.dumps(sorted(hashes), indent=2), encoding="utf-8")

    for label in LABELS:
        n = sum(1 for r in rows if r["label"] == label)
        print(f"  {label}: {n} imágenes")
    print(f"  metadata.csv: {len(rows)} filas")


def move_files(from_label: str, to_label: str, filenames: list[str]) -> None:
    src_dir = DIRS[from_label]
    dst_dir = DIRS[to_label]
    dst_dir.mkdir(parents=True, exist_ok=True)
    moved = 0
    for name in filenames:
        src = src_dir / name
        dst = dst_dir / name
        if not src.exists():
            print(f"  no encontrado: {name}")
            continue
        if dst.exists():
            print(f"  ya existe en {to_label}: {name}")
            continue
        src.rename(dst)
        print(f"  movido: {name} → {to_label}/")
        moved += 1
    print(f"\n{moved} archivo(s) movido(s). Sincronizando…")
    sync_from_disk()


def delete_files(label: str, filenames: list[str]) -> None:
    folder = DIRS[label]
    removed = 0
    for name in filenames:
        path = folder / name
        if path.exists():
            path.unlink()
            print(f"  borrado: {name}")
            removed += 1
        else:
            print(f"  no encontrado: {name}")
    print(f"\n{removed} archivo(s) eliminado(s). Sincronizando…")
    sync_from_disk()


def open_folder(label: str) -> None:
    folder = DIRS[label].resolve()
    folder.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(folder)  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.run(["open", str(folder)], check=False)
    else:
        subprocess.run(["xdg-open", str(folder)], check=False)
    print(f"Abrí: {folder}")
    print("Borrá las imágenes incorrectas y después ejecutá: python review.py sync")


def main() -> None:
    parser = argparse.ArgumentParser(description="Limpiar dataset fall/not_fall")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("sync", help="Reconstruir metadata y hashes desde disco")

    p_move = sub.add_parser("move", help="Mover imágenes a otra clase")
    p_move.add_argument("from_label", choices=LABELS)
    p_move.add_argument("to_label", choices=LABELS)
    p_move.add_argument("files", nargs="+", help="Nombres de archivo")

    p_del = sub.add_parser("delete", help="Borrar imágenes por nombre")
    p_del.add_argument("label", choices=LABELS)
    p_del.add_argument("files", nargs="+", help="Nombres de archivo")

    p_open = sub.add_parser("open", help="Abrir carpeta en el explorador")
    p_open.add_argument("label", choices=LABELS)

    args = parser.parse_args()

    if args.cmd == "sync":
        print("\nSincronizando dataset…")
        sync_from_disk()
    elif args.cmd == "move":
        if args.from_label == args.to_label:
            print("Error: from_label y to_label deben ser distintos")
            sys.exit(1)
        move_files(args.from_label, args.to_label, args.files)
    elif args.cmd == "delete":
        delete_files(args.label, args.files)
    elif args.cmd == "open":
        open_folder(args.label)


if __name__ == "__main__":
    main()
