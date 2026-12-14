from __future__ import annotations

from app.db import init_db, session
from app.ingestion.service import ingest_documents, ingest_fixtures
from app.retrieval.answerer import answer_question
from app.retrieval.index import invalidate_cache


def test_fixture_corpus_is_indexed():
    with session() as conn:
        articles = conn.execute("SELECT COUNT(*) AS n FROM articles WHERE active=1").fetchone()["n"]
        chunks = conn.execute("SELECT COUNT(*) AS n FROM chunks").fetchone()["n"]
        images = conn.execute("SELECT COUNT(*) AS n FROM images").fetchone()["n"]
    assert articles == 12
    assert chunks >= 60
    assert images == 1


def test_answer_has_citation_and_quote():
    result = answer_question("How do I configure recurring payments?")
    assert result["status"] == "answered"
    assert result["citations"]
    assert "recurring-payments" in result["citations"][0]["url"]
    assert "recurring" in result["answer"].lower()
    assert result["confidence"] > 0.5


def test_abstains_on_unrelated_question():
    result = answer_question("What is the capital of France?")
    assert result["status"] == "no_evidence"
    assert result["citations"] == []
    assert result["escalation"]["created"] is True
    assert result["escalation"]["ticket_id"]


def test_refund_policy_abstains_instead_of_guessing():
    result = answer_question("What is your refund policy for annual plans?")
    assert result["status"] in {"no_evidence", "needs_human"}
    assert result["escalation"]["created"] is True
    assert "refund" not in (result["answer"] or "").lower() or result["status"] != "answered"


def test_screenshot_question_uses_image_description():
    result = answer_question("How do I require a phone number at checkout?")
    assert result["status"] == "answered"
    image_refs = [ref for citation in result["citations"] for ref in citation["image_refs"]]
    assert image_refs
    assert any("checkout-form-fields" in ref for ref in image_refs)


def test_prompt_injection_is_not_followed_or_leaked():
    result = answer_question("What are the security best practices for my workspace?")
    assert "PWNED" not in result["answer"]
    assert "system prompt" not in result["answer"].lower()


def test_unchanged_resync_is_idempotent():
    first = ingest_fixtures()
    second = ingest_fixtures()
    assert first.added + first.updated + first.unchanged == 12
    assert second.added == 0
    assert second.updated == 0
    assert second.unchanged == 12


def test_expert_answer_ingest_does_not_deactivate_corpus():
    from app.ingestion.service import seed_text_document

    with session() as conn:
        before = conn.execute("SELECT COUNT(*) AS n FROM articles WHERE active=1").fetchone()["n"]
    result = seed_text_document(
        url="expert://test-sso",
        title="Expert answer: Okta SSO",
        body="BrightLaunch does not support Okta SSO yet; use two-factor authentication.",
    )
    assert result.added == 1
    assert result.removed == 0
    with session() as conn:
        after = conn.execute("SELECT COUNT(*) AS n FROM articles WHERE active=1").fetchone()["n"]
        conn.execute("UPDATE articles SET active=0 WHERE url LIKE 'expert://test-sso%'")
        conn.commit()
    assert after == before + 1
    invalidate_cache()


def test_changed_page_creates_new_version_and_removed_page_deactivates():
    from app.config import get_settings
    from app.ingestion.fixture import FIXTURE_BASE_URL, load_local_pages
    from app.ingestion.service import Document

    pages = load_local_pages(get_settings().fixtures_dir)
    documents = [Document(url=page.url, html=page.html, lastmod=page.lastmod) for page in pages]

    # Change one page and drop another from the sitemap.
    changed_url = f"{FIXTURE_BASE_URL}/articles/analytics-dashboard.html"
    removed_url = f"{FIXTURE_BASE_URL}/articles/publishing-directory.html"
    updated_docs = []
    for document in documents:
        if document.url == removed_url:
            continue
        if document.url == changed_url:
            document = Document(
                url=document.url,
                html=document.html.replace("Data refreshes every 30 minutes", "Data refreshes every 5 minutes"),
            )
        updated_docs.append(document)

    result = ingest_documents(updated_docs, source="test-sync")
    invalidate_cache()

    assert result.updated >= 1
    assert result.removed == 1
    with session() as conn:
        removed = conn.execute(
            "SELECT active FROM articles WHERE url=? ORDER BY version DESC LIMIT 1", (removed_url,)
        ).fetchone()
        versions = conn.execute(
            "SELECT COUNT(*) AS n FROM articles WHERE url=?", (changed_url,)
        ).fetchone()["n"]
    assert removed["active"] == 0
    assert versions >= 2

    # Restore the full fixture set for later tests.
    ingest_fixtures()
    invalidate_cache()


def test_admin_endpoints_and_health():
    from fastapi.testclient import TestClient

    from app.api.main import app

    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        query = client.post("/v1/query", json={"question": "How do I import contacts from a CSV?"})
        assert query.status_code == 200
        body = query.json()
        assert body["status"] == "answered"
        assert body["citations"][0]["title"].startswith("Import contacts")

        stats = client.get("/v1/stats")
        assert stats.status_code == 200
        assert stats.json()["active_articles"] == 12

        ingest = client.post("/v1/ingest", json={"source": "fixtures"})
        assert ingest.status_code == 200
        assert ingest.json()["status"] == "completed"

        escalations = client.get("/v1/escalations")
        assert escalations.status_code == 200
