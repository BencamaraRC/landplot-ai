"""Shared httpx client with retry and timeout config."""

import httpx
import asyncio
import logging
import random

logger = logging.getLogger(__name__)

_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
]


def get_api_client() -> httpx.AsyncClient:
    """Get an httpx client configured for API calls (government APIs)."""
    return httpx.AsyncClient(
        timeout=httpx.Timeout(30.0, connect=10.0),
        follow_redirects=True,
        headers={"Accept": "application/json"},
    )


def get_scraping_client() -> httpx.AsyncClient:
    """Get an httpx client configured for web scraping."""
    return httpx.AsyncClient(
        timeout=httpx.Timeout(30.0, connect=10.0),
        follow_redirects=True,
        headers={
            "User-Agent": random.choice(_USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-GB,en;q=0.9",
            "Accept-Encoding": "gzip, deflate",
        },
    )


async def fetch_with_retry(
    client: httpx.AsyncClient,
    url: str,
    params: dict | None = None,
    max_retries: int = 3,
) -> httpx.Response | None:
    """Fetch a URL with exponential backoff retry."""
    for attempt in range(max_retries):
        try:
            resp = await client.get(url, params=params)
            if resp.status_code == 429:
                wait = 2 ** (attempt + 1) + random.uniform(0, 1)
                logger.warning(f"Rate limited (429), waiting {wait:.1f}s: {url}")
                await asyncio.sleep(wait)
                continue
            resp.raise_for_status()
            return resp
        except httpx.HTTPStatusError as e:
            if e.response.status_code in (403, 429) and attempt < max_retries - 1:
                wait = 2 ** (attempt + 1)
                logger.warning(f"HTTP {e.response.status_code}, retrying in {wait}s: {url}")
                await asyncio.sleep(wait)
            else:
                logger.error(f"HTTP error fetching {url}: {e}")
                return None
        except httpx.RequestError as e:
            if attempt < max_retries - 1:
                wait = 2 ** attempt
                logger.warning(f"Request error, retrying in {wait}s: {e}")
                await asyncio.sleep(wait)
            else:
                logger.error(f"Failed to fetch {url}: {e}")
                return None
    return None
