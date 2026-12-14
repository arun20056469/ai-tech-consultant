"""Knowledge Brain ingestion: sitemap fetch, polite crawling and indexing."""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from ..config import Settings, get_settings
from ..db import bump_index_version, json_dumps, new_id, session, utcnow
from ..embedding import get_embedder
from ..text import word_count
from .fixture import FIXTURE_BASE_URL, load_local_pages
from .parser import ParsedArticle, parse_article
from .sitemap import SitemapEntry, normalize_url, parse_sitemap, same_site


@dataclass
class Document:
    url: str
    html: str
    lastmod: str | None = None


@dataclass
class IngestResult:
    job_id: str
    source: str
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    removed: int = 0
    failed: int = 0
    chunks: int = 0
    images: int = 0
    duration_ms: float = 0.0

    def as_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "source": self.source,
            "status": "completed" if not self.failed else "completed_with_errors",
            "added": self.added,
            "updated": self.updated,
            "unchanged": self.unchanged,
            "removed": self.removed,
            "failed": self.failed,
            "chunks": self.chunks,
            "images": self.images,
            "duration_ms": round(self.duration_ms, 1),
        }


class PoliteFetcher:
    """Bounded, retrying HTTP fetcher that honours robots.txt and rate limits."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._last_request = 0.0
        self._robots: dict[str, RobotFileParser | None] = {}

    def _wait(self) -> None:
        elapsed = time.monotonic() - self._last_request
        remaining = self.settings.crawl_delay_seconds - elapsed
        if remaining > 0:
            time.sleep(remaining)
        self._last_request = time.monotonic()

    def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            parser = RobotFileParser()
            parser.set_url(origin + "/robots.txt")
            try:
                parser.read()
            except Exception:
                parser = None
            self._robots[origin] = parser
        parser = self._robots[origin]
        if parser is None:
            return True
        try:
            return parser.can_fetch(self.settings.crawl_user_agent, url)
        except Exception:
            return True

    def get(self, url: str) -> str:
        if not self.allowed(url):
            raise PermissionError(f"robots.txt disallows {url}")
        last_error: Exception | None = None
        for attempt in range(self.settings.crawl_max_retries + 1):
            self._wait()
            request = urllib.request.Request(
                url,
                headers={"User-Agent": self.settings.crawl_user_agent, "Accept": "text/html,application/xml"},
            )
            try:
                with urllib.request.urlopen(request, timeout=self.settings.crawl_timeout_seconds) as response:
                    charset = response.headers.get_content_charset() or "utf-8"
                    return response.read().decode(charset, errors="replace")
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code in {400, 401, 403, 404, 410}:
                    break
                time.sleep(min(2**attempt * 0.5, 8))
            except Exception as exc:  # network errors, timeouts
                last_error = exc
                time.sleep(min(2**attempt * 0.5, 8))
        raise RuntimeError(f"failed to fetch {url}: {last_error}")


def crawl_sitemap(sitemap_url: str, fetcher: PoliteFetcher) -> list[Document]:
    """Fetch a sitemap (or sitemap index) and return the pages it lists."""
    raw = fetcher.get(sitemap_url)
    entries = parse_sitemap(raw)
    if any(entry.loc.endswith(".xml") for entry in entries):
        expanded: list[SitemapEntry] = []
        for entry in entries:
            if entry.loc.endswith(".xml") and same_site(entry.loc, sitemap_url):
                try:
                    expanded.extend(parse_sitemap(fetcher.get(entry.loc)))
                except Exception:
                    continue
        entries = expanded

    documents: list[Document] = []
    seen: set[str] = set()
    for entry in entries:
        url = normalize_url(urljoin(sitemap_url, entry.loc))
        if url in seen or not same_site(url, sitemap_url):
            continue
        seen.add(url)
        try:
            documents.append(Document(url=url, html=fetcher.get(url), lastmod=entry.lastmod))
        except Exception:
            continue
    return documents


def _content_hash(article: ParsedArticle) -> str:
    payload = "\n".join(
        [article.title, article.body_text]
        + [f"{image.url}|{image.description}" for image in article.images]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _article_id(url: str) -> str:
    return "art_" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:14]


def _chunk_id(article_id: str, version: int, ordinal: int, kind: str) -> str:
    return f"{article_id}:v{version}:{kind}:{ordinal}"


def _chunk_text(title: str, section: str, text: str) -> str:
    return f"{title}\n{section}\n{text}".strip()


def _write_article(conn, article: ParsedArticle, source: str) -> tuple[str, int, int, int]:
    """Insert a new active version. Returns (status, chunks, images, version)."""
    url = normalize_url(article.url)
    article_id = _article_id(url)
    content_hash = _content_hash(article)
    now = utcnow()

    active = conn.execute(
        "SELECT version, content_hash FROM articles WHERE article_id=? AND active=1",
        (article_id,),
    ).fetchone()
    if active and active["content_hash"] == content_hash:
        conn.execute(
            "UPDATE articles SET last_seen=? WHERE article_id=? AND version=?",
            (now, article_id, active["version"]),
        )
        return "unchanged", 0, 0, int(active["version"])

    max_version = conn.execute(
        "SELECT COALESCE(MAX(version), 0) AS version FROM articles WHERE article_id=?",
        (article_id,),
    ).fetchone()["version"]
    version = int(max_version) + 1

    conn.execute("UPDATE articles SET active=0 WHERE article_id=?", (article_id,))
    conn.execute(
        "INSERT INTO articles(article_id, version, url, title, canonical_url, content_hash, active, source, first_seen, last_seen) "
        "VALUES(?,?,?,?,?,?,1,?,?,?)",
        (article_id, version, url, article.title, article.canonical_url, content_hash, source, now, now),
    )

    embedder = get_embedder()
    chunk_count = 0
    for ordinal, section in enumerate(article.sections):
        if not section.text.strip():
            continue
        chunk_id = _chunk_id(article_id, version, ordinal, "text")
        search_text = _chunk_text(article.title, section.heading, section.text)
        conn.execute(
            "INSERT INTO chunks(chunk_id, article_id, version, kind, section, ordinal, text, embedding, token_count, content_hash) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                chunk_id,
                article_id,
                version,
                "text",
                section.heading,
                ordinal,
                section.text,
                json_dumps(embedder.embed(search_text)),
                word_count(search_text),
                content_hash,
            ),
        )
        chunk_count += 1

    image_count = 0
    for index, image in enumerate(article.images):
        if image.status != "described" or not image.description:
            continue
        image_chunk_id = _chunk_id(article_id, version, 10_000 + index, "image")
        search_text = _chunk_text(
            article.title,
            f"Screenshot description: {image.caption or image.alt}",
            image.description,
        )
        conn.execute(
            "INSERT INTO chunks(chunk_id, article_id, version, kind, section, ordinal, text, embedding, token_count, image_url) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                image_chunk_id,
                article_id,
                version,
                "image",
                "Screenshot",
                10_000 + index,
                image.description,
                json_dumps(embedder.embed(search_text)),
                word_count(search_text),
                image.url,
            ),
        )
        conn.execute(
            "INSERT INTO images(image_id, article_id, version, url, alt, description, status, created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                new_id("img"),
                article_id,
                version,
                image.url,
                image.alt,
                image.description,
                image.status,
                now,
            ),
        )
        chunk_count += 1
        image_count += 1

    status = "updated" if active else "added"
    return status, chunk_count, image_count, version


def ingest_documents(
    documents: list[Document],
    source: str,
    removed_urls: list[str] | None = None,
    settings: Settings | None = None,
) -> IngestResult:
    settings = settings or get_settings()
    started = time.monotonic()
    result = IngestResult(job_id=new_id("job"), source=source)
    now = utcnow()

    with session() as conn:
        conn.execute(
            "INSERT INTO jobs(job_id, status, source, started_at) VALUES(?,?,?,?)",
            (result.job_id, "running", source, now),
        )
        conn.commit()

        for document in documents:
            url = normalize_url(document.url)
            try:
                article = parse_article(document.html, url)
                status, chunks, images, _version = _write_article(conn, article, source)
                result.chunks += chunks
                result.images += images
                if status == "added":
                    result.added += 1
                elif status == "updated":
                    result.updated += 1
                else:
                    result.unchanged += 1
                conn.execute(
                    "INSERT INTO job_items(job_id, url, status, detail, updated_at) VALUES(?,?,?,?,?) "
                    "ON CONFLICT(job_id, url) DO UPDATE SET status=excluded.status, detail=excluded.detail, updated_at=excluded.updated_at",
                    (result.job_id, url, status, f"{chunks} chunks", now),
                )
            except Exception as exc:  # one bad page must not abort the batch
                result.failed += 1
                conn.execute(
                    "INSERT INTO job_items(job_id, url, status, detail, updated_at) VALUES(?,?,?,?,?) "
                    "ON CONFLICT(job_id, url) DO UPDATE SET status=excluded.status, detail=excluded.detail, updated_at=excluded.updated_at",
                    (result.job_id, url, "failed", str(exc)[:500], now),
                )
            conn.commit()

        live_urls = {normalize_url(document.url) for document in documents}
        removable = removed_urls if removed_urls is not None else []
        if removed_urls is None:
            active_rows = conn.execute("SELECT DISTINCT url FROM articles WHERE active=1").fetchall()
            active_urls = [row["url"] for row in active_rows]
            if source in {"fixtures", "test-sync"}:
                # Fixture mirrors own only the help-center namespace; expert answers
                # and other partial ingests must survive a sitemap sync.
                scope_prefix = FIXTURE_BASE_URL
                removable = [
                    url for url in active_urls if url.startswith(scope_prefix) and url not in live_urls
                ]
            elif source.startswith("http"):
                removable = [url for url in active_urls if same_site(url, source) and url not in live_urls]
            else:
                removable = [url for url in active_urls if url not in live_urls]
        for url in removable:
            article_id = _article_id(url)
            cursor = conn.execute(
                "UPDATE articles SET active=0 WHERE article_id=? AND active=1", (article_id,)
            )
            if cursor.rowcount:
                result.removed += 1
                conn.execute(
                    "INSERT INTO job_items(job_id, url, status, detail, updated_at) VALUES(?,?,?,?,?) "
                    "ON CONFLICT(job_id, url) DO UPDATE SET status=excluded.status, detail=excluded.detail, updated_at=excluded.updated_at",
                    (result.job_id, url, "removed", "removed from sitemap", now),
                )

        if result.added or result.updated or result.removed:
            bump_index_version(conn)

        result.duration_ms = (time.monotonic() - started) * 1000
        summary = json_dumps(result.as_dict())
        conn.execute(
            "UPDATE jobs SET status=?, summary=?, finished_at=? WHERE job_id=?",
            ("completed_with_errors" if result.failed else "completed", summary, utcnow(), result.job_id),
        )
        conn.commit()

    return result


def ingest_fixtures(settings: Settings | None = None) -> IngestResult:
    settings = settings or get_settings()
    pages = load_local_pages(Path(settings.fixtures_dir))
    if not pages:
        raise FileNotFoundError(f"no fixture pages found in {settings.fixtures_dir}")
    documents = [Document(url=page.url, html=page.html, lastmod=page.lastmod) for page in pages]
    return ingest_documents(documents, source="fixtures", settings=settings)


def ingest_sitemap(sitemap_url: str, settings: Settings | None = None) -> IngestResult:
    settings = settings or get_settings()
    fetcher = PoliteFetcher(settings)
    documents = crawl_sitemap(sitemap_url, fetcher)
    if not documents:
        raise RuntimeError(f"no pages fetched from {sitemap_url}")
    return ingest_documents(documents, source=sitemap_url, settings=settings)


def seed_text_document(url: str, title: str, body: str, settings: Settings | None = None) -> IngestResult:
    """Convenience for tests and for ingesting expert-reviewed answers.

    This is a partial ingest, so it must never apply sitemap-removal semantics to
    the rest of the corpus.
    """
    html = f"<html><head><title>{title}</title></head><body><main><h1>{title}</h1><p>{body}</p></main></body></html>"
    return ingest_documents([Document(url=url, html=html)], source="expert", removed_urls=[], settings=settings)


def discover_fixture_urls() -> list[str]:
    return [page.url for page in load_local_pages(get_settings().fixtures_dir)]


__all__ = [
    "Document",
    "IngestResult",
    "PoliteFetcher",
    "crawl_sitemap",
    "ingest_documents",
    "ingest_fixtures",
    "ingest_sitemap",
    "seed_text_document",
    "FIXTURE_BASE_URL",
]
