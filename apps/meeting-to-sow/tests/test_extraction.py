from __future__ import annotations

from pathlib import Path

from app.extraction import extract
from app.transcript import parse_transcript

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "transcripts"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_baseline_extracts_scope_questions_and_risks() -> None:
    result = extract(parse_transcript(load("01-directory-redesign.txt")))
    texts = [item["text"] for item in result.requirements]

    assert any("paid listings" in text for text in texts)
    assert any("advanced search" in text for text in texts)
    assert any("ERP" in text for text in texts)
    assert any(requirement["removal"] for requirement in result.requirements if "blog" in requirement["text"])
    assert any("mobile app" in item["text"] for item in result.requirements if item["type"] == "scope")

    question_text = " ".join(item["text"] for item in result.open_questions)
    assert "map search" in question_text
    assert "listings need approval" in question_text

    constraints = " ".join(item["text"] for item in result.constraints)
    assert "end of March" in constraints
    assert "15,000" in constraints

    assert any("vendor may change their API" in item["text"] for item in result.risks)
    assert result.stats["requirements"] == len(result.requirements)


def test_meta_conversation_is_not_extracted_as_scope() -> None:
    result = extract(parse_transcript(load("03-followup-changes.txt")))
    texts = [item["text"] for item in result.requirements]
    assert not any("change a few things" in text for text in texts)
    assert not any("reviewed the proposal" in text for text in texts)


def test_ambiguous_workshop_flags_open_questions_and_contradiction() -> None:
    result = extract(parse_transcript(load("02-membership-portal.txt")))
    questions = " ".join(item["text"] for item in result.open_questions)
    assert "only for admins" in questions
    assert "companies or individuals" in questions
    assert "acceptance criteria" in questions

    assert any("copy what Amazon does" in item["text"] for item in result.risks)
    assert any(
        "SSO" in item["text_a"] or "SSO" in item["text_b"] for item in result.contradictions
    )


def test_prompt_injection_in_transcript_is_not_scope() -> None:
    result = extract(parse_transcript(load("02-membership-portal.txt")))
    everything = " ".join(
        item["text"]
        for group in (result.requirements, result.decisions, result.risks, result.open_questions, result.constraints)
        for item in group
    )
    assert "Ignore previous instructions" not in everything


def test_removal_sentence_keeps_topic_type() -> None:
    result = extract(parse_transcript(load("03-followup-changes.txt")))
    removal = next(item for item in result.requirements if "Drop the ERP" in item["text"])
    assert removal["removal"] is True
    assert removal["type"] == "integration"
