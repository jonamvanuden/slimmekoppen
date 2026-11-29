"""Google reviews via the official Places API (New).

Note: the Places API returns at most 5 reviews per place (Google's "most relevant").
For a full history the business owner's Google Business Profile API is needed (OAuth, per customer).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from urllib.parse import urlparse

import httpx

from ..config import settings

log = logging.getLogger(__name__)

BASE = "https://places.googleapis.com/v1"


@dataclass
class Review:
    author: str
    rating: int | None
    text: str
    when: str = ""
    source: str = "google"


@dataclass
class PlaceReviews:
    name: str
    address: str = ""
    rating: float | None = None
    total: int | None = None
    maps_url: str = ""
    reviews: list[Review] = field(default_factory=list)


def _domain(url: str) -> str:
    return (urlparse(url if "://" in url else "https://" + url).hostname or "").removeprefix("www.")


async def find_place_reviews(query: str, website: str) -> PlaceReviews | None:
    """Text-search the business, prefer the result whose website matches, then fetch its reviews."""
    if not settings.google_places_api_key:
        return None
    headers = {"X-Goog-Api-Key": settings.google_places_api_key, "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=12) as client:
        r = await client.post(
            f"{BASE}/places:searchText",
            json={"textQuery": query, "languageCode": "nl", "regionCode": "NL", "pageSize": 5},
            headers={**headers, "X-Goog-FieldMask": "places.id,places.displayName,places.websiteUri,places.formattedAddress"},
        )
        if r.status_code >= 400:
            log.warning("places search %s: %s", r.status_code, r.text[:300])
            return None
        places = r.json().get("places", [])
        if not places:
            return None
        own = _domain(website)
        place = next((p for p in places if own and _domain(p.get("websiteUri", "")) == own), places[0])

        d = await client.get(
            f"{BASE}/places/{place['id']}",
            params={"languageCode": "nl"},
            headers={**headers, "X-Goog-FieldMask": "id,displayName,formattedAddress,rating,userRatingCount,googleMapsUri,reviews"},
        )
        if d.status_code >= 400:
            log.warning("places details %s: %s", d.status_code, d.text[:300])
            return None
        p = d.json()

    reviews = []
    for rv in p.get("reviews", []):
        text = (rv.get("originalText") or rv.get("text") or {}).get("text", "")
        reviews.append(
            Review(
                author=(rv.get("authorAttribution") or {}).get("displayName", "Google-gebruiker"),
                rating=rv.get("rating"),
                text=text.strip(),
                when=rv.get("relativePublishTimeDescription", ""),
            )
        )
    return PlaceReviews(
        name=(p.get("displayName") or {}).get("text", ""),
        address=p.get("formattedAddress", ""),
        rating=p.get("rating"),
        total=p.get("userRatingCount"),
        maps_url=p.get("googleMapsUri", ""),
        reviews=reviews,
    )
