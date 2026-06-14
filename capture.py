#!/usr/bin/env python3
"""
Captura frames de video CCTV para el dataset fall / not_fall.

Liviano: OpenCV + yt-dlp. Sin modelos de IA en la captura.

Uso:
  python capture.py --interactive --video URL_O_ARCHIVO
  python capture.py --label fall --auto
  python capture.py --label not_fall --video clip.mp4 --interval 3 --target 50
  python capture.py --label fall --video fall.mp4 --start 90 --end 120
"""

from __future__ import annotations

import argparse
import io
import sys
import tempfile
from pathlib import Path

import cv2
from PIL import Image
from tqdm import tqdm

from config import (
    CAPTURE_MAX_HEIGHT,
    CAPTURE_MAX_WIDTH,
    DIRS,
    FRAME_INTERVAL,
    JPEG_QUALITY,
    LABELS,
    TARGET,
    VIDEOS,
    VIDEO_CACHE,
)
from download import process_bytes
from package import package_dataset
from storage import store


def _ydl_opts(**extra) -> dict:
    """Opciones yt-dlp (incl. bypass SSL en entornos con certificados rotos)."""
    opts = {
        "format": "best[height<=720][ext=mp4]/best[height<=720]/best",
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "nocheckcertificate": True,
    }
    opts.update(extra)
    return opts


def _parse_video_line(line: str) -> tuple[str, float, float | None] | None:
    """Parsea 'URL [inicio_seg fin_seg]' desde videos/{label}.txt."""
    parts = line.split()
    if not parts:
        return None
    url = parts[0]
    start = float(parts[1]) if len(parts) > 1 else 0.0
    end = float(parts[2]) if len(parts) > 2 else None
    return url, start, end


def _load_video_list(label: str) -> list[tuple[str, float, float | None]]:
    path = VIDEOS / f"{label}.txt"
    if not path.exists():
        return []
    entries: list[tuple[str, float, float | None]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parsed = _parse_video_line(line)
        if parsed:
            entries.append(parsed)
    return entries


def _resolve_video(url_or_path: str) -> Path:
    """YouTube/stream → mp4 local en cache. Archivo local → tal cual."""
    candidate = Path(url_or_path)
    if candidate.exists():
        return candidate.resolve()

    if "youtube.com" in url_or_path or "youtu.be" in url_or_path:
        try:
            import yt_dlp
        except ImportError as exc:
            raise RuntimeError("Instalá yt-dlp: pip install yt-dlp") from exc

        VIDEO_CACHE.mkdir(parents=True, exist_ok=True)
        opts = _ydl_opts(outtmpl=str(VIDEO_CACHE / "%(id)s.%(ext)s"))
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url_or_path, download=True)
            cached = VIDEO_CACHE / f"{info['id']}.{info.get('ext', 'mp4')}"
            if cached.exists():
                return cached
            # yt-dlp a veces usa otro nombre de extensión
            matches = list(VIDEO_CACHE.glob(f"{info['id']}.*"))
            if matches:
                return matches[0]
            raise RuntimeError(f"No se pudo descargar: {url_or_path}")

    # URL directa (mp4, m3u8, rtsp…)
    if url_or_path.startswith("http"):
        try:
            import yt_dlp
        except ImportError as exc:
            raise RuntimeError("Para streams HTTP instalá yt-dlp: pip install yt-dlp") from exc

        VIDEO_CACHE.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            suffix=".mp4", delete=False, dir=VIDEO_CACHE
        ) as tmp:
            tmp_path = Path(tmp.name)

        opts = _ydl_opts(outtmpl=str(tmp_path))
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url_or_path])
        if tmp_path.exists() and tmp_path.stat().st_size > 0:
            return tmp_path
        raise RuntimeError(f"No se pudo obtener stream: {url_or_path}")

    raise FileNotFoundError(f"No existe: {url_or_path}")


def _frame_to_jpeg(frame) -> bytes | None:
    height, width = frame.shape[:2]
    scale = min(
        1.0,
        CAPTURE_MAX_WIDTH / width if width else 1.0,
        CAPTURE_MAX_HEIGHT / height if height else 1.0,
    )
    if scale < 1.0:
        frame = cv2.resize(
            frame,
            (int(width * scale), int(height * scale)),
            interpolation=cv2.INTER_AREA,
        )

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="JPEG", quality=JPEG_QUALITY)
    return buf.getvalue()


def _save_frame(
    frame,
    label: str,
    source: str,
    query: str,
    url: str,
) -> bool:
    data = _frame_to_jpeg(frame)
    if data is None:
        return False
    index = store.count(label)
    return process_bytes(data, label, index, source, query, url)


def capture_auto(
    video_path: Path,
    label: str,
    target: int,
    interval: float,
    start_sec: float,
    end_sec: float | None,
    query: str,
) -> int:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"  Error: no se pudo abrir {video_path}")
        return 0

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    start_frame = int(start_sec * fps)
    end_frame = int(end_sec * fps) if end_sec is not None else total_frames

    if start_frame > 0:
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

    step = max(1, int(interval * fps))
    done = store.count(label)
    saved = 0
    pos = start_frame

    bar = tqdm(total=target, initial=0, desc=label, unit="frame")

    while done < target and pos < end_frame:
        cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
        ok, frame = cap.read()
        if not ok:
            break

        if _save_frame(frame, label, "cctv", query, str(video_path)):
            done += 1
            saved += 1
            bar.update(1)

        pos += step

    cap.release()
    bar.close()
    return saved


