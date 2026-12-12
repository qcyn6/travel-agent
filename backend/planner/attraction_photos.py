"""Display-only Amap photos with bounded retries and alternate URLs."""
from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from collections.abc import Mapping, Sequence

import httpx

from backend.models.retrieval import HybridSearchResult
from backend.observability import observe_external_request
from backend.poi.photos import safe_photo_url

logger = logging.getLogger(__name__)


class PhotoAPIError(ValueError):
    def __init__(self, code):
        self.code = str(code) if str(code).isdigit() else "unknown"
        super().__init__("Amap photo lookup rejected")


class AmapAttractionPhotoService:
    """Photos never change attraction identity, coordinates or scheduling."""
    def __init__(self, api_key, *, base_url="https://restapi.amap.com",
                 timeout_seconds=8.0, max_concurrency=3, cache=None,
                 cache_ttl_seconds=604800, client=None):
        self.api_key = (api_key or "").strip()
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.max_concurrency = max(1, int(max_concurrency))
        self.cache = cache
        self.cache_ttl_seconds = max(3600, int(cache_ttl_seconds))
        self.client = client
        self._semaphore = asyncio.Semaphore(self.max_concurrency)
        self._request_lock = asyncio.Lock()
        self._last_request = 0.0

    async def enrich(self, *, city, candidates):
        photos = await self.resolve_photos(city=city, candidates=candidates)
        return {key: urls[0] for key, urls in photos.items() if urls}

    async def resolve_photos(self, *, city: str, candidates: Sequence[HybridSearchResult],
                             refresh: bool = False) -> dict[str, list[str]]:
        if not self.api_key or not candidates:
            return {}
        async def one(candidate):
            async with self._semaphore:
                return candidate.poi_id, await self._resolve_urls(city, candidate, refresh=refresh)
        pairs = await asyncio.gather(*(one(candidate) for candidate in candidates))
        return {key: urls for key, urls in pairs if urls}

    async def _resolve_urls(self, city, candidate, *, refresh=False):
        query = f"{city.strip()}:{candidate.name.strip()}"
        fingerprint = hashlib.sha256(query.encode()).hexdigest()[:24]
        cache_key = f"attraction-photo:v5:{fingerprint}"
        if self.cache is not None and not refresh:
            cached = await self.cache.get_json(cache_key)
            if isinstance(cached, Mapping):
                urls = _unique_urls(cached.get("urls"))
                if not urls:
                    single = safe_photo_url(cached.get("url"))
                    urls = [single] if single else []
                if urls:
                    return urls
        urls = []
        for attempt in range(2):
            try:
                payload = await self._search(city, candidate.name)
                urls = _provider_photos(payload.get("pois"))
                if urls:
                    break
                reason = "no_photos"
            except Exception as exc:
                reason = exc.code if isinstance(exc, PhotoAPIError) else type(exc).__name__
                if not _retryable(exc):
                    logger.warning("Attraction photo unavailable: poi=%s reason=%s",
                                   candidate.poi_id, reason)
                    break
            logger.warning("Attraction photo retry: poi=%s attempt=%s reason=%s",
                           candidate.poi_id, attempt + 1, reason)
            if attempt == 0:
                await asyncio.sleep(0.6)
        if self.cache is not None and urls:
            await self.cache.set_json(cache_key, {"url": urls[0], "urls": urls},
                                      ttl_seconds=self.cache_ttl_seconds)
        return urls

    async def _search(self, city, name):
        params = {"key": self.api_key, "keywords": name, "region": city,
                  "city_limit": "true", "show_fields": "photos", "page_size": 5, "page_num": 1}
        # Shared by all cities using this service, not one limiter per city.
        async with self._request_lock:
            delay = 0.4 - (time.monotonic() - self._last_request)
            if delay > 0:
                await asyncio.sleep(delay)
            self._last_request = time.monotonic()
        async with observe_external_request("amap", "attraction_photo"):
            if self.client is not None:
                response = await self.client.get(f"{self.base_url}/v5/place/text", params=params)
            else:
                try:
                    async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                        response = await client.get(f"{self.base_url}/v5/place/text", params=params)
                except (httpx.ConnectError, httpx.ConnectTimeout):
                    # Some local network stacks intermittently fail async
                    # connections. Use the same TLS-verified request in a
                    # worker thread; never block the API event loop or disable
                    # certificate verification. Keep the same timeout budget.
                    response = await asyncio.to_thread(httpx.get,
                        f"{self.base_url}/v5/place/text", params=params,
                        timeout=self.timeout_seconds)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or payload.get("status") != "1":
                raise PhotoAPIError(payload.get("infocode") if isinstance(payload, dict) else "unknown")
        return payload


def _retryable(exc):
    if isinstance(exc, PhotoAPIError):
        return exc.code in {"10004", "10016", "10020", "10021", "10029"}
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code == 429 or exc.response.status_code >= 500
    return isinstance(exc, (httpx.TransportError, ValueError))


def _unique_urls(values):
    if not isinstance(values, list):
        return []
    result = []
    for value in values:
        url = safe_photo_url(value)
        if url and url not in result:
            result.append(url)
    return result[:6]


def _provider_photos(pois):
    """Trust provider ranking; do not compare local names or coordinates.

    Prefer alternate photos from the first returned POI that actually has
    photos. Never fill the alternate list with unrelated POIs' pictures.
    """
    if not isinstance(pois, list):
        return []
    for item in pois:
        if not isinstance(item, Mapping):
            continue
        photos = item.get("photos")
        if isinstance(photos, Mapping):
            photos = [photos]
        if not isinstance(photos, list):
            continue
        urls = _unique_urls([photo.get("url") for photo in photos if isinstance(photo, Mapping)])
        if urls:
            return urls
    return []


def build_attraction_photo_service(settings, *, cache=None):
    if not getattr(settings, "amap_api_key", None):
        return None
    return AmapAttractionPhotoService(settings.amap_api_key,
        timeout_seconds=settings.amap_timeout_seconds, max_concurrency=3, cache=cache,
        cache_ttl_seconds=max(604800, settings.redis_poi_ttl_seconds))


__all__ = ["AmapAttractionPhotoService", "build_attraction_photo_service"]
