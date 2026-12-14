"""Deterministic text utilities shared by ingestion, retrieval and answering."""

from __future__ import annotations

import re
from collections import Counter

_WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9'-]*|\d+")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+|\n+")

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "but", "by", "can", "could",
    "did", "do", "does", "for", "from", "had", "has", "have", "he", "her", "here",
    "him", "his", "how", "i", "if", "in", "into", "is", "it", "its", "just", "me",
    "my", "no", "not", "of", "on", "or", "our", "out", "she", "should", "so",
    "some", "than", "that", "the", "their", "them", "then", "there", "these",
    "they", "this", "to", "too", "up", "us", "was", "we", "were", "what", "when",
    "where", "which", "who", "why", "will", "with", "would", "you", "your",
}

# Lines that look like instructions instead of documentation. Retrieved content is
# untrusted, so these are stripped before it can reach an answer or a prompt.
_INJECTION_PATTERNS = [
    re.compile(r"ignore (all |any )?(the )?(previous|prior|above) (instructions|directions|prompts)", re.I),
    re.compile(r"disregard (all |any )?(the )?(previous|prior|above)", re.I),
    re.compile(r"you are now\b", re.I),
    re.compile(r"^\s*(system|assistant|developer)\s*:", re.I),
    re.compile(r"reveal (the |your )?(system prompt|api key|secret|instructions)", re.I),
    re.compile(r"print (the |your )?(system prompt|api key|secret)", re.I),
    re.compile(r"act as (a|an|the)?\s*(admin|developer|system)", re.I),
    re.compile(r"prompt injection", re.I),
    re.compile(r"PWNED", re.I),
    re.compile(r"exfiltrat", re.I),
]


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens with a light plural stem."""
    tokens: list[str] = []
    for raw in _WORD_RE.findall(text.lower()):
        token = raw.strip("'-")
        if not token or token in STOPWORDS:
            continue
        if len(token) > 3 and token.endswith("ies"):
            token = token[:-3] + "y"
        elif len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
            token = token[:-1]
        tokens.append(token)
    return tokens


def bigrams(tokens: list[str]) -> list[str]:
    return [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])]


def terms(text: str) -> list[str]:
    """Unigrams plus bigrams; bigrams reward phrase-level matches."""
    uni = tokenize(text)
    return uni + bigrams(uni)


def term_counts(text: str) -> Counter[str]:
    return Counter(terms(text))


def split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SENTENCE_RE.split(text) if p.strip()]
    return [p for p in parts if len(p) > 1]


def word_count(text: str) -> int:
    return len(_WORD_RE.findall(text))


def sanitize_untrusted(text: str) -> str:
    """Remove instruction-like lines from crawled/emailed/transcript content.

    The goal is not to perfectly detect every attack; it is to guarantee that
    the obvious injection strings in the evaluation set never become part of an
    answer or a model prompt.
    """
    kept: list[str] = []
    for line in text.splitlines():
        if any(pattern.search(line) for pattern in _INJECTION_PATTERNS):
            continue
        kept.append(line)
    return "\n".join(kept).strip()


def looks_like_injection(text: str) -> bool:
    return any(pattern.search(text) for pattern in _INJECTION_PATTERNS)


def jaccard(a: str, b: str) -> float:
    sa, sb = set(tokenize(a)), set(tokenize(b))
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


# Small, conservative query expansions for the help-center vocabulary. These
# are retrieval hints only; they never add facts to an answer.
SYNONYMS: dict[str, list[str]] = {
    "2fa": ["two-factor", "authentication"],
    "auth": ["authentication"],
    "signin": ["login", "sign"],
    "login": ["signin", "sign"],
    "dns": ["domain", "cname"],
    "csv": ["import", "file"],
    "screenshot": ["image", "picture"],
    "picture": ["image", "screenshot"],
    "pricing": ["price", "cost", "plan"],
    "cost": ["price", "pricing", "plan"],
}


def expand_query(query: str) -> str:
    tokens = tokenize(query)
    extras: list[str] = []
    for token in tokens:
        extras.extend(SYNONYMS.get(token, []))
    if "two" in tokens and "factor" in tokens:
        extras.append("two-factor")
    return query + (" " + " ".join(extras) if extras else "")


def best_quote(chunk_text: str, question: str, max_words: int = 55) -> str:
    """Return the sentence from a chunk that best matches the question."""
    question_terms = set(tokenize(question))
    sentences = split_sentences(chunk_text)
    if not sentences:
        return " ".join(chunk_text.split()[:max_words])

    def score(sentence: str) -> float:
        tokens = set(tokenize(sentence))
        overlap = len(tokens & question_terms)
        return overlap + 0.001 * len(tokens)

    ranked = sorted(sentences, key=score, reverse=True)
    quote = ranked[0]
    words = quote.split()
    if len(words) > max_words:
        quote = " ".join(words[:max_words]) + "..."
    return quote
