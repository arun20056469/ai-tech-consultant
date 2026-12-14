"""Task 1 HTTP client and capability checking."""

from __future__ import annotations

from typing import Any, Protocol

import httpx

from .config import get_settings


class KnowledgeClient(Protocol):
    def query(self, question: str, top_k: int = 4) -> dict[str, Any] | None: ...


class HttpKnowledgeClient:
    """Calls Task 1's public API. No imports from the Knowledge Brain package."""

    def __init__(self, base_url: str | None = None, api_key: str | None = None, timeout: float | None = None) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.knowledge_base_url).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.knowledge_api_key
        self.timeout = timeout or settings.knowledge_timeout

    def query(self, question: str, top_k: int = 4) -> dict[str, Any] | None:
        headers = {"content-type": "application/json"}
        if self.api_key:
            headers["x-api-key"] = self.api_key
        try:
            response = httpx.post(
                f"{self.base_url}/v1/query",
                json={"question": question, "top_k": top_k},
                headers=headers,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except Exception:
            return None


def check_capabilities(requirements: list[dict[str, Any]], client: KnowledgeClient) -> list[dict[str, Any]]:
    """Ask Task 1 whether each request is already supported by the product."""
    for requirement in requirements:
        result = client.query(requirement["text"])
        if not result:
            requirement["capability"] = {
                "status": "unknown",
                "confidence": 0.0,
                "citations": [],
                "recommendation": "Knowledge API unavailable; verify manually before estimating custom work.",
            }
            continue

        status = result.get("status")
        confidence = float(result.get("confidence") or 0)
        if status == "answered" and confidence >= 0.55:
            requirement["capability"] = {
                "status": "existing",
                "confidence": confidence,
                "citations": [
                    {
                        "title": citation.get("title"),
                        "url": citation.get("url"),
                        "section": citation.get("section"),
                        "quote": citation.get("quote"),
                    }
                    for citation in (result.get("citations") or [])[:2]
                ],
                "recommendation": "Configure the documented capability before proposing custom development.",
            }
        elif status in {"answered", "needs_human"}:
            requirement["capability"] = {
                "status": "partial",
                "confidence": confidence,
                "citations": [
                    {
                        "title": citation.get("title"),
                        "url": citation.get("url"),
                        "section": citation.get("section"),
                        "quote": citation.get("quote"),
                    }
                    for citation in (result.get("citations") or [])[:2]
                ],
                "recommendation": "Related documentation exists; confirm whether it satisfies the requirement.",
            }
        else:
            requirement["capability"] = {
                "status": "custom",
                "confidence": confidence,
                "citations": [],
                "recommendation": "No documented capability found; treat as custom development.",
            }
    return requirements


def capability_summary(requirements: list[dict[str, Any]]) -> dict[str, int]:
    summary = {"existing": 0, "partial": 0, "custom": 0, "unknown": 0}
    for requirement in requirements:
        status = (requirement.get("capability") or {}).get("status", "unknown")
        summary[status] = summary.get(status, 0) + 1
    return summary
