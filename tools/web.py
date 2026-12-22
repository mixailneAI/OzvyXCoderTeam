"""Web tools: fetch pages, read docs as text, key-less search.

Search uses the DuckDuckGo HTML endpoint (no API key). It is markup-based and may
break if that markup changes; failures return an empty list, never fabricated hits.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlparse

import requests

SEARCH_URL = "https://html.duckduckgo.com/html/"
DEFAULT_TIMEOUT = 10.0
MAX_FETCH = 200_000
MAX_DOCS = 20_000

_SCRIPT = re.compile(r"(?is)<(script|style)\b.*?</\1>")
_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")
_RESULT = re.compile(
    r"""class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>""", re.S)


def strip_html(html: str) -> str:
    text = _SCRIPT.sub(" ", html)
    return _WS.sub(" ", _TAG.sub(" ", text)).strip()


def fetch_url(url: str, timeout: float = DEFAULT_TIMEOUT) -> str:
    """Raw response text, or an empty string on any failure."""
    try:
        response = requests.get(url, timeout=timeout,
                                headers={"User-Agent": "OzvyXCoderTeam"})
    except requests.RequestException:
        return ""
    if response.status_code >= 400:
        return ""
    return response.text[:MAX_FETCH]


def read_docs(url: str, timeout: float = DEFAULT_TIMEOUT) -> str:
    return strip_html(fetch_url(url, timeout))[:MAX_DOCS]


def _resolve_href(href: str) -> str:
    if href.startswith("//"):
        href = "https:" + href
    parsed = urlparse(href)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        return unquote(target) if target else ""
    return href if parsed.scheme in ("http", "https") else ""


def web_search(query: str, limit: int = 5, timeout: float = DEFAULT_TIMEOUT) -> list[dict]:
    if not query.strip():
        return []
    try:
        response = requests.get(SEARCH_URL, params={"q": query}, timeout=timeout,
                                headers={"User-Agent": "OzvyXCoderTeam"})
    except requests.RequestException:
        return []
    if response.status_code >= 400:
        return []
    found: list[dict] = []
    for href, title in _RESULT.findall(response.text):
        url = _resolve_href(href)
        if not url:
            continue
        found.append({"title": strip_html(title), "url": url})
        if len(found) >= limit:
            break
    return found
