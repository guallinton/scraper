#!/usr/bin/env python3
"""
Scrapeo sin etiqueta: personas en diversas situaciones -> dataset/inbox/.

Uso:
  python scrape.py
  python scrape.py --target 200 --provider pexels
  python label.py
"""

from __future__ import annotations

import argparse
import random
import sys
import time

from dotenv import load_dotenv
from tqdm import tqdm

from config import (
    MAX_BYTES,
    PEOPLE_QUERIES,
    SCRAPE_MAX_PER_QUERY,
    SCRAPE_PROVIDERS,
    SCRAPE_SLEEP,
    SCRAPE_TARGET,
)
from download import save_inbox
from image_sources import ImageSource, fetch_hit_bytes, get_source
from package import package_dataset
from providers import available_providers, check_credentials
from storage import store


def load_queries(*, shuffle: bool = True) -> list[str]:
    if not PEOPLE_QUERIES.exists():
        return []
    queries: list[str] = []
    for line in PEOPLE_QUERIES.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            queries.append(line)
    if shuffle and len(queries) > 1:
        random.shuffle(queries)
    return queries


def scrape_inbox(
    source: ImageSource,
    queries: list[str],
    target: int,
) -> int:
    if not queries or target <= 0:
        return 0

    saved = 0
    seen_ids: set[str] = set()
    order = list(queries)
    random.shuffle(order)
    cursor = 0
    pbar = tqdm(total=target, desc=f"{source.name} inbox", unit="img")

    while saved < target:
        if cursor >= len(order):
            random.shuffle(order)
            cursor = 0
        query = order[cursor]
        cursor += 1

        remaining = target - saved
        per_query = max(1, min(remaining, SCRAPE_MAX_PER_QUERY))

        for hit in source.search(query, per_query):
            if saved >= target:
                break
            dedupe = hit.external_id or hit.url
            if dedupe in seen_ids:
                continue
            seen_ids.add(dedupe)

            raw = fetch_hit_bytes(hit)
            if raw is None or len(raw) > MAX_BYTES:
                continue

            index = store.inbox_count() + 1
            if save_inbox(raw, index, hit.source, query, hit.page_url or hit.url):
                saved += 1
                pbar.update(1)
                pbar.set_postfix(query=query[:28])

            time.sleep(SCRAPE_SLEEP)

    pbar.close()
    return saved


def run_scrape(
    target: int = SCRAPE_TARGET,
    provider: str | None = None,
    query: str | None = None,
    shuffle: bool = True,
    do_package: bool = False,
) -> int:
    """Descarga imagenes al inbox. Devuelve cantidad agregada."""
    if query:
        queries = [query]
    else:
        queries = load_queries(shuffle=shuffle)
        if not queries:
            print(f"Error: agregá busquedas en {PEOPLE_QUERIES}")
            sys.exit(1)

    if provider:
        providers = [provider]
        check_credentials(provider)
    else:
        providers = available_providers()
        if not providers:
            print("Error: configurá al menos un proveedor en .env")
            sys.exit(1)

    current = store.inbox_count()
    need = max(0, target - current)
    per_provider = max(1, need // len(providers)) if need else 0

    print(f"\nInbox: {current} | Objetivo: {target} | Faltan: {need}")
    print(f"Proveedores: {', '.join(providers)}")
    order_note = "aleatorio" if shuffle and not query else "fijo"
    print(f"Busquedas: {len(queries)} (orden {order_note})\n")

    total_added = 0
    if need == 0:
        print("Inbox ya alcanzó el objetivo. Etiquetá con: python label.py")
    else:
        for name in providers:
            if total_added >= need:
                break
            batch = min(per_provider, need - total_added)
            source = get_source(name)
            added = scrape_inbox(source, queries, batch)
            total_added += added
            print(f"  {name}: +{added}")

        store.flush()
        print(f"\n+{total_added} -> inbox (total: {store.inbox_count()})")
        print("Siguiente paso: python label.py")

    print(
        f"\nDataset: inbox={store.inbox_count()}, "
        f"fall={store.count('fall')}, not_fall={store.count('not_fall')}"
    )

    if do_package and store.count("fall") + store.count("not_fall") > 0:
        try:
            rar_path = package_dataset()
            size_mb = rar_path.stat().st_size / (1024 * 1024)
            print(f"Empaquetado: {rar_path.name} ({size_mb:.1f} MB)")
        except (RuntimeError, PermissionError, OSError) as exc:
            print(f"Advertencia: no se pudo empaquetar — {exc}")

    return total_added


def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(description="Scrapeo sin etiqueta -> dataset/inbox/")
    parser.add_argument("--provider", choices=SCRAPE_PROVIDERS)
    parser.add_argument("--target", type=int, default=SCRAPE_TARGET)
    parser.add_argument("--query", help="Una sola busqueda (ignora queries/people.txt)")
    parser.add_argument("--no-shuffle", action="store_true")
    parser.add_argument("--package", action="store_true", help="Empaquetar si hay etiquetadas")
    args = parser.parse_args()

    run_scrape(
        target=args.target,
        provider=args.provider,
        query=args.query,
        shuffle=not args.no_shuffle,
        do_package=args.package,
    )


if __name__ == "__main__":
    main()
