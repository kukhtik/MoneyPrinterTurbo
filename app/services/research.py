"""
Wikipedia-based fact sourcing for the USSR micro-documentary pipeline.

Free, multi-language, returns the source URL for citation. Routed through the
configured proxy (config.proxy) so it works behind the tunnel. Wikimedia
requires a descriptive User-Agent.
"""

import requests
from loguru import logger

from app.config import config

_UA = {"User-Agent": "MoneyPrinterTurbo-docs/1.0 (educational micro-documentaries)"}
_TIMEOUT = (15, 30)


def _get(url, params=None):
    return requests.get(url, headers=_UA, params=params, proxies=config.proxy, timeout=_TIMEOUT)


def find_article(query: str, lang: str = "en"):
    """Best-matching Wikipedia article title for a free-text query, or None."""
    url = f"https://{lang}.wikipedia.org/w/api.php"
    params = {
        "action": "query", "list": "search", "srsearch": query,
        "srlimit": 1, "srnamespace": 0, "format": "json",
    }
    try:
        hits = _get(url, params).json().get("query", {}).get("search", [])
        return hits[0]["title"] if hits else None
    except Exception as e:
        logger.warning(f"wiki search failed for {query!r}: {e}")
        return None


def get_fact(title: str, lang: str = "en", chars: int = 1600):
    """Return {title, extract, url, lang} for a Wikipedia article, or None.
    Uses the intro extract (fuller than the REST summary)."""
    url = f"https://{lang}.wikipedia.org/w/api.php"
    params = {
        "action": "query", "prop": "extracts|info", "titles": title,
        "exintro": 1, "explaintext": 1, "exchars": chars, "inprop": "url",
        "redirects": 1, "format": "json",
    }
    try:
        pages = _get(url, params).json().get("query", {}).get("pages", {})
        if not pages:
            return None
        page = next(iter(pages.values()))
        extract = (page.get("extract") or "").strip()
        if not extract:
            return None
        return {
            "title": page.get("title", title),
            "extract": extract,
            "url": page.get("fullurl", f"https://{lang}.wikipedia.org/wiki/{title.replace(' ', '_')}"),
            "lang": lang,
        }
    except Exception as e:
        logger.warning(f"wiki fetch failed for {title!r}: {e}")
        return None


def research_topic(query: str, lang: str = "en"):
    """Search then fetch. Returns a grounded fact dict or None."""
    title = find_article(query, lang) or query
    return get_fact(title, lang)
