from __future__ import annotations

from pathlib import Path

from app.diff import diff_constraints, diff_requirements
from app.estimator import estimate_project
from app.extraction import extract
from app.transcript import parse_transcript

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "transcripts"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _pair() -> tuple[list[dict], list[dict]]:
    base = extract(parse_transcript(load("01-directory-redesign.txt")))
    follow = extract(parse_transcript(load("03-followup-changes.txt")))
    base_estimate = estimate_project(base.requirements, base.constraints)
    follow_estimate = estimate_project(follow.requirements, follow.constraints)
    return (
        [base.requirements, base_estimate],
        [follow.requirements, follow_estimate],
    )


def test_diff_classifies_added_changed_removed_and_deferred() -> None:
    (baseline, base_estimate), (followup, follow_estimate) = _pair()
    diff = diff_requirements(baseline, followup, base_estimate, follow_estimate)
    by_type: dict[str, list[dict]] = {}
    for item in diff["items"]:
        by_type.setdefault(item["change_type"], []).append(item)

    removed = by_type["removed"]
    assert len(removed) == 1
    assert "ERP" in removed[0]["baseline"]["text"]
    assert removed[0]["impact_hours"] < 0

    changed = by_type["changed"]
    assert any("advanced search" in item["baseline"]["text"] for item in changed)
    assert any("map view" in item["followup"]["text"] for item in changed)

    added_text = " ".join(item["followup"]["text"] for item in by_type["added"])
    assert "featured listings" in added_text
    assert "Spanish" in added_text

    deferred = by_type["out_of_scope"]
    assert len(deferred) == 1
    assert "mobile app" in deferred[0]["baseline"]["text"]

    assert not any("Not mentioned" in item["note"] and item["change_type"] == "removed" for item in diff["items"])
    assert diff["summary"]["total_changes"] == 5
    assert diff["summary"]["estimate_impact_hours"] == sum(item["impact_hours"] for item in diff["items"])


def test_diff_reports_deadline_and_budget_changes() -> None:
    (_, base_estimate), (_, follow_estimate) = _pair()
    changes = diff_constraints(base_estimate["constraint_items"], follow_estimate["constraint_items"])
    changed = [item for item in changes if item["change_type"] == "changed"]
    assert len(changed) == 2
    joined = " ".join(f"{item['baseline']} => {item['followup']}" for item in changed)
    assert "March" in joined and "May" in joined
    assert "15,000" in joined and "20,000" in joined


def test_unmentioned_items_are_retained_not_dropped() -> None:
    baseline = [
        {"id": "R01", "text": "We need an analytics dashboard with export", "type": "reporting", "removal": False}
    ]
    followup: list[dict] = []
    diff = diff_requirements(baseline, followup, {"lines": []}, {"lines": []})
    assert diff["items"][0]["change_type"] == "unchanged"
    assert diff["items"][0]["impact_hours"] == 0
    assert diff["summary"]["removed"] == 0
