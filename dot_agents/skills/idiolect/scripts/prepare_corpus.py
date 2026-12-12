#!/usr/bin/env python3
"""Prepare a writing-sample corpus for the idiolect skill and check generated profiles for leakage.

Zero external dependencies (Python 3.12+ standard library only).

Usage:
  prepare_corpus.py prepare <inputs...> --out <dir> [--exclude <glob> ...]
  prepare_corpus.py check-leakage <profile.md> --index <leakage-index.json>
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict, deque
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, ClassVar, Literal

SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "dist",
    "build",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".next",
    ".nuxt",
}

TEXT_EXTENSIONS = {".txt", ".md", ".markdown"}
HTML_EXTENSIONS = {".html", ".htm"}
DOCX_EXTENSIONS = {".docx"}
PDF_EXTENSIONS = {".pdf"}

MAX_BLOCK_CHARACTERS = 1_800
MIN_BLOCK_WORDS = 3

WORD_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)
URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
MD_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]+\)")
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
BOLD_RE = re.compile(r"(?<!\*)\*\*[^*\n]+?\*\*(?!\*)|(?<!_)__[^_\n]+?__(?!_)")
ITALIC_RE = re.compile(r"(?<!\*)\*[^*\n]+?\*(?!\*)|(?<!\w)_[^_\n]+?_(?!\w)")

ABBREVIATIONS = (
    "e.g.",
    "i.e.",
    "etc.",
    "vs.",
    "dr.",
    "mr.",
    "mrs.",
    "ms.",
    "prof.",
    "sr.",
    "jr.",
    "st.",
    "fig.",
    "no.",
    "vol.",
    "pp.",
    "ed.",
    "inc.",
    "ltd.",
    "corp.",
    "co.",
    "approx.",
    "min.",
    "max.",
    "dept.",
    "est.",
    "jan.",
    "feb.",
    "mar.",
    "apr.",
    "jun.",
    "jul.",
    "aug.",
    "sep.",
    "sept.",
    "oct.",
    "nov.",
    "dec.",
    "u.s.",
    "u.k.",
    "u.s.a.",
    "z.b.",
    "d.h.",
    "bzw.",
    "usw.",
    "ca.",
    "nr.",
    "abs.",
    "vgl.",
    "ggf.",
    "inkl.",
    "exkl.",
    "evtl.",
    "bspw.",
    "u.a.",
    "m.e.",
    "s.o.",
    "s.u.",
    "hrsg.",
    "bd.",
    "kap.",
)

ABBREV_RE = re.compile(
    r"(?<!\w)(?:" + "|".join(re.escape(item) for item in sorted(ABBREVIATIONS, key=len, reverse=True)) + r")",
    re.IGNORECASE,
)
DECIMAL_OR_VERSION_RE = re.compile(r"\b(?:v)?\d+(?:\.\d+)+\b", re.IGNORECASE)
DOMAIN_RE = re.compile(r"\b[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z]{2,})+\b", re.IGNORECASE)
INITIALS_RE = re.compile(r"\b(?:[A-Z]\.){2,}|\b[A-Z]\.(?=\s+[A-Z]\w+)")

CONTRACTION_RE = re.compile(
    r"\b(?:[a-z]+['’](?:t|re|ve|ll|d|m|s))\b",
    re.IGNORECASE,
)

FIRST_PERSON_SINGULAR = {
    "i",
    "me",
    "my",
    "mine",
    "myself",
    "i'm",
    "i've",
    "i'll",
    "i'd",
    "ich",
    "mir",
    "mich",
    "mein",
    "meine",
    "meinem",
    "meinen",
    "meiner",
    "meines",
}
FIRST_PERSON_PLURAL = {
    "we",
    "us",
    "our",
    "ours",
    "ourselves",
    "we're",
    "we've",
    "we'll",
    "we'd",
    "wir",
    "uns",
    "unser",
    "unsere",
    "unserem",
    "unseren",
    "unserer",
    "unseres",
}
SECOND_PERSON = {
    "you",
    "your",
    "yours",
    "yourself",
    "yourselves",
    "you're",
    "you've",
    "you'll",
    "you'd",
    "du",
    "dich",
    "dir",
    "dein",
    "deine",
    "deinem",
    "deinen",
    "deiner",
    "ihr",
    "euch",
    "euer",
    "eure",
    "ihnen",
}
CONJUNCTION_STARTERS = {
    "and",
    "but",
    "so",
    "yet",
    "or",
    "nor",
    "und",
    "aber",
    "doch",
    "denn",
    "oder",
    "also",
}

DISCOURSE_MARKERS = (
    "however",
    "therefore",
    "moreover",
    "furthermore",
    "nevertheless",
    "consequently",
    "instead",
    "actually",
    "basically",
    "honestly",
    "still",
    "anyway",
    "perhaps",
    "probably",
    "roughly",
    "mostly",
    "clearly",
    "obviously",
    "notably",
    "crucially",
    "importantly",
    "delve",
    "in practice",
    "in short",
    "that said",
    "allerdings",
    "jedoch",
    "trotzdem",
    "eigentlich",
    "grundsätzlich",
    "jedenfalls",
    "übrigens",
    "deshalb",
    "daher",
    "nämlich",
    "vielleicht",
    "wahrscheinlich",
    "wohl",
    "eben",
    "halt",
    "darüber hinaus",
    "nichtsdestotrotz",
    "folglich",
)

EMAIL_HEADER_RE = re.compile(
    r"^(?:from|sent|to|subject|date|cc|bcc|reply-to|von|gesendet|an|betreff):\s",
    re.IGNORECASE,
)
EMAIL_QUOTE_INTRO_RE = re.compile(
    r"^(?:on .+ wrote:|am .+ schrieb .+:)\s*$",
    re.IGNORECASE,
)
TABLE_SEP_RE = re.compile(r"^\|?[\s:-]+\|[\s|:-]*$")
HRULE_RE = re.compile(r"^(?:[-*_]\s*){3,}$")
YAML_LINE_RE = re.compile(r"^(?:[A-Za-z0-9_.-]+\s*:.*|\s+.*|#.*|)$")

EMAIL_LEAK_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SECRET_LEAK_RE = re.compile(
    r"(?:\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{16,}|AKIA[A-Z0-9]{16})\b|"
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----)"
)
ISO_DATE_RE = re.compile(r"^\d{4}[-./]\d{2}[-./]\d{2}$")
PHONE_LEAK_RE = re.compile(
    r"(?<!\w)(?:"
    r"\+\d{1,3}[\s.-]?\(?\d{2,4}\)?[\s.-]?\d{3,4}[\s.-]?\d{3,4}"
    r"|\(\d{3}\)\s*\d{3}[-.\s]\d{4}"
    r"|\d{3}[-.]\d{3}[-.]\d{4}"
    r")(?!\w)"
)


class CorpusError(ValueError):
    """Raised when no usable corpus can be built."""


@dataclass(frozen=True, slots=True)
class SkippedFile:
    path: str
    reason: str


@dataclass(frozen=True, slots=True)
class CorpusSegment:
    id: str
    document_id: str
    family_id: str
    bucket: str
    source_path: str
    text: str
    word_count: int


@dataclass(frozen=True, slots=True)
class DocumentSummary:
    id: str
    family_id: str
    bucket: str
    source_path: str
    word_count: int
    block_count: int
    short_lines: tuple[str, ...]
    content_sha256: str


class _HtmlTextExtractor(HTMLParser):
    SKIP_TAGS: ClassVar[frozenset[str]] = frozenset({
        "script",
        "style",
        "noscript",
        "code",
        "pre",
        "blockquote",
        "table",
        "nav",
        "footer",
        "head",
        "svg",
        "template",
    })
    BLOCK_TAGS: ClassVar[frozenset[str]] = frozenset({
        "p",
        "div",
        "li",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "section",
        "article",
        "main",
        "header",
        "hr",
        "dt",
        "dd",
    })

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._blocks: list[str] = []
        self._current: list[str] = []

    def _flush(self) -> None:
        text = "".join(self._current).strip()
        self._current = []
        if text:
            self._blocks.append(re.sub(r"[ \t]+", " ", text))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lowered = tag.lower()
        if lowered in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if lowered == "br":
            self._current.append("\n")
        elif lowered in self.BLOCK_TAGS:
            self._flush()

    def handle_endtag(self, tag: str) -> None:
        lowered = tag.lower()
        if lowered in self.SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth:
            return
        if lowered in self.BLOCK_TAGS:
            self._flush()

    def handle_data(self, data: str) -> None:
        if not self._skip_depth:
            self._current.append(data)

    def get_text(self) -> str:
        self._flush()
        return "\n\n".join(self._blocks)


def words(text: str) -> list[str]:
    return WORD_RE.findall(text)


def word_count(text: str) -> int:
    return len(words(text))


def _normalize_words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.casefold())


def _decode_bytes(data: bytes, max_bytes: int) -> str:
    if len(data) > max_bytes:
        raise ValueError(f"file exceeds {max_bytes:,} byte limit")
    if not data:
        raise ValueError("empty file")
    if b"\x00" in data and not (data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff")):
        raise ValueError("binary file")
    encodings = ("utf-8-sig", "utf-16") if b"\x00" in data[:200] else ("utf-8-sig",)
    for encoding in encodings:
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("not valid UTF-8/UTF-16 text")
    disallowed = sum(
        1 for char in text if unicodedata.category(char) == "Cc" and char not in {"\n", "\r", "\t"}
    )
    if disallowed > max(3, len(text) // 500):
        raise ValueError("excessive control characters")
    return text


def _extract_docx(path: Path, max_bytes: int) -> str:
    if path.stat().st_size > max_bytes * 4:
        raise ValueError("docx file exceeds size limit")
    try:
        with zipfile.ZipFile(path) as archive:
            raw_xml = archive.read("word/document.xml")
    except (zipfile.BadZipFile, KeyError, OSError) as exc:
        raise ValueError(f"invalid docx ({exc})") from exc

    try:
        root = ET.fromstring(raw_xml)
    except ET.ParseError as exc:
        raise ValueError(f"malformed docx xml ({exc})") from exc

    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    body = root.find(f"{ns}body")
    if body is None:
        return ""

    paragraphs: list[str] = []
    for child in body:
        # Skip tables to keep prose clean
        if child.tag == f"{ns}tbl":
            continue
        if child.tag != f"{ns}p":
            continue
        parts: list[str] = []
        for elem in child.iter():
            if elem.tag == f"{ns}t" and elem.text:
                parts.append(elem.text)
            elif elem.tag == f"{ns}tab":
                parts.append("\t")
            elif elem.tag == f"{ns}br":
                parts.append("\n")
        paragraph = "".join(parts).strip()
        if paragraph:
            paragraphs.append(paragraph)
    return "\n\n".join(paragraphs)


def _extract_html(path: Path, max_bytes: int) -> str:
    raw = _decode_bytes(path.read_bytes(), max_bytes)
    parser = _HtmlTextExtractor()
    parser.feed(raw)
    parser.close()
    return parser.get_text()


def _extract_pdf(path: Path) -> str:
    pdftotext = shutil.which("pdftotext")
    if not pdftotext:
        raise ValueError("pdf (pdftotext not installed)")
    try:
        proc = subprocess.run(
            [pdftotext, "-layout", str(path), "-"],
            capture_output=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"pdf extraction failed ({exc})") from exc
    if proc.returncode != 0:
        raise ValueError("pdf extraction failed")
    return proc.stdout.decode("utf-8", errors="replace")


def extract_file(path: Path, max_bytes: int) -> str:
    ext = path.suffix.casefold()
    if ext in TEXT_EXTENSIONS:
        return _decode_bytes(path.read_bytes(), max_bytes)
    if ext in DOCX_EXTENSIONS:
        return _extract_docx(path, max_bytes)
    if ext in HTML_EXTENSIONS:
        return _extract_html(path, max_bytes)
    if ext in PDF_EXTENSIONS:
        return _extract_pdf(path)
    raise ValueError(f"unsupported extension ({ext or 'none'})")


def _strip_yaml_frontmatter(lines: list[str]) -> tuple[list[str], int]:
    if not lines or lines[0].strip() != "---":
        return lines, 0
    limit = min(len(lines), 80)
    for idx in range(1, limit):
        candidate = lines[idx].strip()
        if candidate in {"---", "..."}:
            header_body = lines[1:idx]
            if any(":" in item for item in header_body) and all(
                YAML_LINE_RE.match(item) for item in header_body
            ):
                return lines[idx + 1 :], idx + 1
            return lines, 0
    return lines, 0


def _protect_non_sentence_periods(text: str) -> str:
    placeholder = "\u2024"

    def replace_dots(match: re.Match[str]) -> str:
        return match.group(0).replace(".", placeholder)

    protected = URL_RE.sub(" ", text)
    protected = DECIMAL_OR_VERSION_RE.sub(replace_dots, protected)
    protected = DOMAIN_RE.sub(replace_dots, protected)
    protected = ABBREV_RE.sub(replace_dots, protected)
    protected = INITIALS_RE.sub(replace_dots, protected)
    # Ellipsis followed by lowercase continuation should not split sentences
    protected = re.sub(r"\.\.\.(?=\s+[a-zäöüß])", "…", protected)
    return protected


def _split_sentences(text: str) -> list[str]:
    protected = _protect_non_sentence_periods(text)
    raw_sentences = re.split(r"(?<=[.!?])\s+|\n+", protected)
    result: list[str] = []
    for item in raw_sentences:
        restored = item.replace("\u2024", ".").strip()
        if word_count(restored) > 0:
            result.append(restored)
    return result


def _chunk_long_block(block: str) -> list[str]:
    if len(block) <= MAX_BLOCK_CHARACTERS:
        return [block]
    sentences = _split_sentences(block)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if len(sentence) > MAX_BLOCK_CHARACTERS:
            if current:
                chunks.append(current)
                current = ""
            for index in range(0, len(sentence), MAX_BLOCK_CHARACTERS):
                chunks.append(sentence[index : index + MAX_BLOCK_CHARACTERS])
            continue
        candidate = f"{current} {sentence}".strip()
        if len(candidate) > MAX_BLOCK_CHARACTERS and current:
            chunks.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


def _clean_markdown_inline(text: str) -> str:
    text = MD_IMAGE_RE.sub("", text)
    text = MD_LINK_RE.sub(r"\1", text)
    return text


def clean_document(raw_text: str, ext: str) -> tuple[list[str], list[str], int]:
    """Clean raw document text into prose blocks, short structural lines, and excluded-line count."""
    normalized = unicodedata.normalize("NFC", raw_text.replace("\r\n", "\n").replace("\r", "\n"))
    lines = normalized.split("\n")
    excluded = 0

    if ext in TEXT_EXTENSIONS:
        lines, fm_excluded = _strip_yaml_frontmatter(lines)
        excluded += fm_excluded

    blocks: list[str] = []
    short_lines: list[str] = []
    current: list[str] = []
    in_code_fence = False
    signature_reached = False

    def flush() -> None:
        nonlocal current
        if not current:
            return
        value = "\n".join(current).strip()
        current = []
        if not value:
            return
        cleaned_value = _clean_markdown_inline(value)
        count = word_count(cleaned_value)
        if count >= MIN_BLOCK_WORDS:
            blocks.extend(_chunk_long_block(cleaned_value))
        elif count > 0 and len(short_lines) < 8:
            short_lines.append(cleaned_value)

    for raw_line in lines:
        # RFC 3676 email signature delimiter is strictly "-- " (trailing space preserved before rstrip)
        if not in_code_fence and raw_line == "-- ":
            flush()
            signature_reached = True
            excluded += 1
            continue
        if signature_reached:
            excluded += 1
            continue

        line = raw_line.rstrip()
        stripped = line.strip()

        if stripped.startswith("```") or stripped.startswith("~~~"):
            flush()
            in_code_fence = not in_code_fence
            excluded += 1
            continue
        if in_code_fence:
            excluded += 1
            continue
        if not stripped:
            flush()
            continue
        if stripped.startswith(">"):
            flush()
            excluded += 1
            continue
        if TABLE_SEP_RE.match(stripped) or (
            stripped.count("|") >= 2 and re.search(r"\S\s*\|\s*\S", stripped)
        ):
            flush()
            excluded += 1
            continue
        if HRULE_RE.match(stripped):
            flush()
            excluded += 1
            continue
        if EMAIL_HEADER_RE.match(stripped) or EMAIL_QUOTE_INTRO_RE.match(stripped):
            flush()
            excluded += 1
            continue
        current.append(line)

    flush()
    return blocks, short_lines, excluded


def _shingles(text: str, size: int = 5) -> set[tuple[str, ...]]:
    tokens = _normalize_words(text)
    if len(tokens) < size:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[index : index + size]) for index in range(len(tokens) - size + 1)}


def _jaccard(left: set[tuple[str, ...]], right: set[tuple[str, ...]]) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def _assign_families(clean_documents: Sequence[str]) -> list[str]:
    representatives: list[set[tuple[str, ...]]] = []
    family_ids: list[str] = []
    for text in clean_documents:
        signature = _shingles(text)
        match: int | None = None
        for index, representative in enumerate(representatives):
            if _jaccard(signature, representative) >= 0.78:
                match = index
                break
        if match is None:
            representatives.append(signature)
            match = len(representatives) - 1
        family_ids.append(f"F{match + 1:03d}")
    return family_ids


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _mattr(tokens: list[str], window: int = 50) -> float:
    if not tokens:
        return 0.0
    lowered = [token.casefold() for token in tokens]
    if len(lowered) <= window:
        return round(len(set(lowered)) / len(lowered), 3)
    counts: Counter[str] = Counter(lowered[:window])
    total_ratio = len(counts) / window
    steps = 1
    for index in range(window, len(lowered)):
        outgoing = lowered[index - window]
        counts[outgoing] -= 1
        if counts[outgoing] == 0:
            del counts[outgoing]
        counts[lowered[index]] += 1
        total_ratio += len(counts) / window
        steps += 1
    return round(total_ratio / steps, 3)


def _strip_code_and_urls(text: str) -> str:
    text = INLINE_CODE_RE.sub(" ", text)
    text = URL_RE.sub(" ", text)
    return text


def _document_metrics(text: str) -> dict[str, float]:
    lines = text.splitlines()
    bold_count = len(BOLD_RE.findall(text))
    italic_count = len(ITALIC_RE.findall(BOLD_RE.sub("", text)))
    list_lines = sum(1 for line in lines if re.match(r"^\s*(?:[-*+] |\d+[.)] )", line))
    heading_lines = sum(1 for line in lines if re.match(r"^\s{0,3}#{1,6}\s+", line))

    prose = _strip_code_and_urls(text)
    tokens = words(prose)
    token_count = max(len(tokens), 1)
    lowered_tokens = [token.casefold() for token in tokens]

    sentences = _split_sentences(prose)
    sentence_lengths = [float(word_count(sentence)) for sentence in sentences if word_count(sentence)]
    sentence_count = max(len(sentence_lengths), 1)

    paragraphs = [paragraph for paragraph in re.split(r"\n\s*\n", prose) if paragraph.strip()]
    paragraph_lengths = [float(word_count(paragraph)) for paragraph in paragraphs]
    single_sentence_paragraphs = sum(
        1 for paragraph in paragraphs if len(_split_sentences(paragraph)) == 1
    )

    starters = 0
    for sentence in sentences:
        first_tokens = words(sentence)
        if first_tokens and first_tokens[0].casefold() in CONJUNCTION_STARTERS:
            starters += 1

    contractions = len(CONTRACTION_RE.findall(prose))
    first_sg = sum(1 for token in lowered_tokens if token in FIRST_PERSON_SINGULAR)
    first_pl = sum(1 for token in lowered_tokens if token in FIRST_PERSON_PLURAL)
    # Count German formal "Sie"/"Ihr"/"Ihnen" case-sensitively plus lowercase second-person forms
    second_p = sum(
        1
        for raw, low in zip(tokens, lowered_tokens, strict=True)
        if low in SECOND_PERSON or raw in {"Sie", "Ihr", "Ihre", "Ihrem", "Ihren", "Ihrer"}
    )

    p25 = _percentile(sentence_lengths, 0.25)
    p75 = _percentile(sentence_lengths, 0.75)

    def per_k(count: float) -> float:
        return round(count * 1000 / token_count, 3)

    return {
        "words": float(len(tokens)),
        "sentence_count": float(len(sentence_lengths)),
        "paragraph_count": float(len(paragraphs)),
        "sentence_words_mean": round(statistics.fmean(sentence_lengths), 3)
        if sentence_lengths
        else 0.0,
        "sentence_words_median": round(statistics.median(sentence_lengths), 3)
        if sentence_lengths
        else 0.0,
        "sentence_words_p25": round(p25, 3),
        "sentence_words_p75": round(p75, 3),
        "sentence_words_iqr": round(p75 - p25, 3),
        "sentence_words_stdev": round(statistics.pstdev(sentence_lengths), 3)
        if len(sentence_lengths) > 1
        else 0.0,
        "short_sentence_share": round(
            sum(1 for length in sentence_lengths if length <= 8) / sentence_count, 3
        ),
        "long_sentence_share": round(
            sum(1 for length in sentence_lengths if length >= 25) / sentence_count, 3
        ),
        "paragraph_words_median": round(statistics.median(paragraph_lengths), 3)
        if paragraph_lengths
        else 0.0,
        "single_sentence_paragraph_share": round(
            single_sentence_paragraphs / max(len(paragraphs), 1), 3
        ),
        "question_marks_per_1000_words": per_k(prose.count("?")),
        "exclamation_marks_per_1000_words": per_k(prose.count("!")),
        "colons_per_1000_words": per_k(prose.count(":")),
        "semicolons_per_1000_words": per_k(prose.count(";")),
        "parentheses_per_1000_words": per_k((prose.count("(") + prose.count(")")) / 2),
        "em_dashes_per_1000_words": per_k(prose.count("—") + prose.count(" -- ")),
        "en_dashes_per_1000_words": per_k(prose.count("–")),
        "ellipsis_per_1000_words": per_k(prose.count("…") + prose.count("...")),
        "commas_per_sentence": round(prose.count(",") / sentence_count, 3),
        "list_lines_share": round(list_lines / max(len(lines), 1), 3),
        "heading_lines_share": round(heading_lines / max(len(lines), 1), 3),
        "bold_markers_per_1000_words": per_k(bold_count),
        "italic_markers_per_1000_words": per_k(italic_count),
        "contractions_per_1000_words": per_k(contractions),
        "first_person_singular_per_1000_words": per_k(first_sg),
        "first_person_plural_per_1000_words": per_k(first_pl),
        "second_person_per_1000_words": per_k(second_p),
        "conjunction_sentence_starters_share": round(starters / sentence_count, 3),
        "mattr_50": _mattr(tokens, 50),
        "avg_word_length": round(statistics.fmean(len(token) for token in tokens), 3)
        if tokens
        else 0.0,
    }


def _discourse_marker_summary(documents: Sequence[str]) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    doc_coverage: Counter[str] = Counter()
    total_words = 0
    for doc in documents:
        prose = _strip_code_and_urls(doc)
        total_words += word_count(prose)
        lowered = prose.casefold()
        for marker in DISCOURSE_MARKERS:
            matches = len(re.findall(rf"(?<!\w){re.escape(marker)}(?!\w)", lowered))
            if matches:
                counts[marker] += matches
                doc_coverage[marker] += 1

    observed = [
        {"marker": marker, "count": count, "documents": doc_coverage[marker]}
        for marker, count in counts.most_common(15)
        if count >= 2
    ]
    ai_markers = (
        "delve",
        "moreover",
        "furthermore",
        "nevertheless",
        "consequently",
        "notably",
        "crucially",
        "importantly",
        "darüber hinaus",
        "nichtsdestotrotz",
        "folglich",
    )
    absent_common_markers = (
        [marker for marker in ai_markers if counts[marker] == 0] if total_words >= 1500 else []
    )
    return {
        "observed_recurring": observed,
        "absent_common_ai_markers": absent_common_markers,
    }


def analyze_documents(documents: Sequence[str]) -> dict[str, Any]:
    """Compute equal-document-weighted stylometry across cleaned documents."""
    non_empty = [document for document in documents if document.strip()]
    if not non_empty:
        return {
            "document_count": 0,
            "equal_document_weighting": True,
            "measures": {},
            "discourse_markers": {"observed_recurring": [], "absent_common_ai_markers": []},
        }
    per_doc = [_document_metrics(document) for document in non_empty]
    measures: dict[str, dict[str, float]] = {}
    for name in per_doc[0]:
        values = [doc[name] for doc in per_doc]
        measures[name] = {
            "median": round(statistics.median(values), 3),
            "p25": round(_percentile(values, 0.25), 3),
            "p75": round(_percentile(values, 0.75), 3),
        }
    return {
        "document_count": len(per_doc),
        "equal_document_weighting": True,
        "measures": measures,
        "discourse_markers": _discourse_marker_summary(non_empty),
    }


def _analyze_split(segments: Sequence[CorpusSegment]) -> dict[str, Any]:
    doc_blocks: dict[str, list[str]] = defaultdict(list)
    for segment in segments:
        doc_blocks[segment.document_id].append(segment.text)
    docs = ["\n\n".join(doc_blocks[doc_id]) for doc_id in sorted(doc_blocks)]
    return analyze_documents(docs)


def _balanced_limit(
    segments: Iterable[CorpusSegment], character_budget: int
) -> tuple[CorpusSegment, ...]:
    queues: dict[str, deque[CorpusSegment]] = defaultdict(deque)
    for segment in segments:
        queues[segment.document_id].append(segment)
    selected: list[CorpusSegment] = []
    used = 0
    document_ids = deque(sorted(queues))
    while document_ids:
        document_id = document_ids.popleft()
        queue = queues[document_id]
        segment = queue.popleft()
        cost = len(segment.text)
        if used + cost <= character_budget or not selected:
            selected.append(segment)
            used += cost
        if queue and used < character_budget:
            document_ids.append(document_id)
    return tuple(selected)


def _quality(clean_words: int, families: int) -> Literal["provisional", "usable", "strong"]:
    if clean_words >= 8_000 and families >= 8:
        return "strong"
    if clean_words >= 3_000 and families >= 3:
        return "usable"
    return "provisional"


def _select_holdout_families(
    summaries: Sequence[DocumentSummary],
) -> set[str]:
    family_hashes: dict[str, list[str]] = defaultdict(list)
    family_buckets: dict[str, Counter[str]] = defaultdict(Counter)
    for summary in summaries:
        family_hashes[summary.family_id].append(summary.content_sha256)
        family_buckets[summary.family_id][summary.bucket] += 1

    unique_families = sorted(family_hashes)
    holdout_target = min(max(1, round(len(unique_families) * 0.2)), len(unique_families) - 2)

    def content_rank(family_id: str) -> str:
        joined = "|".join(sorted(family_hashes[family_id]))
        return hashlib.sha256(joined.encode("utf-8")).hexdigest()

    # Stratify across buckets so multi-folder collections keep genres in both splits
    by_bucket: dict[str, list[str]] = defaultdict(list)
    for family_id in unique_families:
        primary_bucket = family_buckets[family_id].most_common(1)[0][0]
        by_bucket[primary_bucket].append(family_id)
    for bucket in by_bucket:
        by_bucket[bucket].sort(key=content_rank)

    # Round-robin pick from buckets with >=2 remaining families first, then any remaining
    selected: set[str] = set()
    ordered_buckets = sorted(by_bucket, key=lambda b: (-len(by_bucket[b]), b))
    while len(selected) < holdout_target:
        progressed = False
        for bucket in ordered_buckets:
            remaining = [fam for fam in by_bucket[bucket] if fam not in selected]
            if len(remaining) >= 2 and len(selected) < holdout_target:
                selected.add(remaining[0])
                progressed = True
        if not progressed:
            fallback = sorted(
                (fam for fam in unique_families if fam not in selected),
                key=content_rank,
            )
            if not fallback:
                break
            selected.add(fallback[0])
    return selected


def _discover_files(
    inputs: Sequence[Path], exclude_globs: Sequence[str], out_dir: Path | None = None
) -> list[tuple[Path, str, str]]:
    """Return sorted list of (absolute_path, display_rel_path, bucket)."""
    found: list[tuple[Path, str, str]] = []
    seen: set[Path] = set()
    resolved_out = out_dir.expanduser().resolve() if out_dir is not None else None

    def is_excluded(rel_str: str, name: str) -> bool:
        return any(
            fnmatch.fnmatch(rel_str, pattern) or fnmatch.fnmatch(name, pattern)
            for pattern in exclude_globs
        )

    def is_inside_out(path: Path) -> bool:
        if resolved_out is None:
            return False
        return path == resolved_out or resolved_out in path.parents

    for raw_input in inputs:
        target = raw_input.expanduser().resolve()
        if not target.exists():
            raise CorpusError(f"Input path does not exist: {raw_input}")
        if target.is_file():
            if target in seen or is_inside_out(target):
                continue
            rel = target.name
            if not is_excluded(rel, target.name):
                seen.add(target)
                found.append((target, rel, "."))
            continue

        for root, dirs, files in os.walk(target):
            root_path = Path(root).resolve()
            dirs[:] = sorted(
                d
                for d in dirs
                if d not in SKIP_DIRS
                and not d.startswith(".")
                and not is_inside_out((root_path / d).resolve())
            )
            for filename in sorted(files):
                if filename.startswith("."):
                    continue
                full = Path(root) / filename
                resolved = full.resolve()
                if resolved in seen or is_inside_out(resolved):
                    continue
                rel_path = full.relative_to(target)
                rel_str = rel_path.as_posix()
                if is_excluded(rel_str, filename):
                    continue
                seen.add(resolved)
                bucket = rel_path.parent.as_posix() if rel_path.parent != Path(".") else "."
                found.append((resolved, rel_str, bucket))

    found.sort(key=lambda item: item[1])
    return found


def _format_corpus_markdown(
    title: str,
    segments: Sequence[CorpusSegment],
    summaries_by_id: dict[str, DocumentSummary],
    metrics: dict[str, Any] | None = None,
) -> str:
    lines: list[str] = [f"# {title}", ""]
    if metrics is not None:
        lines.append("## Split stylometry (equal-document weighted)")
        lines.append("")
        lines.append("```json")
        lines.append(json.dumps(metrics, indent=2, ensure_ascii=False))
        lines.append("```")
        lines.append("")

    grouped: dict[str, list[CorpusSegment]] = defaultdict(list)
    for segment in segments:
        grouped[segment.document_id].append(segment)

    for doc_id in sorted(grouped):
        summary = summaries_by_id[doc_id]
        lines.append(
            f"## {doc_id} ({summary.source_path}) — family `{summary.family_id}`, "
            f"folder `{summary.bucket}`, {summary.word_count} clean words"
        )
        if summary.short_lines:
            joined_short = " | ".join(item.replace("\n", " / ") for item in summary.short_lines[:6])
            lines.append(f"Short lines/headings/openings: {joined_short}")
        lines.append("")
        for segment in grouped[doc_id]:
            lines.append(f"### [{segment.id}] ({segment.word_count} words)")
            lines.append(segment.text)
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _source_ngrams(texts: Iterable[str], size: int = 8) -> list[str]:
    ngrams: set[str] = set()
    for text in texts:
        tokens = _normalize_words(text)
        for index in range(len(tokens) - size + 1):
            ngrams.add(" ".join(tokens[index : index + size]))
    return sorted(ngrams)


def run_prepare(args: argparse.Namespace) -> int:
    out_dir = Path(args.out).expanduser().resolve()
    files = _discover_files([Path(item) for item in args.inputs], args.exclude, out_dir=out_dir)
    if not files:
        raise CorpusError("No candidate files found in the supplied path(s).")

    skipped: list[SkippedFile] = []
    cleaned_docs: list[tuple[str, str, list[str], list[str], int, str]] = []

    for full_path, rel_path, bucket in files:
        try:
            raw_text = extract_file(full_path, args.max_file_bytes)
        except (ValueError, OSError) as exc:
            skipped.append(SkippedFile(path=rel_path, reason=str(exc)))
            continue
        blocks, short_lines, excluded = clean_document(raw_text, full_path.suffix.casefold())
        if not blocks:
            skipped.append(
                SkippedFile(path=rel_path, reason="no usable prose after stripping code/quotes/tables")
            )
            continue
        digest = hashlib.sha256("\n\n".join(blocks).encode("utf-8")).hexdigest()
        cleaned_docs.append((rel_path, bucket, blocks, short_lines, excluded, digest))

    if not cleaned_docs:
        raise CorpusError("No usable writing samples remained after cleaning.")

    family_ids = _assign_families(["\n\n".join(item[2]) for item in cleaned_docs])
    seen_blocks: set[str] = set()
    segments: list[CorpusSegment] = []
    summaries: list[DocumentSummary] = []
    duplicate_blocks = 0
    excluded_lines = sum(item[4] for item in cleaned_docs)

    for doc_idx, ((rel_path, bucket, blocks, short_lines, _, digest), family_id) in enumerate(
        zip(cleaned_docs, family_ids, strict=True), start=1
    ):
        doc_id = f"D{doc_idx:03d}"
        kept_blocks: list[str] = []
        block_num = 0
        for block in blocks:
            fp = hashlib.sha256(re.sub(r"\s+", " ", block).strip().casefold().encode()).hexdigest()
            if fp in seen_blocks:
                duplicate_blocks += 1
                continue
            seen_blocks.add(fp)
            block_num += 1
            kept_blocks.append(block)
            segments.append(
                CorpusSegment(
                    id=f"{doc_id}:B{block_num:03d}",
                    document_id=doc_id,
                    family_id=family_id,
                    bucket=bucket,
                    source_path=rel_path,
                    text=block,
                    word_count=word_count(block),
                )
            )
        if kept_blocks:
            summaries.append(
                DocumentSummary(
                    id=doc_id,
                    family_id=family_id,
                    bucket=bucket,
                    source_path=rel_path,
                    word_count=sum(word_count(block) for block in kept_blocks),
                    block_count=len(kept_blocks),
                    short_lines=tuple(short_lines),
                    content_sha256=digest,
                )
            )
        else:
            skipped.append(SkippedFile(path=rel_path, reason="duplicate content"))

    total_words = sum(segment.word_count for segment in segments)
    if total_words < args.min_words:
        raise CorpusError(
            f"Found only {total_words} clean words; need at least {args.min_words} clean words."
        )

    unique_families = sorted({segment.family_id for segment in segments})
    warnings: list[str] = []
    holdout_mode: Literal["family", "block", "none"] = "family"

    if len(unique_families) >= 4:
        holdout_families = _select_holdout_families(summaries)
        train_source = [s for s in segments if s.family_id not in holdout_families]
        holdout_source = [s for s in segments if s.family_id in holdout_families]
    else:
        holdout_mode = "block"
        train_source = [s for idx, s in enumerate(segments) if idx % 5 != 4]
        holdout_source = [s for idx, s in enumerate(segments) if idx % 5 == 4]
        if not holdout_source and len(segments) > 1:
            holdout_source = [train_source.pop()]
        if not holdout_source and len(segments) == 1:
            # Split single long block on sentence midpoint if enough sentences exist
            only = segments[0]
            sents = _split_sentences(only.text)
            if len(sents) >= 6:
                split_at = max(1, round(len(sents) * 0.8))
                train_text = " ".join(sents[:split_at])
                hold_text = " ".join(sents[split_at:])
                train_source = [
                    CorpusSegment(
                        id=f"{only.document_id}:B001",
                        document_id=only.document_id,
                        family_id=only.family_id,
                        bucket=only.bucket,
                        source_path=only.source_path,
                        text=train_text,
                        word_count=word_count(train_text),
                    )
                ]
                holdout_source = [
                    CorpusSegment(
                        id=f"{only.document_id}:B002",
                        document_id=only.document_id,
                        family_id=only.family_id,
                        bucket=only.bucket,
                        source_path=only.source_path,
                        text=hold_text,
                        word_count=word_count(hold_text),
                    )
                ]
            else:
                holdout_mode = "none"
                warnings.append("Single short block could not be split into a holdout set.")
        if holdout_mode == "block":
            warnings.append(
                "Fewer than 4 independent document families; holdout validation uses held-out blocks instead of held-out documents."
            )

    train = _balanced_limit(train_source, args.max_train_chars)
    holdout = _balanced_limit(holdout_source, args.max_holdout_chars)
    quality = _quality(total_words, len(unique_families))

    if quality == "provisional":
        warnings.append(
            "Provisional profile (<3,000 clean words or <3 document families): cap traits at provisional strength."
        )
    sampled_words = sum(s.word_count for s in (*train, *holdout))
    if sampled_words < total_words:
        warnings.append(
            f"Sampled {sampled_words:,} balanced words from {total_words:,} total clean words to fit context budget."
        )

    out_dir.mkdir(parents=True, exist_ok=True, mode=0o700)

    train_metrics = _analyze_split(train)
    holdout_metrics = _analyze_split(holdout)
    summaries_by_id = {summary.id: summary for summary in summaries}

    summary_payload = {
        "stats": {
            "discovered_files": len(files),
            "included_documents": len(summaries),
            "skipped_files": len(skipped),
            "document_families": len(unique_families),
            "buckets": sorted({s.bucket for s in summaries}),
            "clean_words": total_words,
            "train_words": sum(s.word_count for s in train),
            "holdout_words": sum(s.word_count for s in holdout),
            "duplicate_blocks_removed": duplicate_blocks,
            "excluded_lines": excluded_lines,
            "holdout_mode": holdout_mode,
            "quality": quality,
            "warnings": warnings,
        },
        "documents": [
            {
                "id": s.id,
                "family_id": s.family_id,
                "bucket": s.bucket,
                "source_path": s.source_path,
                "clean_words": s.word_count,
                "blocks": s.block_count,
            }
            for s in summaries
        ],
        "skipped": [asdict(item) for item in skipped],
        "train_metrics": train_metrics,
        "holdout_metrics": holdout_metrics,
    }

    (out_dir / "summary.json").write_text(
        json.dumps(summary_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out_dir / "train-corpus.md").write_text(
        _format_corpus_markdown("Discovery Corpus (Train Split)", train, summaries_by_id),
        encoding="utf-8",
    )
    (out_dir / "holdout-corpus.md").write_text(
        _format_corpus_markdown(
            "Validation Corpus (Blind Holdout Split)", holdout, summaries_by_id, holdout_metrics
        ),
        encoding="utf-8",
    )
    (out_dir / "leakage-index.json").write_text(
        json.dumps(
            {
                "ngram_size": 8,
                "ngrams": _source_ngrams((segment.text for segment in segments), size=8),
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    print(
        f"Prepared {len(summaries)} documents ({len(unique_families)} families, "
        f"{total_words:,} clean words, quality={quality}, holdout={holdout_mode})."
    )
    print(
        f"Split: train={sum(s.word_count for s in train):,} words ({len(train)} blocks), "
        f"holdout={sum(s.word_count for s in holdout):,} words ({len(holdout)} blocks)."
    )
    if skipped:
        print(f"Skipped {len(skipped)} file(s): see {out_dir / 'summary.json'}")
    for warning in warnings:
        print(f"Warning: {warning}")
    print(f"Outputs: {out_dir}")
    return 0


def check_leakage(profile_text: str, ngrams: set[str], ngram_size: int = 8) -> list[str]:
    findings: list[str] = []
    for line_no, raw_line in enumerate(profile_text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        for match in EMAIL_LEAK_RE.finditer(line):
            findings.append(f"line {line_no} [email]: {match.group(0)}")
        for match in SECRET_LEAK_RE.finditer(line):
            findings.append(f"line {line_no} [secret]: {match.group(0)[:24]}")
        for match in PHONE_LEAK_RE.finditer(line):
            candidate = match.group(0)
            if ISO_DATE_RE.match(candidate):
                continue
            findings.append(f"line {line_no} [phone]: {candidate}")
        tokens = _normalize_words(line)
        seen_on_line = False
        for idx in range(len(tokens) - ngram_size + 1):
            window = " ".join(tokens[idx : idx + ngram_size])
            if window in ngrams:
                findings.append(f"line {line_no} [copied-phrase]: {window!r}")
                seen_on_line = True
                break
        if seen_on_line:
            continue
    return findings


def run_check_leakage(args: argparse.Namespace) -> int:
    profile_path = Path(args.profile).expanduser().resolve()
    index_path = Path(args.index).expanduser().resolve()
    if not profile_path.is_file():
        print(f"Error: profile file not found: {profile_path}", file=sys.stderr)
        return 2
    if not index_path.is_file():
        print(f"Error: leakage index not found: {index_path}", file=sys.stderr)
        return 2

    index_data = json.loads(index_path.read_text(encoding="utf-8"))
    ngrams = set(index_data.get("ngrams", []))
    ngram_size = int(index_data.get("ngram_size", args.ngram_size))
    findings = check_leakage(profile_path.read_text(encoding="utf-8"), ngrams, ngram_size)
    if findings:
        print(f"Leakage check found {len(findings)} item(s) to rephrase:")
        for finding in findings:
            print(f"  - {finding}")
        return 1
    print("Leakage check passed: no copied phrases, emails, phone numbers, or secrets found.")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="prepare_corpus.py")
    sub = parser.add_subparsers(dest="command", required=True)

    prep = sub.add_parser("prepare", help="clean, analyze, and split writing samples")
    prep.add_argument("inputs", nargs="+", help="files or directories of writing samples")
    prep.add_argument("--out", required=True, help="temporary output directory")
    prep.add_argument("--exclude", action="append", default=[], help="glob pattern to exclude")
    prep.add_argument("--max-train-chars", type=int, default=90_000)
    prep.add_argument("--max-holdout-chars", type=int, default=35_000)
    prep.add_argument("--min-words", type=int, default=600)
    prep.add_argument("--max-file-bytes", type=int, default=2_000_000)

    leak = sub.add_parser(
        "check-leakage", help="check a generated voice profile for copied corpus passages or PII"
    )
    leak.add_argument("profile", help="path to generated voice-profile.md")
    leak.add_argument("--index", required=True, help="path to leakage-index.json from prepare")
    leak.add_argument("--ngram-size", type=int, default=8)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "prepare":
            return run_prepare(args)
        return run_check_leakage(args)
    except CorpusError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
