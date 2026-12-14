"""Grounded answering with citations, abstention and escalation."""

from __future__ import annotations

import time
from typing import Any

from ..config import Settings, get_settings
from ..db import json_dumps, new_id, session, utcnow
from ..text import best_quote, sanitize_untrusted, tokenize
from .index import ScoredEntry, search
from .llm import generate_answer


def _confidence(coverage: float, score: float) -> float:
    value = 0.42 + 0.40 * coverage + 0.13 * min(score, 1.0)
    return round(max(0.05, min(0.95, value)), 3)


def _build_citations(results: list[ScoredEntry], question: str) -> list[dict[str, Any]]:
    citations: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    per_article: dict[str, int] = {}
    if not results:
        return citations
    min_score = max(0.22, 0.50 * results[0].score)
    for item in results:
        entry = item.entry
        if item.coverage < 0.25 or item.score < min_score:
            continue
        key = (entry.article_id, entry.section)
        if key in seen or per_article.get(entry.article_id, 0) >= 2:
            continue
        seen.add(key)
        per_article[entry.article_id] = per_article.get(entry.article_id, 0) + 1
        citations.append(
            {
                "article_id": entry.article_id,
                "title": entry.title,
                "url": entry.url,
                "section": entry.section,
                "quote": best_quote(entry.text, question),
                "image_refs": [entry.image_url] if entry.image_url else [],
            }
        )
        if len(citations) >= 3:
            break
    return citations


def _extractive_answer(question: str, results: list[ScoredEntry]) -> str:
    """Compose a readable answer from the highest-overlap sentences."""
    question_terms = set(tokenize(question))
    candidates: list[tuple[float, str]] = []
    for item in results[:3]:
        for sentence in sanitize_untrusted(item.entry.text).replace("\n", " ").split(". "):
            sentence = sentence.strip().lstrip("- ").rstrip(".")
            if len(sentence.split()) < 4:
                continue
            overlap = len(set(tokenize(sentence)) & question_terms)
            if overlap:
                candidates.append((overlap, sentence))
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    chosen: list[str] = []
    seen: set[str] = set()
    for _score, sentence in candidates:
        fingerprint = sentence[:60].lower()
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        chosen.append(sentence)
        if len(chosen) == 3:
            break
    if not chosen:
        chosen = [best_quote(results[0].entry.text, question)]
    body = ". ".join(chosen).strip()
    if not body.endswith("."):
        body += "."
    best = results[0].entry
    section = f" ({best.section})" if best.section else ""
    return f"According to the help center article \"{best.title}\"{section}: {body}"


def _create_escalation(question: str, request_id: str) -> str:
    ticket_id = new_id("esc")
    with session() as conn:
        conn.execute(
            "INSERT INTO escalations(escalation_id, question, status, request_id, created_at) VALUES(?,?,?,?,?)",
            (ticket_id, question, "open", request_id, utcnow()),
        )
        conn.commit()
    return ticket_id


def answer_question(
    question: str,
    top_k: int | None = None,
    filters: dict[str, Any] | None = None,
    conversation_id: str | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    started = time.monotonic()
    request_id = new_id("req")
    question = question.strip()
    top_k = top_k or settings.top_k_default
    filters = filters or {}

    results = search(question, top_k=max(top_k * 2, top_k))
    status = "answered"
    if not results:
        status = "no_evidence"
    else:
        best = results[0]
        if best.coverage <= 0.0:
            status = "no_evidence"
        elif best.coverage < 0.30 and best.vector < 0.22:
            status = "no_evidence"
        elif best.coverage < 0.45 and not (best.coverage >= 0.35 and best.vector >= 0.25):
            status = "needs_human"

    citations = _build_citations(results[:top_k], question) if status == "answered" else []
    answer = ""
    confidence = 0.0
    used_evidence_ids: list[str] = []

    if status == "answered":
        confidence = _confidence(results[0].coverage, results[0].score)
        llm_result = None
        if settings.llm_active:
            evidence = [
                {
                    "evidence_id": f"E{index + 1}",
                    "title": item.entry.title,
                    "section": item.entry.section,
                    "text": item.entry.text,
                }
                for index, item in enumerate(results[:top_k])
            ]
            llm_result = generate_answer(question, evidence, settings.anthropic_api_key or "", settings.anthropic_model)
        if llm_result and not llm_result.get("insufficient") and llm_result.get("answer"):
            answer = str(llm_result["answer"]).strip()
            used_evidence_ids = list(llm_result.get("used_evidence_ids", []))
            if used_evidence_ids:
                chosen = [item for index, item in enumerate(results[:top_k]) if f"E{index + 1}" in used_evidence_ids]
                if chosen:
                    citations = _build_citations(chosen, question)
            confidence = round(float(llm_result.get("confidence", confidence) or confidence), 3)
        else:
            answer = _extractive_answer(question, results)
            used_evidence_ids = [f"E{i + 1}" for i in range(min(3, len(results)))]

    escalation_created = False
    ticket_id: str | None = None
    if status == "no_evidence":
        answer = (
            "I could not find enough information in the help center to answer this "
            "confidently. I have escalated the question for a human expert instead "
            "of guessing."
        )
        ticket_id = _create_escalation(question, request_id)
        escalation_created = True
    elif status == "needs_human":
        answer = (
            "The help center has related material, but not enough to answer this "
            "safely. I have asked a human expert to review it."
        )
        ticket_id = _create_escalation(question, request_id)
        escalation_created = True

    latency_ms = (time.monotonic() - started) * 1000
    with session() as conn:
        conn.execute(
            "INSERT INTO query_log(request_id, question, status, confidence, latency_ms, citations, created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (request_id, question, status, confidence, latency_ms, len(citations), utcnow()),
        )
        conn.commit()

    return {
        "answer": answer,
        "status": status,
        "confidence": confidence,
        "citations": citations,
        "escalation": {"created": escalation_created, "ticket_id": ticket_id},
        "request_id": request_id,
        "conversation_id": conversation_id,
        "latency_ms": round(latency_ms, 1),
        "evidence_ids": used_evidence_ids,
        "model": settings.anthropic_model if settings.llm_active else "extractive-offline",
    }
