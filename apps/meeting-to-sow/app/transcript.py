"""Transcript parsing, chunking and similarity helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass

SPEAKER_RE = re.compile(
    r"^\s*(?:\[(?P<time>\d{1,2}:\d{2}(?::\d{2})?)\]\s*)?(?P<speaker>[A-Z][\w .'\-]{0,40}?)\s*:\s*(?P<text>.+)$"
)
WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9'-]*|\d+")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "but", "by", "can", "could",
    "did", "do", "does", "for", "from", "had", "has", "have", "he", "her", "here",
    "him", "his", "how", "i", "if", "in", "into", "is", "it", "its", "just", "me",
    "my", "no", "not", "of", "on", "or", "our", "out", "she", "should", "so",
    "some", "than", "that", "the", "their", "them", "then", "there", "these",
    "they", "this", "to", "too", "up", "us", "was", "we", "were", "what", "when",
    "where", "which", "who", "why", "will", "with", "would", "you", "your",
}


@dataclass
class Segment:
    speaker: str
    start: str | None
    text: str
    index: int


@dataclass
class Chunk:
    index: int
    segments: list[Segment]

    @property
    def text(self) -> str:
        return "\n".join(f"{segment.speaker}: {segment.text}" for segment in self.segments)


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for raw in WORD_RE.findall(text.lower()):
        token = raw.strip("'-")
        if not token or token in STOPWORDS:
            continue
        if len(token) > 3 and token.endswith("ies"):
            token = token[:-3] + "y"
        elif len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
            token = token[:-1]
        if token.startswith("integrat"):
            token = "integration"
        tokens.append(token)
    return tokens


def jaccard(a: str, b: str) -> float:
    left, right = set(tokenize(a)), set(tokenize(b))
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def overlap_coefficient(a: str, b: str) -> float:
    """Intersection over the smaller set; useful for short removal phrases."""
    left, right = set(tokenize(a)), set(tokenize(b))
    if not left or not right:
        return 0.0
    return len(left & right) / min(len(left), len(right))


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE_RE.split(text) if len(part.strip()) > 3]


def parse_transcript(content: str) -> list[Segment]:
    segments: list[Segment] = []
    index = 0
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#"):
            continue
        match = SPEAKER_RE.match(line)
        if match and " " not in match.group("speaker").split(":")[0][:0]:
            speaker = match.group("speaker").strip()
            # Guard against normal prose such as "Note: this is important".
            if len(speaker.split()) <= 4 and not speaker.lower().startswith(("http", "note")):
                segments.append(
                    Segment(speaker=speaker, start=match.group("time"), text=match.group("text").strip(), index=index)
                )
                index += 1
                continue
        segments.append(Segment(speaker="Unknown", start=None, text=line, index=index))
        index += 1
    return segments


def chunk_segments(segments: list[Segment], max_words: int = 550, overlap: int = 70) -> list[Chunk]:
    """Speaker-aware word-budget chunks with overlap for long transcripts."""
    chunks: list[Chunk] = []
    current: list[Segment] = []
    words = 0
    for segment in segments:
        segment_words = len(segment.text.split())
        if current and words + segment_words > max_words:
            chunks.append(Chunk(index=len(chunks), segments=current))
            # Keep the last few segments as overlap context.
            tail: list[Segment] = []
            tail_words = 0
            for previous in reversed(current):
                if tail_words + len(previous.text.split()) > overlap:
                    break
                tail.insert(0, previous)
                tail_words += len(previous.text.split())
            current = tail
            words = tail_words
        current.append(segment)
        words += segment_words
    if current:
        chunks.append(Chunk(index=len(chunks), segments=current))
    return chunks


def source_ref(segment: Segment) -> dict:
    return {
        "speaker": segment.speaker,
        "timestamp": segment.start,
        "quote": segment.text[:400],
    }
