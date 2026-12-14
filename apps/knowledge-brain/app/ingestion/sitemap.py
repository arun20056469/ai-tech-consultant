"""Sitemap parsing and URL handling."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


@dataclass(frozen=True)
class SitemapEntry:
    loc: str
    lastmod: str | None = None


def normalize_url(url: str, base: str | None = None) -> str:
    """Lower-case host, drop fragments, tracking params and trailing slashes."""
    from urllib.parse import urljoin

    absolute = urljoin(base, url) if base else url
    parts = urlsplit(absolute.strip())
    query = "&".join(
        pair
        for pair in parts.query.split("&")
        if pair and not re.match(r"^(utm_|gclid|fbclid|ref=)", pair, re.I)
    )
    path = re.sub(r"/+$", "", parts.path) or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, query, ""))


def same_site(candidate: str, base: str) -> bool:
    return urlsplit(candidate).netloc.lower() == urlsplit(base).netloc.lower()


def parse_sitemap(xml_text: str) -> list[SitemapEntry]:
    """Parse a urlset or a sitemap index (index entries are returned too)."""
    root = ET.fromstring(xml_text)
    tag = root.tag.split("}")[-1]
    entries: list[SitemapEntry] = []
    if tag == "sitemapindex":
        for node in root.findall("sm:sitemap", _NS):
            loc = (node.findtext("sm:loc", default="", namespaces=_NS) or "").strip()
            if loc:
                entries.append(SitemapEntry(loc=loc, lastmod=node.findtext("sm:lastmod", namespaces=_NS)))
    else:
        for node in root.findall("sm:url", _NS):
            loc = (node.findtext("sm:loc", default="", namespaces=_NS) or "").strip()
            if loc:
                entries.append(SitemapEntry(loc=loc, lastmod=node.findtext("sm:lastmod", namespaces=_NS)))
    return entries


def sitemap_entries_from_file(path) -> list[SitemapEntry]:
    return parse_sitemap(path.read_text(encoding="utf-8"))
