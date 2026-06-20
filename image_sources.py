"""Proveedores de imagenes: Pexels, Pixabay y Shutterstock."""

from __future__ import annotations

import os
import warnings
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterator

import requests
from urllib3.exceptions import InsecureRequestWarning

from config import SCRAPE_MAX_PER_QUERY, SCRAPE_USER_AGENT, SCRAPE_VERIFY_SSL

API_BASE = "https://api.shutterstock.com/v2"
SANDBOX_BASE = "https://api-sandbox.shutterstock.com/v2"

_token_cache: str | None = None
_subscription_cache: str | None = None


@dataclass(frozen=True)
class ImageHit:
    url: str
    source: str
    query: str
    page_url: str = ""
    alt: str = ""
    external_id: str = ""


class ImageSource(ABC):
    name: str

    @abstractmethod
    def search(self, query: str, max_results: int) -> Iterator[ImageHit]:
        ...


class PexelsSource(ImageSource):
    name = "pexels"

    def search(self, query: str, max_results: int) -> Iterator[ImageHit]:
        api_key = os.getenv("PEXELS_API_KEY", "").strip()
        if not api_key:
            return

        limit = min(max_results, SCRAPE_MAX_PER_QUERY, 80)
        try:
            resp = requests.get(
                "https://api.pexels.com/v1/search",
                params={"query": query, "per_page": limit},
                headers={"Authorization": api_key},
                timeout=30,
                verify=SCRAPE_VERIFY_SSL,
            )
            resp.raise_for_status()
            photos = resp.json().get("photos", [])
        except (requests.RequestException, ValueError, KeyError):
            return

        for photo in photos:
            alt = photo.get("alt") or ""
            page_url = photo.get("url", "")
            src = photo.get("src", {})
            image_url = src.get("large") or src.get("medium") or src.get("original")
            if not image_url:
                continue
            yield ImageHit(
                url=image_url,
                source="pexels",
                query=query,
                page_url=page_url,
                alt=alt,
            )


class PixabaySource(ImageSource):
    name = "pixabay"

    def search(self, query: str, max_results: int) -> Iterator[ImageHit]:
        api_key = os.getenv("PIXABAY_API_KEY", "").strip()
        if not api_key:
            return

        per_page = min(max_results, SCRAPE_MAX_PER_QUERY, 200)
        page = 1
        yielded = 0

        while yielded < max_results:
            try:
                resp = requests.get(
                    "https://pixabay.com/api/",
                    params={
                        "key": api_key,
                        "q": query,
                        "image_type": "photo",
                        "per_page": per_page,
                        "page": page,
                        "safesearch": "true",
                        "lang": "en",
                    },
                    timeout=30,
                    verify=SCRAPE_VERIFY_SSL,
                )
                resp.raise_for_status()
                hits = resp.json().get("hits", [])
            except (requests.RequestException, ValueError, KeyError):
                return

            if not hits:
                return

            for item in hits:
                if yielded >= max_results:
                    return
                tags = item.get("tags") or ""
                page_url = item.get("pageURL", "")
                image_id = str(item.get("id", ""))
                image_url = item.get("largeImageURL") or item.get("webformatURL")
                if not image_url:
                    continue

                yield ImageHit(
                    url=image_url,
                    source="pixabay",
                    query=query,
                    page_url=page_url,
                    alt=tags,
                    external_id=image_id,
                )
                yielded += 1

            if len(hits) < per_page:
                return
            page += 1


def _shutterstock_base() -> str:
    if os.getenv("SHUTTERSTOCK_SANDBOX", "").lower() in ("1", "true", "yes"):
        return SANDBOX_BASE
    return API_BASE


def _shutterstock_token() -> str | None:
    global _token_cache
    if _token_cache:
        return _token_cache

    direct = os.getenv("SHUTTERSTOCK_API_TOKEN", "").strip()
    if direct:
        _token_cache = direct
        return _token_cache

    key = os.getenv("SHUTTERSTOCK_KEY", "").strip()
    secret = os.getenv("SHUTTERSTOCK_SECRET", "").strip()
    if not key or not secret:
        return None

    try:
        resp = requests.post(
            f"{_shutterstock_base()}/oauth/access_token",
            data={"grant_type": "client_credentials"},
            auth=(key, secret),
            timeout=30,
            verify=SCRAPE_VERIFY_SSL,
        )
        resp.raise_for_status()
        _token_cache = resp.json()["access_token"]
        return _token_cache
    except (requests.RequestException, KeyError, ValueError):
        return None


