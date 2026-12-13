"""TimeStamps Backend - OpenStreetMap Nominatim Geocoding Proxy."""
from __future__ import annotations

from typing import List

import httpx
import structlog

from app.schemas.gps import GeocodeResultItem

logger = structlog.get_logger()

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_USER_AGENT = "TimeStamps-OSM-Geocoder/1.0 (https://openstreetmap.org)"


class GeocodingUnavailableError(Exception):
    """Raised when the external geocoding service fails or times out."""


class GeocodingService:
    """Read-only fixed-endpoint Nominatim geocoding helper (no SSRF surface)."""

    async def search(self, query: str, *, limit: int = 5) -> List[GeocodeResultItem]:
        cleaned = " ".join(query.strip().split())
        if len(cleaned) < 3:
            return []
        params = {
            "q": cleaned,
            "format": "jsonv2",
            "addressdetails": "1",
            "limit": str(max(1, min(limit, 8))),
        }
        headers = {
            "User-Agent": NOMINATIM_USER_AGENT,
            "Accept": "application/json",
            "Accept-Language": "de,en",
        }
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.get(NOMINATIM_SEARCH_URL, params=params, headers=headers)
                resp.raise_for_status()
                payload = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("nominatim_geocode_failed", error=str(exc))
            raise GeocodingUnavailableError(
                "Adresssuche ueber OpenStreetMap ist aktuell nicht erreichbar. "
                "Sie koennen die Nadel jederzeit direkt per Klick auf die Karte setzen."
            ) from exc

        if not isinstance(payload, list):
            return []

        results: List[GeocodeResultItem] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            try:
                lat = float(item["lat"])
                lng = float(item["lon"])
            except (KeyError, TypeError, ValueError):
                continue
            results.append(
                GeocodeResultItem(
                    display_name=str(item.get("display_name") or cleaned)[:300],
                    lat=lat,
                    lng=lng,
                    osm_type=str(item["osm_type"]) if item.get("osm_type") else None,
                    osm_id=str(item["osm_id"]) if item.get("osm_id") is not None else None,
                )
            )
        return results
