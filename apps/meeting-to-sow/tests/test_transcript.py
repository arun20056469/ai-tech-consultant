from __future__ import annotations

from pathlib import Path

from app.transcript import chunk_segments, jaccard, overlap_coefficient, parse_transcript, tokenize

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "transcripts"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_parse_transcript_keeps_speaker_and_timestamp() -> None:
    segments = parse_transcript(load("01-directory-redesign.txt"))
    assert segments, "fixture should parse"
    assert segments[0].speaker == "Priya"
    assert segments[0].start == "00:00"
    assert "Northwind" in segments[0].text
    assert all(segment.index == index for index, segment in enumerate(segments))


def test_parse_transcript_handles_unlabelled_lines() -> None:
    segments = parse_transcript("Priya: We need a new homepage.\nthis line has no speaker\n")
    assert segments[0].speaker == "Priya"
    assert segments[1].speaker == "Unknown"


def test_chunking_respects_word_budget() -> None:
    segments = parse_transcript(load("01-directory-redesign.txt"))
    chunks = chunk_segments(segments, max_words=60, overlap=10)
    assert len(chunks) > 1
    for chunk in chunks:
        assert chunk.text
        assert len(chunk.text.split()) <= 75


def test_similarity_helpers_normalise_integration_forms() -> None:
    assert "integration" in tokenize("ERP integrations")
    assert jaccard("We need an ERP integration", "Drop the ERP integration") >= 0.5
    assert overlap_coefficient("Drop the ERP integration", "Please integrate our ERP") >= 0.6
