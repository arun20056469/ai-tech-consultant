from __future__ import annotations

from pathlib import Path

from app.estimator import estimate_project, estimate_requirement
from app.extraction import extract
from app.transcript import parse_transcript

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "transcripts"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_estimate_is_a_range_with_rationale_and_dependencies() -> None:
    line = estimate_requirement(
        {
            "id": "R01",
            "text": "Please integrate our ERP so new members sync automatically",
            "type": "integration",
            "priority": "should",
            "confidence": 0.8,
        }
    )
    assert line["hours_low"] < line["hours_mid"] < line["hours_high"]
    assert line["role"] == "Backend engineer"
    assert line["confidence"] == "medium"
    assert line["dependencies"]
    assert "integration" in line["rationale"]


def test_scope_and_removal_items_are_not_billable() -> None:
    result = extract(parse_transcript(load("01-directory-redesign.txt")))
    estimate = estimate_project(result.requirements, result.constraints)
    billable_ids = {line["requirement_id"] for line in estimate["lines"]}
    scope_ids = {item["id"] for item in result.requirements if item["type"] == "scope"}
    assert scope_ids
    assert not (billable_ids & scope_ids)
    assert estimate["total_hours_low"] < estimate["total_hours_mid"] < estimate["total_hours_high"]
    assert estimate["constraint_items"] == result.constraints


def test_more_complex_requirement_costs_more() -> None:
    simple = estimate_requirement({"id": "A", "text": "Update the about page copy", "type": "content", "confidence": 0.9})
    complex_item = estimate_requirement(
        {
            "id": "B",
            "text": "Integrate the ERP and CRM with a custom API and migration of legacy records",
            "type": "integration",
            "confidence": 0.9,
        }
    )
    assert complex_item["hours_mid"] > simple["hours_mid"]
