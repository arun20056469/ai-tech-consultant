"""Local fixture source: a small, self-contained mirror of a help center.

The same ingestion code path is used for the fixture mirror and a live sitemap;
only the fetcher differs. This keeps the demo repeatable without hammering a
third-party site and without requiring network access in CI.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin

from .sitemap import SitemapEntry, parse_sitemap

FIXTURE_BASE_URL = "https://help.brightlaunch.example"


@dataclass(frozen=True)
class LocalPage:
    url: str
    html: str
    lastmod: str | None


def load_fixture_sitemap(fixtures_dir: Path) -> list[SitemapEntry]:
    path = fixtures_dir / "sitemap.xml"
    if not path.exists():
        return []
    return parse_sitemap(path.read_text(encoding="utf-8"))


def page_path_for(fixtures_dir: Path, loc: str) -> Path:
    """Map a sitemap loc such as /articles/x.html to a file in the fixture dir."""
    if loc.startswith("http"):
        from urllib.parse import urlsplit

        loc = urlsplit(loc).path
    relative = loc.lstrip("/")
    return fixtures_dir / relative


def load_local_pages(fixtures_dir: Path) -> list[LocalPage]:
    pages: list[LocalPage] = []
    for entry in load_fixture_sitemap(fixtures_dir):
        path = page_path_for(fixtures_dir, entry.loc)
        if not path.exists():
            continue
        url = entry.loc if entry.loc.startswith("http") else urljoin(FIXTURE_BASE_URL + "/", entry.loc.lstrip("/"))
        pages.append(LocalPage(url=url, html=path.read_text(encoding="utf-8"), lastmod=entry.lastmod))
    return pages
