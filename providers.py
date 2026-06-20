"""Credenciales y disponibilidad de proveedores de imagenes."""

from __future__ import annotations

import os
import sys

from config import SCRAPE_PROVIDERS


def has_provider(name: str) -> bool:
    if name == "pexels":
        return bool(os.getenv("PEXELS_API_KEY", "").strip())
    if name == "pixabay":
        return bool(os.getenv("PIXABAY_API_KEY", "").strip())
    if name == "shutterstock":
        has_token = bool(os.getenv("SHUTTERSTOCK_API_TOKEN", "").strip())
        has_pair = bool(os.getenv("SHUTTERSTOCK_KEY", "").strip()) and bool(
            os.getenv("SHUTTERSTOCK_SECRET", "").strip()
        )
        return has_token or has_pair
    return False


def available_providers() -> list[str]:
    return [name for name in SCRAPE_PROVIDERS if has_provider(name)]


def check_credentials(provider: str) -> None:
    if provider == "pexels" and not has_provider("pexels"):
        print("Error: definí PEXELS_API_KEY en .env")
        sys.exit(1)
    if provider == "pixabay" and not has_provider("pixabay"):
        print("Error: definí PIXABAY_API_KEY en .env")
        sys.exit(1)
    if provider == "shutterstock" and not has_provider("shutterstock"):
        print("Error: definí credenciales Shutterstock en .env")
        sys.exit(1)