def _shutterstock_subscription(token: str) -> str | None:
    global _subscription_cache
    if _subscription_cache:
        return _subscription_cache

    env_sub = os.getenv("SHUTTERSTOCK_SUBSCRIPTION_ID", "").strip()
    if env_sub:
        _subscription_cache = env_sub
        return _subscription_cache

    try:
        resp = requests.get(
            f"{_shutterstock_base()}/user/subscriptions",
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
            verify=SCRAPE_VERIFY_SSL,
        )
        resp.raise_for_status()
        for sub in resp.json().get("data", []):
            if sub.get("license") == "standard" or sub.get("media_type") == "images":
                _subscription_cache = sub.get("id") or sub.get("subscription_id")
                if _subscription_cache:
                    return _subscription_cache
        data = resp.json().get("data", [])
        if data:
            _subscription_cache = data[0].get("id") or data[0].get("subscription_id")
            return _subscription_cache
    except (requests.RequestException, KeyError, ValueError, IndexError):
        pass
    return None


class ShutterstockSource(ImageSource):
    name = "shutterstock"

    def search(self, query: str, max_results: int) -> Iterator[ImageHit]:
        token = _shutterstock_token()
        if not token:
            return

        limit = min(max_results, SCRAPE_MAX_PER_QUERY, 500)
        page = 1
        yielded = 0

        while yielded < max_results:
            per_page = min(limit, max_results - yielded, 200)
            try:
                resp = requests.get(
                    f"{_shutterstock_base()}/images/search",
                    params={
                        "query": query,
                        "image_type": "photo",
                        "page": page,
                        "per_page": per_page,
                        "sort": "relevance",
                    },
                    headers={"Authorization": f"Bearer {token}"},
                    timeout=30,
                    verify=SCRAPE_VERIFY_SSL,
                )
                resp.raise_for_status()
                payload = resp.json()
            except (requests.RequestException, ValueError, KeyError):
                return

            items = payload.get("data", [])
            if not items:
                return

            for item in items:
                if yielded >= max_results:
                    return
                image_id = str(item.get("id", ""))
                desc = item.get("description") or ""
                assets = item.get("assets") or {}
                preview = (assets.get("preview") or assets.get("huge_thumb") or {})
                preview_url = preview.get("url", "")
                page_url = f"https://www.shutterstock.com/image-photo/{image_id}"

                yield ImageHit(
                    url=preview_url,
                    source="shutterstock",
                    query=query,
                    page_url=page_url,
                    alt=desc,
                    external_id=image_id,
                )
                yielded += 1

            total_pages = (payload.get("total_count") or 0) // per_page + 1
            if page >= total_pages:
                return
            page += 1


def get_source(name: str) -> ImageSource:
    sources = {
        "pexels": PexelsSource,
        "pixabay": PixabaySource,
        "shutterstock": ShutterstockSource,
    }
    cls = sources.get(name)
    if cls is None:
        raise ValueError(f"Proveedor desconocido: {name}")
    return cls()


def download_image(url: str) -> bytes | None:
    if not url:
        return None
    if not SCRAPE_VERIFY_SSL:
        warnings.filterwarnings("ignore", category=InsecureRequestWarning)
    try:
        resp = requests.get(
            url,
            timeout=60,
            headers={"User-Agent": SCRAPE_USER_AGENT},
            verify=SCRAPE_VERIFY_SSL,
        )
        if resp.status_code != 200:
            return None
        data = resp.content
        return data if data else None
    except requests.RequestException:
        return None


def download_shutterstock_image(image_id: str) -> bytes | None:
    token = _shutterstock_token()
    if not token or not image_id:
        return None

    subscription = _shutterstock_subscription(token)
    if not subscription:
        return None

    if not SCRAPE_VERIFY_SSL:
        warnings.filterwarnings("ignore", category=InsecureRequestWarning)

    try:
        resp = requests.post(
            f"{_shutterstock_base()}/images/licenses",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json={
                "images": [
                    {"image_id": image_id, "subscription_id": subscription}
                ]
            },
            timeout=30,
            verify=SCRAPE_VERIFY_SSL,
        )
        resp.raise_for_status()
        data = resp.json().get("data", [])
        if not data:
            return None
        download_url = data[0].get("download", {}).get("url")
        if not download_url:
            return None
        return download_image(download_url)
    except (requests.RequestException, KeyError, ValueError, IndexError):
        return None


def fetch_hit_bytes(hit: ImageHit) -> bytes | None:
    if hit.source == "shutterstock" and hit.external_id:
        return download_shutterstock_image(hit.external_id)
    return download_image(hit.url)
