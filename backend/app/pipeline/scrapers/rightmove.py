"""Rightmove land listing scraper."""

import re
import json
import asyncio
import logging
import hashlib

from app.config import settings
from app.pipeline.utils.http_client import get_scraping_client

logger = logging.getLogger(__name__)

_ACREAGE_RE = re.compile(r'(\d+\.?\d*)\s*(acres?|hectares?)', re.IGNORECASE)
_ROAD_RE = re.compile(r'\b([AB]\d{1,4})\b')


def _extract_json_model(html: str) -> dict | None:
    """Extract the JSON model embedded in Rightmove HTML."""
    # Look for window.jsonModel = {...}
    match = re.search(r'window\.jsonModel\s*=\s*(\{.*?\});', html, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # Alternative: PAGE_MODEL
    match = re.search(r'PAGE_MODEL\s*=\s*(\{.*?\});', html, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    return None


def _parse_acreage(text: str) -> float | None:
    """Extract acreage from description text."""
    match = _ACREAGE_RE.search(text)
    if not match:
        return None
    value = float(match.group(1))
    unit = match.group(2).lower()
    if unit.startswith("hectare"):
        value *= 2.471
    return round(value, 2)


def _parse_road_name(text: str) -> str | None:
    """Extract A-road or B-road reference from text."""
    match = _ROAD_RE.search(text)
    return match.group(1) if match else None


async def scrape_listings(lat: float, lng: float, radius: float = 5.0) -> list[dict]:
    """Scrape Rightmove land listings near the given coordinates."""
    url = "https://www.rightmove.co.uk/land-for-sale/find.html"
    params = {
        "searchLocation": f"{lat},{lng}",
        "radius": str(radius),
        "propertyTypes": "land",
        "includeSSTC": "false",
        "mustHave": "",
        "dontShow": "",
        "furnishTypes": "",
        "keywords": "",
    }

    results = []

    async with get_scraping_client() as client:
        try:
            resp = await client.get(url, params=params)

            if resp.status_code == 403:
                logger.warning("Rightmove returned 403 — likely blocked")
                return []

            if resp.status_code != 200:
                logger.warning(f"Rightmove returned {resp.status_code}")
                return []

            html = resp.text
            model = _extract_json_model(html)

            if model and "properties" in model:
                properties = model["properties"]
            elif model and "searchResult" in model:
                properties = model.get("searchResult", {}).get("properties", [])
            else:
                # Try parsing from HTML directly
                properties = _parse_html_listings(html)

            for prop in properties:
                listing_id = str(prop.get("id", ""))
                if not listing_id:
                    listing_id = hashlib.md5(
                        json.dumps(prop, sort_keys=True).encode()
                    ).hexdigest()[:12]

                p_lat = prop.get("latitude") or prop.get("location", {}).get("latitude")
                p_lng = prop.get("longitude") or prop.get("location", {}).get("longitude")

                if not p_lat or not p_lng:
                    continue

                price = prop.get("price", {})
                if isinstance(price, dict):
                    amount = price.get("amount") or price.get("displayPrices", [{}])[0].get("displayPrice", "")
                    if isinstance(amount, str):
                        amount = int(re.sub(r'[^\d]', '', amount) or 0)
                else:
                    amount = int(price) if price else None

                description = prop.get("summary", "") or prop.get("propertyTypeFullDescription", "")
                address = prop.get("displayAddress", "") or prop.get("address", "")

                listing_url = prop.get("propertyUrl", "")
                if listing_url and not listing_url.startswith("http"):
                    listing_url = f"https://www.rightmove.co.uk{listing_url}"

                full_text = f"{address} {description}"
                acreage = _parse_acreage(full_text)
                road_name = _parse_road_name(full_text)

                results.append({
                    "listing_id": listing_id,
                    "latitude": float(p_lat),
                    "longitude": float(p_lng),
                    "price": amount if amount else None,
                    "name": address or "Land for sale",
                    "description": description[:500] if description else "",
                    "agent": prop.get("customer", {}).get("branchDisplayName", "")
                             if isinstance(prop.get("customer"), dict) else "",
                    "url": listing_url,
                    "area_acres": acreage,
                    "road_name": road_name,
                })

        except Exception as e:
            logger.error(f"Rightmove scraping error: {e}")

    await asyncio.sleep(settings.scrape_delay_seconds)
    return results


def _parse_html_listings(html: str) -> list[dict]:
    """Fallback: parse listing cards from raw HTML using BeautifulSoup."""
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "lxml")
        properties = []

        for card in soup.select(".propertyCard"):
            link = card.select_one(".propertyCard-link")
            price_el = card.select_one(".propertyCard-priceValue")
            desc_el = card.select_one(".propertyCard-description")
            addr_el = card.select_one(".propertyCard-address")

            if not link:
                continue

            href = link.get("href", "")
            # Extract property ID from URL
            id_match = re.search(r'/properties/(\d+)', href)
            listing_id = id_match.group(1) if id_match else hashlib.md5(href.encode()).hexdigest()[:12]

            price_text = price_el.get_text(strip=True) if price_el else ""
            price = int(re.sub(r'[^\d]', '', price_text) or 0) if price_text else None

            properties.append({
                "id": listing_id,
                "propertyUrl": href,
                "displayAddress": addr_el.get_text(strip=True) if addr_el else "",
                "summary": desc_el.get_text(strip=True) if desc_el else "",
                "price": {"amount": price},
            })

        return properties
    except Exception as e:
        logger.debug(f"HTML fallback parsing failed: {e}")
        return []
