#!/usr/bin/env python3
"""
CLI unificado del pipeline fall / not_fall.

  python run.py check     # credenciales y busquedas
  python run.py scrape    # descargar a inbox
  python run.py label     # interfaz web de etiquetado
  python run.py package   # exportar dataset.rar
  python run.py stats     # conteos
  python run.py all       # scrape + indicaciones para etiquetar
"""

from __future__ import annotations

import argparse
import sys

from dotenv import load_dotenv

from config import PEOPLE_QUERIES, SCRAPE_PROVIDERS, SCRAPE_TARGET
from package import package_dataset
from providers import available_providers, has_provider
from scrape import load_queries, run_scrape
from stats import print_stats


def cmd_check() -> None:
    print("\n=== Credenciales ===\n")
    for name in SCRAPE_PROVIDERS:
        status = "OK" if has_provider(name) else "no configurado"
        print(f"  {name:14} {status}")

    queries = load_queries(shuffle=False)
    print(f"\n=== Busquedas ({PEOPLE_QUERIES.name}) ===\n")
    print(f"  {len(queries)} terminos en people.txt")
    print()


def cmd_package() -> None:
    print("\n=== Empaquetado ===\n")
    try:
        rar_path = package_dataset()
        size_mb = rar_path.stat().st_size / (1024 * 1024)
        print(f"Listo: {rar_path} ({size_mb:.1f} MB)")
    except (RuntimeError, PermissionError, OSError) as exc:
        print(f"Error: {exc}")
        sys.exit(1)


def cmd_label(port: int, no_browser: bool) -> None:
    from label import serve

    serve(port=port, open_browser=not no_browser)


def cmd_all(target: int) -> None:
    cmd_check()
    if not available_providers():
        print("Configurá al menos un proveedor en .env")
        sys.exit(1)
    run_scrape(target=target)
    print("\n--- Siguiente paso ---")
    print("  python run.py label")
    print("  python run.py package   (cuando termines de etiquetar)")


def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(description="Pipeline fall/not_fall")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("check", help="Verificar .env y queries/people.txt")

    p_scrape = sub.add_parser("scrape", help="Descargar imagenes a inbox")
    p_scrape.add_argument("--target", type=int, default=SCRAPE_TARGET)
    p_scrape.add_argument("--provider", choices=SCRAPE_PROVIDERS)
    p_scrape.add_argument("--query")
    p_scrape.add_argument("--no-shuffle", action="store_true")

    p_label = sub.add_parser("label", help="Abrir interfaz de etiquetado")
    p_label.add_argument("--port", type=int, default=8765)
    p_label.add_argument("--no-browser", action="store_true")

    sub.add_parser("package", help="Generar dataset.rar")
    sub.add_parser("stats", help="Mostrar conteos")

    p_all = sub.add_parser("all", help="Scrape + guia para etiquetar")
    p_all.add_argument("--target", type=int, default=SCRAPE_TARGET)

    args = parser.parse_args()

    if args.cmd == "check":
        cmd_check()
    elif args.cmd == "scrape":
        run_scrape(
            target=args.target,
            provider=args.provider,
            query=args.query,
            shuffle=not args.no_shuffle,
        )
    elif args.cmd == "label":
        cmd_label(args.port, args.no_browser)
    elif args.cmd == "package":
        cmd_package()
    elif args.cmd == "stats":
        print_stats()
    elif args.cmd == "all":
        cmd_all(args.target)


if __name__ == "__main__":
    main()
