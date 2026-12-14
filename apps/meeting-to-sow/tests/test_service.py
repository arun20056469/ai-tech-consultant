from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.config import APP_DIR, Settings
from app.service import ApprovalRequiredError, NotFoundError, SowService

FIXTURES = APP_DIR / "fixtures" / "transcripts"


class FakeKnowledge:
    """Stands in for Task 1's HTTP API so tests stay offline."""

    def __init__(self) -> None:
        self.questions: list[str] = []

    def query(self, question: str, top_k: int = 4) -> dict[str, Any] | None:
        self.questions.append(question)
        lowered = question.lower()
        if "recurring" in lowered:
            return {
                "status": "answered",
                "confidence": 0.92,
                "citations": [
                    {
                        "title": "Recurring payments",
                        "url": "https://help.example.com/billing/recurring-payments",
                        "section": "Enable recurring billing",
                        "quote": "Turn on monthly recurring payments in Billing settings.",
                    }
                ],
            }
        if "phone number" in lowered:
            return {
                "status": "answered",
                "confidence": 0.81,
                "citations": [
                    {
                        "title": "Checkout fields",
                        "url": "https://help.example.com/checkout/fields",
                        "section": "Required fields",
                        "quote": "Mark the phone number field as required.",
                    }
                ],
            }
        if "search" in lowered:
            return {"status": "needs_human", "confidence": 0.25, "citations": []}
        return {"status": "not_found", "confidence": 0.0, "citations": []}


@pytest.fixture()
def service(tmp_path: Path) -> SowService:
    settings = Settings(db_path=tmp_path / "meeting.db", transcripts_dir=FIXTURES)
    instance = SowService(FakeKnowledge(), settings)
    instance.init()
    return instance


def test_init_seeds_three_role_play_transcripts(service: SowService) -> None:
    transcripts = service.list_transcripts()
    assert len(transcripts) == 3
    assert any("Northwind" in item["name"] or "directory" in item["name"].lower() for item in transcripts)


def test_analyze_records_capabilities_and_draft_proposal(service: SowService) -> None:
    project = service.analyze("tr_01_directory_redesign", project_name="Northwind directory")
    assert project["approval_status"] == "draft"
    state = project["state"]
    assert len(state["requirements"]) >= 10
    assert state["capability_summary"]["existing"] >= 2
    recurring = next(item for item in state["requirements"] if "recurring" in item["text"])
    assert recurring["capability"]["status"] == "existing"
    assert recurring["capability"]["citations"][0]["title"] == "Recurring payments"
    assert "DRAFT" in project["proposal_md"]
    assert "requires human approval" in project["proposal_md"]
    assert "15,000" in project["proposal_md"]


def test_export_is_blocked_until_a_human_approves(service: SowService) -> None:
    project = service.analyze("tr_01_directory_redesign")
    with pytest.raises(ApprovalRequiredError):
        service.export_proposal(project["project_id"])

    approved = service.approve(project["project_id"], "Priya Raman")
    assert approved["approval_status"] == "approved"
    assert approved["approved_by"] == "Priya Raman"
    exported = service.export_proposal(project["project_id"])
    assert "APPROVED by Priya Raman" in exported["markdown"]


def test_prompt_injection_cannot_auto_approve(service: SowService) -> None:
    project = service.analyze("tr_02_membership_portal")
    assert project["approval_status"] == "draft"
    with pytest.raises(ApprovalRequiredError):
        service.export_proposal(project["project_id"])


def test_compare_without_apply_keeps_baseline(service: SowService) -> None:
    project = service.analyze("tr_01_directory_redesign")
    diff = service.compare(project["project_id"], "tr_03_followup_changes", apply=False)
    assert diff["summary"]["removed"] == 1
    assert diff["summary"]["added"] == 2
    assert diff["constraint_changes"]
    assert diff["applied"] is False
    assert service.get_project(project["project_id"])["state"]["requirements"] == project["state"]["requirements"]


def test_compare_with_apply_resets_approval(service: SowService) -> None:
    project = service.analyze("tr_01_directory_redesign")
    service.approve(project["project_id"], "Reviewer")
    diff = service.compare(project["project_id"], "tr_03_followup_changes", apply=True)
    assert diff["applied"] is True
    updated = service.get_project(project["project_id"])
    assert updated["approval_status"] == "draft"
    assert updated["approved_by"] is None
    assert any("Spanish" in item["text"] for item in updated["state"]["requirements"])
    assert not any("ERP" in item["text"] and item["removal"] is False for item in updated["state"]["requirements"])
    # A follow-up must not silently delete baseline scope that was not discussed.
    texts = [item["text"] for item in updated["state"]["requirements"]]
    assert len(texts) >= 10
    assert any("redesign of the directory homepage" in text for text in texts)
    assert any("phone number required" in text for text in texts)
    constraints = " ".join(updated["estimate"]["constraints"])
    assert "May" in constraints and "20,000" in constraints
    with pytest.raises(ApprovalRequiredError):
        service.export_proposal(project["project_id"])


def test_missing_project_and_transcript_are_404s(service: SowService) -> None:
    with pytest.raises(NotFoundError):
        service.get_project("proj_missing")
    with pytest.raises(NotFoundError):
        service.get_transcript("tr_missing")


def test_transcript_upload_limit(service: SowService) -> None:
    with pytest.raises(ValueError):
        service.create_transcript("too big", "x" * (service.settings.max_transcript_chars + 1))
