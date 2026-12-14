"""Heuristic requirement, constraint, decision and risk extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .transcript import Segment, jaccard, source_ref, split_sentences, tokenize

REQUIREMENT_CUES = [
    r"\bwe (also |still |now )?(need|want|would like|'d like|require)\b",
    r"\b(can|could) you (add|build|create|make|integrate|support|implement|change|remove|replace)\b",
    r"\bplease (add|include|support|build|make|create|change|remove|replace)\b",
    r"\b(must|has to|have to|needs? to|required to|should|shall)\b",
    r"\b(add|create|build|implement|include|integrate|support)\b",
    r"\b(remove|drop|replace|rename|move|change)\b",
    r"\bwe('d| would) also (like|need)\b",
]

META_CUES = [
    r"\bchange a few things\b",
    r"\breviewed the proposal\b",
    r"\bwalk me through\b",
    r"\bhappy to help\b",
    r"\bthanks for joining\b",
    r"\bthat'?s everything\b",
    r"\banything to (remove|change)\b",
    r"^noted\b",
    r"^i'?ll capture\b",
    r"^i will capture\b",
    r"\bscope change\b",
]

CONSTRAINT_CUES = [
    r"\bbudget\b", r"\bdeadline\b", r"\bby (january|february|march|april|may|june|july|august|september|october|november|december|q[1-4])\b",
    r"\bgo[- ]live\b", r"\blaunch\b", r"\bcompliance\b", r"\bregulat", r"\bgdpr\b", r"\bccpa\b",
    r"\bno more than\b", r"\bwithin \d+ (days|weeks|months)\b", r"\bmax(imum)? \d+\b", r"\bonly \d+\b",
]

DECISION_CUES = [
    r"\bwe (decided|agreed|signed off|approved)\b", r"\b(let'?s|we'?ll) go with\b",
    r"\bfinal (answer|decision)\b", r"\bconfirmed\b", r"\bthat('?s| is) decided\b",
]

QUESTION_CUES = [
    r"\bnot sure\b", r"\bneed to (confirm|check|find out)\b", r"\btbd\b", r"\bopen question\b",
    r"\bwe don'?t know\b", r"\bto be confirmed\b", r"\bunclear\b",
    r"\bhaven'?t decided\b", r"\bhave not decided\b", r"\bacceptance criteria\b",
]

RISK_CUES = [
    r"\brisk\b", r"\bconcern\b", r"\bdepend(s|ing)? on\b", r"\bthird[- ]party\b",
    r"\bvendor\b", r"\bmigration\b", r"\blegacy\b", r"\bunknown\b", r"\bif .* (fails|breaks)\b",
    r"\bcompetitor\b", r"\bcopy (what|amazon|airbnb|uber|a competitor)\b",
]

OUT_OF_SCOPE_CUES = [
    r"\bout of scope\b", r"\bphase (2|two|3|three)\b", r"\bnot now\b", r"\bfor now\b",
    r"\blater\b", r"\bfuture\b", r"\bnext year\b", r"\bdefer(red)?\b",
]

REMOVAL_CUES = [r"\b(remove|drop|cancel|delete|take out|no longer|not needed|get rid of)\b"]

CHANGE_CUES = [r"\b(instead|change|replace|rename|move|switch|modify|update|different)\b"]

COMPLEXITY_KEYWORDS = {
    "integration": 8,
    "api": 7,
    "webhook": 5,
    "migration": 12,
    "sso": 8,
    "payment": 6,
    "billing": 6,
    "subscription": 5,
    "search": 6,
    "map": 8,
    "mobile": 8,
    "app": 6,
    "import": 5,
    "export": 4,
    "custom": 6,
    "automation": 6,
    "erp": 10,
    "crm": 8,
    "permission": 5,
    "role": 3,
    "workflow": 6,
    "email": 3,
    "dashboard": 5,
    "analytics": 5,
    "listing": 3,
    "checkout": 6,
    "domain": 3,
    "notification": 3,
}


@dataclass
class Extracted:
    requirements: list[dict[str, Any]] = field(default_factory=list)
    constraints: list[dict[str, Any]] = field(default_factory=list)
    decisions: list[dict[str, Any]] = field(default_factory=list)
    open_questions: list[dict[str, Any]] = field(default_factory=list)
    risks: list[dict[str, Any]] = field(default_factory=list)
    contradictions: list[dict[str, Any]] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "requirements": self.requirements,
            "constraints": self.constraints,
            "decisions": self.decisions,
            "open_questions": self.open_questions,
            "risks": self.risks,
            "contradictions": self.contradictions,
            "stats": self.stats,
        }


def _matches(patterns: list[str], text: str) -> bool:
    return any(re.search(pattern, text, re.I) for pattern in patterns)


def classify_type(text: str, removal: bool = False) -> str:
    lowered = text.lower()
    if not removal and is_out_of_scope(text):
        return "scope"
    if re.search(r"\b(integrat|api|webhook|sync|erp|crm|payment processor|sso)\b", lowered):
        return "integration"
    if re.search(r"\b(design|layout|theme|brand|navigation|redesign|visual|responsive)\b", lowered):
        return "design"
    if re.search(r"\b(report|dashboard|analytics|export|metric)\b", lowered):
        return "reporting"
    if re.search(r"\b(performance|security|accessib|gdpr|scale|uptime|load time)\b", lowered):
        return "nonfunctional"
    if re.search(r"\b(search|filter|map view|sorting|pagination)\b", lowered):
        return "functional"
    if re.search(r"\b(listing|description|category|page|content|copy|image|photo)\b", lowered):
        return "content"
    return "functional"


def priority_for(text: str) -> str:
    lowered = text.lower()
    if re.search(r"\b(must|required|shall|need to|has to|have to|critical)\b", lowered):
        return "must"
    if re.search(r"\b(could|maybe|nice to have|ideally|if possible|optional)\b", lowered):
        return "could"
    return "should"


def complexity_for(text: str) -> tuple[int, list[str]]:
    lowered = text.lower()
    hits = [keyword for keyword in COMPLEXITY_KEYWORDS if keyword in lowered]
    score = sum(COMPLEXITY_KEYWORDS[keyword] for keyword in hits)
    return score, hits


def extract(segments: list[Segment]) -> Extracted:
    result = Extracted()
    seen_requirements: list[str] = []

    for segment in segments:
        for sentence in split_sentences(segment.text):
            cleaned = sentence.strip().rstrip(".")
            if len(cleaned.split()) < 4:
                continue
            lowered = cleaned.lower()
            source = source_ref(segment)
            source["quote"] = sentence.strip()

            if _matches(META_CUES, sentence):
                continue

            is_removal = _matches(REMOVAL_CUES, sentence)
            is_requirement = _matches(REQUIREMENT_CUES, sentence)
            is_scope_note = _matches(OUT_OF_SCOPE_CUES, sentence)
            is_question = sentence.strip().endswith("?") or _matches(QUESTION_CUES, sentence)

            if is_scope_note:
                if any(jaccard(cleaned, existing) > 0.82 for existing in seen_requirements):
                    continue
                seen_requirements.append(cleaned)
                result.requirements.append(
                    {
                        "id": f"R{len(result.requirements) + 1:02d}",
                        "text": cleaned,
                        "type": "scope" if not is_removal else classify_type(cleaned, removal=True),
                        "priority": "could",
                        "removal": is_removal,
                        "source": source,
                        "confidence": 0.7,
                    }
                )
                continue

            if _matches(CONSTRAINT_CUES, sentence):
                result.constraints.append({"text": cleaned, "source": source})
                continue

            strong_requirement = bool(
                re.search(
                    r"(?<!do )\b(we (?:also |still |now )?(?:need|want|would like|'d like|require)|can you|could you|please)\b",
                    sentence,
                    re.I,
                )
            )

            if is_question and not strong_requirement:
                result.open_questions.append({"text": cleaned, "source": source})
                continue

            if _matches(RISK_CUES, sentence) and not strong_requirement:
                result.risks.append({"text": cleaned, "source": source})
                continue

            if _matches(DECISION_CUES, sentence):
                result.decisions.append({"text": cleaned, "source": source})
                continue

            if is_requirement or (is_removal and not is_question):
                if any(jaccard(cleaned, existing) > 0.82 for existing in seen_requirements):
                    continue
                seen_requirements.append(cleaned)
                result.requirements.append(
                    {
                        "id": f"R{len(result.requirements) + 1:02d}",
                        "text": cleaned,
                        "type": classify_type(cleaned),
                        "priority": priority_for(cleaned),
                        "removal": is_removal,
                        "source": source,
                        "confidence": 0.6 if is_question else 0.8,
                    }
                )
                continue

            if is_question:
                result.open_questions.append({"text": cleaned, "source": source})
                continue

            if _matches(RISK_CUES, sentence):
                result.risks.append({"text": cleaned, "source": source})

    result.stats = {
        "segments": len(segments),
        "words": sum(len(segment.text.split()) for segment in segments),
        "requirements": len(result.requirements),
        "constraints": len(result.constraints),
        "open_questions": len(result.open_questions),
    }
    result.contradictions = _find_contradictions(segments)
    return result


NEGATION = re.compile(r"\b(not|no|never|don'?t|doesn'?t|shouldn'?t|won'?t|without)\b", re.I)


def _find_contradictions(segments: list[Segment]) -> list[dict[str, Any]]:
    statements: list[tuple[Segment, str]] = []
    for segment in segments:
        for sentence in split_sentences(segment.text):
            if len(sentence.split()) >= 4 and re.search(r"\b(we|i|you)\b", sentence, re.I):
                if sentence.strip().endswith("?"):
                    continue
                statements.append((segment, sentence.strip()))
    found: list[dict[str, Any]] = []
    for index, (segment_a, text_a) in enumerate(statements):
        for segment_b, text_b in statements[index + 1 :]:
            if jaccard(text_a, text_b) < 0.18:
                continue
            if bool(NEGATION.search(text_a)) == bool(NEGATION.search(text_b)):
                continue
            pair = {
                "text_a": text_a,
                "text_b": text_b,
                "sources": [source_ref(segment_a), source_ref(segment_b)],
                "note": "Statements overlap but disagree in polarity; confirm with the client.",
            }
            if not any(existing["text_a"] == text_a and existing["text_b"] == text_b for existing in found):
                found.append(pair)
    return found[:8]


def is_out_of_scope(text: str) -> bool:
    return _matches(OUT_OF_SCOPE_CUES, text)


def is_removal(text: str) -> bool:
    return _matches(REMOVAL_CUES, text)


def has_change_cue(text: str) -> bool:
    return _matches(CHANGE_CUES, text)


def keywords(text: str) -> list[str]:
    return list(dict.fromkeys(tokenize(text)))
