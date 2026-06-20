"""Empaqueta dataset/ en dataset.rar (backup + trazabilidad)."""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from config import DATASET, DIRS, HASHES, IMAGE_EXT, INBOX, METADATA, ROOT

DATASET_RAR = ROOT / "dataset.rar"

RAR_PATHS = (
    Path(r"C:\Program Files\WinRAR\Rar.exe"),
    Path(r"C:\Program Files (x86)\WinRAR\Rar.exe"),
)


def find_rar() -> Path | None:
    for candidate in RAR_PATHS:
        if candidate.is_file():
            return candidate
    found = shutil.which("rar")
    return Path(found) if found else None


def _count_folder(folder: Path) -> int:
    if not folder.exists():
        return 0
    return sum(1 for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXT)


def _count_images(label: str) -> int:
    return _count_folder(DIRS[label])


def _write_pack_info() -> None:
    """Resumen de trazabilidad incluido dentro del RAR."""
    counts = {label: _count_images(label) for label in DIRS}
    counts["inbox"] = _count_folder(INBOX)
    meta_rows = 0
    if METADATA.exists():
        with METADATA.open(encoding="utf-8") as fh:
            meta_rows = sum(1 for _ in csv.DictReader(fh))

    hash_count = 0
    if HASHES.exists():
        hash_count = len(json.loads(HASHES.read_text(encoding="utf-8")))

    info = {
        "packaged_at": datetime.now(timezone.utc).isoformat(),
        "images": counts,
        "total_images": sum(counts.values()),
        "metadata_rows": meta_rows,
        "hash_count": hash_count,
        "traceability": {
            "metadata.csv": "filename, label, source, query, url, date",
            ".hashes.json": "MD5 de cada imagen (auditoría de duplicados)",
            "pack_info.json": "resumen de este empaquetado",
        },
    }
    (DATASET / "pack_info.json").write_text(
        json.dumps(info, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def package_dataset() -> Path:
    """Crea o reemplaza dataset.rar con todo el contenido de dataset/."""
    rar = find_rar()
    if rar is None:
        raise RuntimeError(
            "WinRAR no encontrado. Instalá WinRAR o agregá Rar.exe al PATH."
        )

    DATASET.mkdir(parents=True, exist_ok=True)
    INBOX.mkdir(parents=True, exist_ok=True)
    for folder in DIRS.values():
        folder.mkdir(parents=True, exist_ok=True)

    _write_pack_info()

    if DATASET_RAR.exists():
        try:
            DATASET_RAR.unlink()
        except PermissionError as exc:
            raise RuntimeError(
                f"{DATASET_RAR.name} esta abierto en otro programa — cerralo e intenta de nuevo"
            ) from exc

    cmd = [str(rar), "a", "-r", "-m5", "-idq", str(DATASET_RAR.name), "dataset"]
    result = subprocess.run(
        cmd,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(f"Error creando dataset.rar: {detail or 'código ' + str(result.returncode)}")

    return DATASET_RAR


def main() -> None:
    path = package_dataset()
    size_mb = path.stat().st_size / (1024 * 1024)
    print(f"Empaquetado: {path} ({size_mb:.1f} MB)")


if __name__ == "__main__":
    main()
