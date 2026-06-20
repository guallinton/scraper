"""Logica de etiquetado manual: inbox -> fall / not_fall."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from config import DIRS, INBOX, LABELS
from storage import store

_state = {"cursor": 0}


def stats() -> dict[str, int]:
    inbox = store.inbox_count()
    fall = store.count("fall")
    not_fall = store.count("not_fall")
    return {
        "inbox": inbox,
        "fall": fall,
        "not_fall": not_fall,
        "labeled": fall + not_fall,
        "total": inbox + fall + not_fall,
    }


def _inbox_files() -> list[Path]:
    return store.list_inbox_files()


def current_item() -> dict | None:
    files = _inbox_files()
    if not files:
        return None
    idx = _state["cursor"] % len(files)
    path = files[idx]
    row = store.row_for(path.name) or {}
    s = stats()
    return {
        "filename": path.name,
        "position": idx + 1,
        "inbox_remaining": len(files),
        "source": row.get("source", ""),
        "query": row.get("query", ""),
        "url": row.get("url", ""),
        **s,
    }


def _labeled_name(label: str, ext: str) -> str:
    store._save_seq += 1
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    index = store.count(label) + 1
    return f"{label}_{index:04d}_{stamp}_{store._save_seq:04d}{ext}"


def _move_to_label(filename: str, label: str) -> dict:
    if label not in LABELS:
        raise ValueError(f"Etiqueta invalida: {label}")

    src = INBOX / filename
    if not src.exists():
        raise FileNotFoundError(filename)

    row = store.row_for(filename) or {}
    new_name = _labeled_name(label, src.suffix.lower())
    dst_dir = DIRS[label]
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / new_name
    src.rename(dst)

    if row:
        store.update_row(filename, new_name, label)
    else:
        store.append(new_name, label, "manual", "", "")

    return {"ok": True, "action": label, "new_filename": new_name, **stats()}


def _delete(filename: str) -> dict:
    path = INBOX / filename
    if path.exists():
        path.unlink()
    store.remove_row(filename)
    return {"ok": True, "action": "delete", **stats()}


def apply_action(filename: str, action: str) -> dict:
    action = action.strip().lower()
    if action == "skip":
        files = _inbox_files()
        if files:
            _state["cursor"] = (_state["cursor"] + 1) % max(len(files), 1)
        return {"ok": True, "action": "skip", **stats()}

    if action in LABELS:
        result = _move_to_label(filename, action)
        files = _inbox_files()
        if files and _state["cursor"] >= len(files):
            _state["cursor"] = 0
        return result

    if action == "delete":
        result = _delete(filename)
        files = _inbox_files()
        if files and _state["cursor"] >= len(files):
            _state["cursor"] = 0
        return result

    raise ValueError(f"Accion desconocida: {action}")


def reset_cursor() -> None:
    _state["cursor"] = 0
