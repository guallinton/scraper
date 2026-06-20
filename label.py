#!/usr/bin/env python3
"""
Interfaz web para etiquetar imagenes del inbox.

Uso:
  python label.py
  python label.py --port 8765

Atajos:
  F  -> fall (caida)
  N  -> not_fall (normal)
  S  -> saltar
  D  -> borrar
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from config import INBOX, ROOT
from labeling import apply_action, current_item, reset_cursor, stats

PORT_DEFAULT = 8765

HTML = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Etiquetar dataset</title>
  <style>
    :root {
      --bg: #0f1117;
      --panel: #1a1d27;
      --border: #2a2f3d;
      --text: #e8eaef;
      --muted: #9aa3b2;
      --fall: #e85d5d;
      --not-fall: #4caf82;
      --skip: #5b8def;
      --delete: #888;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", system-ui, sans-serif;
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
    }
    header {
      padding: 1rem 1.5rem;
      border-bottom: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 1rem;
      flex-wrap: wrap;
    }
    h1 { margin: 0; font-size: 1.2rem; font-weight: 600; }
    .stats { display: flex; gap: 1rem; flex-wrap: wrap; font-size: 0.9rem; }
    .stat { background: var(--panel); padding: 0.4rem 0.75rem; border-radius: 8px; }
    .stat b { color: #fff; }
    main {
      display: grid;
      grid-template-columns: 1fr 320px;
      gap: 1rem;
      padding: 1rem 1.5rem 2rem;
      max-width: 1400px;
      margin: 0 auto;
    }
    @media (max-width: 900px) {
      main { grid-template-columns: 1fr; }
    }
    .viewer {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      min-height: 60vh;
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: hidden;
      position: relative;
    }
    .viewer img {
      max-width: 100%;
      max-height: 75vh;
      object-fit: contain;
    }
    .empty {
      color: var(--muted);
      text-align: center;
      padding: 3rem;
    }
    .sidebar {
      display: flex;
      flex-direction: column;
      gap: 1rem;
    }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1rem;
    }
    .card h2 { margin: 0 0 0.75rem; font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }
    .meta { font-size: 0.9rem; line-height: 1.5; word-break: break-word; }
    .meta dt { color: var(--muted); margin-top: 0.5rem; }
    .meta dd { margin: 0.15rem 0 0; }
    .actions { display: grid; gap: 0.6rem; }
    button {
      border: none;
      border-radius: 10px;
      padding: 0.9rem 1rem;
      font-size: 1rem;
      font-weight: 600;
      cursor: pointer;
      color: #fff;
      transition: transform 0.1s, opacity 0.15s;
    }
    button:hover { opacity: 0.92; }
    button:active { transform: scale(0.98); }
    .btn-fall { background: var(--fall); }
    .btn-not-fall { background: var(--not-fall); }
    .btn-skip { background: var(--skip); }
    .btn-delete { background: #3a3f4d; color: #ccc; }
    .hint { font-size: 0.8rem; color: var(--muted); line-height: 1.6; }
    kbd {
      background: #2a2f3d;
      border: 1px solid #3d4455;
      border-radius: 4px;
      padding: 0.1rem 0.35rem;
      font-size: 0.75rem;
    }
    .progress {
      height: 6px;
      background: #2a2f3d;
      border-radius: 3px;
      overflow: hidden;
      margin-top: 0.5rem;
    }
    .progress-bar {
      height: 100%;
      background: linear-gradient(90deg, var(--fall), var(--not-fall));
      transition: width 0.3s;
    }
    .toast {
      position: fixed;
      bottom: 1.5rem;
      right: 1.5rem;
      background: #2d3344;
      padding: 0.75rem 1rem;
      border-radius: 8px;
      opacity: 0;
      transition: opacity 0.2s;
      pointer-events: none;
    }
    .toast.show { opacity: 1; }
  </style>
</head>
<body>
  <header>
    <h1>Etiquetar dataset fall / not_fall</h1>
    <div class="stats" id="stats"></div>
  </header>
  <main>
    <section class="viewer" id="viewer">
      <div class="empty">Cargando...</div>
    </section>
    <aside class="sidebar">
      <div class="card">
        <h2>Imagen</h2>
        <dl class="meta" id="meta"></dl>
        <div class="progress"><div class="progress-bar" id="progress"></div></div>
      </div>
      <div class="card">
        <h2>Acciones</h2>
        <div class="actions">
          <button class="btn-fall" data-action="fall">Fall — persona caida (F)</button>
          <button class="btn-not-fall" data-action="not_fall">Not fall — normal (N)</button>
          <button class="btn-skip" data-action="skip">Saltar (S)</button>
          <button class="btn-delete" data-action="delete">Borrar (D)</button>
        </div>
      </div>
      <div class="card hint">
        <p><kbd>F</kbd> caida &nbsp; <kbd>N</kbd> normal &nbsp; <kbd>S</kbd> saltar &nbsp; <kbd>D</kbd> borrar</p>
        <p>Las imagenes etiquetadas se mueven a <code>dataset/fall/</code> o <code>dataset/not_fall/</code>.</p>
      </div>
    </aside>
  </main>
  <div class="toast" id="toast"></div>
  <script>
    let current = null;

    function toast(msg) {
      const el = document.getElementById("toast");
      el.textContent = msg;
      el.classList.add("show");
      setTimeout(() => el.classList.remove("show"), 1200);
    }

    function renderStats(s) {
      document.getElementById("stats").innerHTML = `
        <span class="stat">Inbox: <b>${s.inbox}</b></span>
        <span class="stat">Fall: <b>${s.fall}</b></span>
        <span class="stat">Not fall: <b>${s.not_fall}</b></span>
        <span class="stat">Etiquetadas: <b>${s.labeled}</b></span>`;
      const done = s.labeled + s.inbox > 0 ? (s.labeled / (s.labeled + s.inbox)) * 100 : 0;
      document.getElementById("progress").style.width = done + "%";
    }

    async function loadCurrent() {
      const res = await fetch("/api/current");
      const data = await res.json();
      current = data.item;
      renderStats(data.stats);

      const viewer = document.getElementById("viewer");
      const meta = document.getElementById("meta");

      if (!current) {
        viewer.innerHTML = '<div class="empty"><h2>Listo</h2><p>No quedan imagenes en inbox.</p></div>';
        meta.innerHTML = "";
        return;
      }

      viewer.innerHTML = `<img src="/img/${encodeURIComponent(current.filename)}" alt="imagen">`;
      meta.innerHTML = `
        <dt>Archivo</dt><dd>${current.filename}</dd>
        <dt>Posicion</dt><dd>${current.position} / ${current.inbox_remaining}</dd>
        <dt>Proveedor</dt><dd>${current.source || "—"}</dd>
        <dt>Busqueda</dt><dd>${current.query || "—"}</dd>
        <dt>URL</dt><dd>${current.url ? `<a href="${current.url}" target="_blank" style="color:#7eb8ff">ver</a>` : "—"}</dd>`;
    }

    async function doAction(action) {
      if (!current && action !== "skip") return;
      const body = { filename: current?.filename || "", action };
      const res = await fetch("/api/action", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json();
      if (!data.ok) {
        toast(data.error || "Error");
        return;
      }
      const labels = { fall: "Fall", not_fall: "Not fall", skip: "Saltada", delete: "Borrada" };
      toast(labels[action] || action);
      await loadCurrent();
    }

    document.querySelectorAll("[data-action]").forEach(btn => {
      btn.addEventListener("click", () => doAction(btn.dataset.action));
    });

    document.addEventListener("keydown", (e) => {
      if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA") return;
      const map = { f: "fall", n: "not_fall", s: "skip", d: "delete" };
      const action = map[e.key.toLowerCase()];
      if (action) { e.preventDefault(); doAction(action); }
    });

    loadCurrent();
  </script>
</body>
</html>"""


class LabelHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        pass

    def _json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path: Path) -> None:
        if not path.is_file():
            self.send_error(404)
            return
        mime, _ = mimetypes.guess_type(str(path))
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        path = urlparse(self.path).path

        if path == "/":
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/current":
            item = current_item()
            self._json(200, {"ok": True, "item": item, "stats": stats()})
            return

        if path.startswith("/img/"):
            name = unquote(path[5:])
            safe = Path(name).name
            self._file(INBOX / safe)
            return

        self.send_error(404)

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/action":
            self.send_error(404)
            return

        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
            filename = payload.get("filename", "")
            action = payload.get("action", "")
            result = apply_action(filename, action)
            self._json(200, result)
        except (json.JSONDecodeError, ValueError, FileNotFoundError) as exc:
            self._json(400, {"ok": False, "error": str(exc)})


def serve(port: int = PORT_DEFAULT, *, open_browser: bool = True) -> None:
    INBOX.mkdir(parents=True, exist_ok=True)
    reset_cursor()

    s = stats()
    print(f"\nInbox: {s['inbox']} | Fall: {s['fall']} | Not fall: {s['not_fall']}")
    if s["inbox"] == 0:
        print("No hay imagenes en inbox. Corre primero: python scrape.py")
        return

    url = f"http://127.0.0.1:{port}/"
    server = ThreadingHTTPServer(("127.0.0.1", port), LabelHandler)
    print(f"\nEtiquetador: {url}")
    print("Atajos: F=fall  N=not_fall  S=saltar  D=borrar")
    print("Ctrl+C para salir\n")

    if open_browser:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrado.")
        server.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser(description="Interfaz de etiquetado manual")
    parser.add_argument("--port", type=int, default=PORT_DEFAULT)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    serve(port=args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    main()