def capture_interactive(video_path: Path, default_label: str, query: str) -> None:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"Error: no se pudo abrir {video_path}")
        sys.exit(1)

    label = default_label
    print("\nControles:")
    print("  F = guardar como fall")
    print("  N = guardar como not_fall")
    print("  D = avanzar 1 s | A = retroceder 1 s")
    print("  ESPACIO = saltar 2 s")
    print("  Q = salir\n")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    pos = 0

    while True:
        cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
        ok, frame = cap.read()
        if not ok:
            print("Fin del video.")
            break

        sec = pos / fps
        overlay = frame.copy()
        cv2.putText(
            overlay,
            f"{label} | {sec:.1f}s | fall={store.count('fall')} not_fall={store.count('not_fall')}",
            (12, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 0),
            2,
        )
        cv2.imshow("CCTV capture (Q=salir)", overlay)
        key = cv2.waitKey(0) & 0xFF

        if key in (ord("q"), ord("Q"), 27):
            break
        if key in (ord("f"), ord("F")):
            label = "fall"
            if _save_frame(frame, label, "cctv", query, str(video_path)):
                print(f"  guardado fall #{store.count('fall')}")
        elif key in (ord("n"), ord("N")):
            label = "not_fall"
            if _save_frame(frame, label, "cctv", query, str(video_path)):
                print(f"  guardado not_fall #{store.count('not_fall')}")
        elif key in (ord("d"), ord("D")):
            pos = min(pos + int(fps), int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or pos))
        elif key in (ord("a"), ord("A")):
            pos = max(0, pos - int(fps))
        elif key == ord(" "):
            pos = min(pos + int(2 * fps), int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or pos))
        else:
            pos = min(pos + int(fps), int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or pos))

    cap.release()
    cv2.destroyAllWindows()


def _parse() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Captura frames CCTV para fall/not_fall")
    parser.add_argument("--label", choices=LABELS, help="Clase en modo auto")
    parser.add_argument("--video", help="URL YouTube, stream o archivo local")
    parser.add_argument("--auto", action="store_true", help="Usar videos/{label}.txt")
    parser.add_argument("--interactive", action="store_true", help="Etiquetar frame a frame")
    parser.add_argument("--target", type=int, default=TARGET, help="Frames por clase (auto)")
    parser.add_argument("--interval", type=float, default=FRAME_INTERVAL, help="Segundos entre frames")
    parser.add_argument("--start", type=float, default=0.0, help="Inicio en segundos")
    parser.add_argument("--end", type=float, default=None, help="Fin en segundos")
    return parser.parse_args()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = _parse()
    DIRS["fall"].mkdir(parents=True, exist_ok=True)
    DIRS["not_fall"].mkdir(parents=True, exist_ok=True)
    VIDEOS.mkdir(parents=True, exist_ok=True)

    if args.interactive:
        if not args.video:
            print("Error: --interactive requiere --video")
            sys.exit(1)
        path = _resolve_video(args.video)
        capture_interactive(path, args.label or "fall", args.video)
        store.flush()
        print(f"\nResultado: fall={store.count('fall')}, not_fall={store.count('not_fall')}")
        try:
            rar_path = package_dataset()
            size_mb = rar_path.stat().st_size / (1024 * 1024)
            print(f"Empaquetado: {rar_path.name} ({size_mb:.1f} MB)")
        except RuntimeError as exc:
            print(f"Advertencia: no se pudo empaquetar — {exc}")
        return

    if args.auto:
        if not args.label:
            print("Error: --auto requiere --label fall|not_fall")
            sys.exit(1)
        sources = _load_video_list(args.label)
        if not sources:
            print(f"Error: agregá URLs en {VIDEOS / f'{args.label}.txt'}")
            sys.exit(1)
    elif args.video:
        if not args.label:
            print("Error: --video requiere --label fall|not_fall")
            sys.exit(1)
        sources = [(args.video, args.start, args.end)]
    else:
        print("Usá --interactive, --auto o --video. Ej: python capture.py --help")
        sys.exit(1)

    need = args.target - store.count(args.label)
    if need <= 0:
        print(f"  {args.label}: ya completo ({store.count(args.label)}/{args.target})")
        store.flush()
        return

    print(f"\nCaptura {args.label}: objetivo {args.target} | intervalo {args.interval}s\n")

    for src, start_sec, end_sec in sources:
        if store.count(args.label) >= args.target:
            break
        try:
            path = _resolve_video(src)
        except (OSError, RuntimeError, FileNotFoundError) as exc:
            print(f"  omitido {src}: {exc}")
            continue

        remaining = args.target - store.count(args.label)
        saved = capture_auto(
            path,
            args.label,
            remaining,
            args.interval,
            start_sec,
            end_sec,
            src,
        )
        seg = f" [{start_sec:.0f}s–{end_sec:.0f}s]" if end_sec is not None else ""
        print(f"  {path.name}{seg}: +{saved} frames")

    store.flush()
    print(f"\nResultado: fall={store.count('fall')}, not_fall={store.count('not_fall')}")


if __name__ == "__main__":
    main()
