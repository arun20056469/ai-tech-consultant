"""Hybrid retrieval: BM25 lexical ranking blended with hashing embeddings."""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass, field
from typing import Any

from ..config import Settings, get_settings
from ..db import get_index_version, json_loads, session
from ..embedding import cosine, get_embedder
from ..text import expand_query, sanitize_untrusted, term_counts, tokenize

BM25_K1 = 1.5
BM25_B = 0.75


@dataclass
class IndexEntry:
    chunk_id: str
    article_id: str
    title: str
    url: str
    section: str
    text: str
    kind: str
    image_url: str | None
    embedding: list[float]
    token_count: int
    search_text: str = ""
    tf: dict[str, int] = field(default_factory=dict)


@dataclass
class ScoredEntry:
    entry: IndexEntry
    bm25: float
    vector: float
    score: float
    coverage: float
    matched_terms: list[str]

    def as_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.entry.chunk_id,
            "article_id": self.entry.article_id,
            "title": self.entry.title,
            "url": self.entry.url,
            "section": self.entry.section,
            "text": self.entry.text,
            "kind": self.entry.kind,
            "image_url": self.entry.image_url,
            "bm25": round(self.bm25, 4),
            "vector": round(self.vector, 4),
            "score": round(self.score, 4),
            "coverage": round(self.coverage, 4),
        }


class HybridIndex:
    def __init__(self, entries: list[IndexEntry]) -> None:
        self.entries = entries
        self.df: dict[str, int] = {}
        self.avg_len = 0.0
        self._build()

    def _build(self) -> None:
        total = 0
        for entry in self.entries:
            entry.search_text = entry.search_text or entry.text
            entry.tf = term_counts(entry.search_text)
            entry.token_count = max(entry.token_count, len(entry.search_text.split()))
            total += entry.token_count
            for term in entry.tf:
                self.df[term] = self.df.get(term, 0) + 1
        self.avg_len = (total / len(self.entries)) if self.entries else 0.0

    def _idf(self, term: str) -> float:
        n = len(self.entries)
        df = self.df.get(term, 0)
        return math.log(1 + (n - df + 0.5) / (df + 0.5))

    def search(self, query: str, top_k: int, filters: dict[str, Any] | None = None) -> list[ScoredEntry]:
        filters = filters or {}
        expanded_query = expand_query(query)
        query_terms = list(dict.fromkeys(term_counts(expanded_query)))
        if not query_terms or not self.entries:
            return []
        query_embedding = get_embedder().embed(expanded_query)
        query_unigrams = set(tokenize(expanded_query))
        # IDF-weighted coverage: a question that asks about a term the corpus
        # never mentions (for example a refund *policy*) cannot score highly
        # just because a generic word like "plan" matched.
        query_weight = {term: self._idf(term) for term in query_unigrams}
        total_weight = sum(query_weight.values()) or 1.0

        scored: list[ScoredEntry] = []
        for entry in self.entries:
            if filters.get("status") == "active" and not entry.text:
                continue
            bm25 = 0.0
            matched: list[str] = []
            for term in query_terms:
                tf = entry.tf.get(term, 0)
                if not tf:
                    continue
                denom = tf + BM25_K1 * (1 - BM25_B + BM25_B * entry.token_count / (self.avg_len or 1))
                bm25 += self._idf(term) * tf * (BM25_K1 + 1) / denom
                matched.append(term)
            vector = max(0.0, cosine(query_embedding, entry.embedding))
            entry_tokens = set(tokenize(entry.search_text or entry.text))
            matched_weight = sum(weight for term, weight in query_weight.items() if term in entry_tokens)
            coverage = matched_weight / total_weight
            if bm25 <= 0 and vector < 0.05:
                continue
            scored.append(
                ScoredEntry(
                    entry=entry,
                    bm25=bm25,
                    vector=vector,
                    score=0.0,
                    coverage=coverage,
                    matched_terms=matched,
                )
            )

        if not scored:
            return []
        max_bm25 = max(item.bm25 for item in scored) or 1.0
        for item in scored:
            item.score = 0.62 * (item.bm25 / max_bm25) + 0.38 * min(1.0, item.vector)
        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[: max(1, top_k)]


_cache: dict[str, Any] = {"version": None, "index": None}
_lock = threading.Lock()


def load_entries() -> list[IndexEntry]:
    with session() as conn:
        rows = conn.execute(
            """
            SELECT c.chunk_id, c.article_id, c.kind, c.section, c.text, c.embedding,
                   c.token_count, c.image_url, a.title, a.url
            FROM chunks c
            JOIN articles a ON a.article_id = c.article_id AND a.version = c.version
            WHERE a.active = 1
            ORDER BY a.url, c.ordinal
            """
        ).fetchall()
    entries: list[IndexEntry] = []
    for row in rows:
        text = sanitize_untrusted(row["text"])
        if not text:
            continue
        entries.append(
            IndexEntry(
                chunk_id=row["chunk_id"],
                article_id=row["article_id"],
                title=row["title"],
                url=row["url"],
                section=row["section"] or "",
                text=text,
                kind=row["kind"],
                image_url=row["image_url"],
                embedding=json_loads(row["embedding"], []) or [],
                token_count=int(row["token_count"]),
                search_text=f"{row['title']}\n{row['section'] or ''}\n{text}",
            )
        )
    return entries


def get_index(settings: Settings | None = None) -> HybridIndex:
    settings = settings or get_settings()
    with session() as conn:
        version = get_index_version(conn)
    with _lock:
        if _cache["version"] != version or _cache["index"] is None:
            _cache["index"] = HybridIndex(load_entries())
            _cache["version"] = version
        return _cache["index"]


def invalidate_cache() -> None:
    with _lock:
        _cache["version"] = None
        _cache["index"] = None


def search(query: str, top_k: int = 6) -> list[ScoredEntry]:
    return get_index().search(query, top_k)
