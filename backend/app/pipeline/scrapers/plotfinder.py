"""Plotfinder land listing scraper."""

import re
import asyncio
import logging
import hashlib

from app.config import settings
from app.pipeline.utils.http_client import get_scraping_client

logger = logging.getLogger(__name__)

_ACREAGE_RE = re.compile(r'(\d+\.?\d*)\s*(acres?|hectares?)', re.IGNORECASE)
_PRICE_RE = re.compile(r'£([\d,]+)')
_COORD_RE = re.compile(r'data-lat=["\']?([\d.-]+)["\']?\s+data-lng=["\']?([\d.-]+)["\']?')


async def scrape_listings(lat: float, lng: float, radius: float = 5.0) -> list[dict]:
    """Scrape Plotfinder land listings near the given coordinates."""
    url = "https://www.plotfinder.net/plots/search"
    params = {
        "latitude": str(lat),
        "longitude": str(lng),
        "radius": str(int(radius)),
        "plotTypes": "LAND",
        "sort": "distance",
    }

    results = []

    async with get_scraping_client() as client:
        try:
            resp = await client.get(url, params=params)

            if resp.status_code != 200:
                logger.warning(f"Plotfinder returned {resp.status_code}")
                return []

            html = resp.text
            results = _parse_listings(html)

        except Exception as e:
            logger.error(f"Plotfinder scraping error: {e}")

    await asyncio.sleep(settings.scrape_delay_seconds + 2)  # Extra delay for Plotfinder
    return results


def _parse_listings(html: str) -> list[dict]:
    """Parse Plotfinder listing cards from HTML."""
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "lxml")
        listings = []

        # Try common listing card selectors
        cards = (
            soup.select(".plot-card") or
            soup.select(".listing-card") or
            soup.select(".search-result") or
            soup.select("article")
        )

        for card in cards:
            # Extract listing URL and ID
            link = card.select_one("a[href*='/plot']") or card.select_one("a")
            if not link:
                continue

            href = link.get("href", "")
            listing_id = hashlib.md5(href.encode()).hexdigest()[:12]

            # Title
            title_el = card.select_one("h2, h3, .title, .plot-title")
            title = title_el.get_text(strip=True) if title_el else "Land for sale"

            # Price
            price = None
            price_el = card.select_one(".price, .plot-price")
            if price_el:
                price_match = _PRICE_RE.search(price_el.get_text())
                if price_match:
                    price = int(price_match.group(1).replace(",", ""))

            # Description
            desc_el = card.select_one(".description, .plot-description, p")
            description = desc_el.get_text(strip=True) if desc_el else ""

            # Location
            location_el = card.select_one(".location, .plot-location")
            location = location_el.get_text(strip=True) if location_el else ""

            # Try to extract coordinates from data attributes
            p_lat = card.get("data-lat") or card.get("data-latitude")
            p_lng = card.get("data-lng") or card.get("data-longitude")

            if not p_lat or not p_lng:
                # Try from embedded map or script
                coord_match = _COORD_RE.search(str(card))
                if coord_match:
                    p_lat = coord_match.group(1)
                    p_lng = coord_match.group(2)

            if not p_lat or not p_lng:
                continue

            # Acreage
            full_text = f"{title} {description}"
            acreage_match = _ACREAGE_RE.search(full_text)
            area_acres = None
            if acreage_match:
                area_acres = float(acreage_match.group(1))
                if acreage_match.group(2).lower().startswith("hectare"):
                    area_acres *= 2.471
                area_acres = round(area_acres, 2)

            full_url = href
            if not full_url.startswith("http"):
                full_url = f"https://www.plotfinder.net{href}"

            listings.append({
                "listing_id": listing_id,
                "name": title,
                "latitude": float(p_lat),
                "longitude": float(p_lng),
                "price": price,
                "description": description[:500],
                "url": full_url,
                "area_acres": area_acres,
                "location": location,
            })

        return listings

    except Exception as e:
        logger.debug(f"Plotfinder HTML parsing failed: {e}")
        return []
