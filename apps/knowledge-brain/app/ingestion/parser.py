"""HTML parsing: title, sections, body text and image references."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..text import sanitize_untrusted, word_count

MAX_SECTION_WORDS = 180
OVERLAP_WORDS = 30


@dataclass
class ParsedImage:
    url: str
    alt: str
    caption: str
    description: str
    status: str = "described"


@dataclass
class ParsedSection:
    heading: str
    text: str


@dataclass
class ParsedArticle:
    url: str
    title: str
    canonical_url: str
    sections: list[ParsedSection] = field(default_factory=list)
    images: list[ParsedImage] = field(default_factory=list)
    body_text: str = ""

    @property
    def word_count(self) -> int:
        return word_count(self.body_text)


def _clean(text: str) -> str:
    return re.sub(r"[ \t\u00a0]+", " ", re.sub(r"\n{3,}", "\n\n", text)).strip()


def parse_article(html: str, url: str) -> ParsedArticle:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
        tag.decompose()

    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        title = h1.get_text(strip=True)

    canonical = url
    link = soup.find("link", rel=lambda value: value and "canonical" in value if isinstance(value, list) else value == "canonical")
    if link and link.get("href"):
        canonical = urljoin(url, link["href"])

    # Split the main content into sections delimited by h2/h3 headings.
    main = soup.find("main") or soup.find("article") or soup.body or soup
    sections: list[ParsedSection] = []
    current_heading = "Overview"
    buffer: list[str] = []

    def flush() -> None:
        text = _clean("\n".join(buffer))
        if text:
            sections.extend(_split_long(current_heading, text))
        buffer.clear()

    for node in main.descendants:
        if getattr(node, "name", None) in {"h2", "h3"}:
            heading = node.get_text(" ", strip=True)
            if heading:
                flush()
                current_heading = heading
        elif getattr(node, "name", None) == "p":
            text = node.get_text(" ", strip=True)
            if text:
                buffer.append(text)
        elif getattr(node, "name", None) == "li":
            text = node.get_text(" ", strip=True)
            if text:
                buffer.append(f"- {text}")
    flush()

    if not sections:
        sections = [ParsedSection("Overview", _clean(main.get_text(" ", strip=True)))]

    body_text = _clean("\n\n".join(section.text for section in sections))
    body_text = sanitize_untrusted(body_text)
    sections = [
        ParsedSection(section.heading, sanitize_untrusted(section.text))
        for section in sections
        if sanitize_untrusted(section.text)
    ]

    images: list[ParsedImage] = []
    seen: set[str] = set()
    for figure in soup.find_all("figure"):
        img = figure.find("img")
        if not img or not img.get("src"):
            continue
        image_url = urljoin(url, img["src"])
        if image_url in seen:
            continue
        seen.add(image_url)
        caption = figure.find("figcaption")
        caption_text = caption.get_text(" ", strip=True) if caption else ""
        alt = (img.get("alt") or "").strip()
        description = caption_text or alt
        images.append(
            ParsedImage(
                url=image_url,
                alt=alt,
                caption=caption_text,
                description=description,
                status="described" if description else "needs_caption",
            )
        )
    for img in soup.find_all("img"):
        if not img.get("src"):
            continue
        image_url = urljoin(url, img["src"])
        if image_url in seen:
            continue
        seen.add(image_url)
        alt = (img.get("alt") or "").strip()
        images.append(
            ParsedImage(
                url=image_url,
                alt=alt,
                caption="",
                description=alt,
                status="described" if alt else "needs_caption",
            )
        )

    return ParsedArticle(
        url=url,
        title=title or url,
        canonical_url=canonical,
        sections=sections,
        images=images,
        body_text=body_text,
    )


def _split_long(heading: str, text: str) -> list[ParsedSection]:
    words = text.split()
    if len(words) <= MAX_SECTION_WORDS:
        return [ParsedSection(heading, text)]
    chunks: list[ParsedSection] = []
    start = 0
    part = 1
    while start < len(words):
        end = min(start + MAX_SECTION_WORDS, len(words))
        piece = " ".join(words[start:end])
        chunks.append(ParsedSection(f"{heading} (part {part})" if part > 1 else heading, piece))
        if end == len(words):
            break
        start = end - OVERLAP_WORDS
        part += 1
    return chunks
