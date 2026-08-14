"""
segmenter.py

Splits raw essay text into paragraphs, then sentences, while tracking the
character offsets of each sentence in the *original* text. Offsets are
what let the frontend highlight the exact substring later -- without them
we'd only be able to say "somewhere in paragraph 3."

This is a lightweight regex-based segmenter (no spaCy/NLTK dependency)
so the prototype has no heavy model downloads and runs offline.
"""

import re
from dataclasses import dataclass

from .lexicon import ABBREVIATIONS

_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'\(])")
_WORD = re.compile(r"[A-Za-z']+")


@dataclass
class Sentence:
    id: str
    paragraph_id: str
    text: str
    start: int          # char offset in the original full text
    end: int             # char offset (exclusive) in the original full text
    word_count: int


@dataclass
class Paragraph:
    id: str
    text: str
    start: int
    end: int
    sentences: list


class SegmentationError(ValueError):
    """Raised when the input text cannot be meaningfully segmented."""


def _looks_like_abbreviation(text: str, split_pos: int) -> bool:
    """Check whether the period just before split_pos ends a known
    abbreviation (e.g. 'Dr.') rather than a sentence."""
    preceding = text[:split_pos].rstrip()
    last_word = re.split(r"\s+", preceding)[-1].strip(".").lower()
    return last_word in ABBREVIATIONS


def split_sentences(paragraph_text: str) -> list:
    """Split a paragraph into sentence strings, guarding against a few
    common false-positive splits (abbreviations, decimal numbers)."""
    if not paragraph_text.strip():
        return []

    raw_pieces = _SENTENCE_BOUNDARY.split(paragraph_text.strip())

    # Recombine pieces that were incorrectly split on an abbreviation.
    merged: list = []
    for piece in raw_pieces:
        if merged and _looks_like_abbreviation(merged[-1], len(merged[-1])):
            merged[-1] = merged[-1] + " " + piece
        else:
            merged.append(piece)

    return [p.strip() for p in merged if p.strip()]


def segment_essay(text: str) -> list:
    """Segment full essay text into Paragraph objects, each containing
    Sentence objects with absolute character offsets.

    Raises SegmentationError if the text has no usable content.
    """
    if not text or not text.strip():
        raise SegmentationError("Essay text is empty.")

    paragraphs: list = []
    cursor = 0
    para_index = 0

    # Split on blank lines but keep track of where each paragraph starts
    # in the original string so offsets stay accurate.
    for raw_para in re.split(r"(\n\s*\n)", text):
        if raw_para.strip() == "" or raw_para.strip("\n") != raw_para and raw_para.strip() == "":
            cursor += len(raw_para)
            continue
        if re.fullmatch(r"\n\s*\n", raw_para):
            cursor += len(raw_para)
            continue

        para_text = raw_para
        para_start = cursor
        stripped = para_text.strip()
        if not stripped:
            cursor += len(raw_para)
            continue

        leading_ws = len(para_text) - len(para_text.lstrip())
        content_start = para_start + leading_ws
        content = para_text.strip()

        para_id = f"p{para_index}"
        sentence_objs: list = []
        search_from = 0
        for sent_text in split_sentences(content):
            local_pos = content.find(sent_text, search_from)
            if local_pos == -1:
                local_pos = search_from
            abs_start = content_start + local_pos
            abs_end = abs_start + len(sent_text)
            search_from = local_pos + len(sent_text)

            sentence_objs.append(
                Sentence(
                    id=f"{para_id}-s{len(sentence_objs)}",
                    paragraph_id=para_id,
                    text=sent_text,
                    start=abs_start,
                    end=abs_end,
                    word_count=len(_WORD.findall(sent_text)),
                )
            )

        if sentence_objs:
            paragraphs.append(
                Paragraph(
                    id=para_id,
                    text=content,
                    start=content_start,
                    end=content_start + len(content),
                    sentences=sentence_objs,
                )
            )
            para_index += 1

        cursor += len(raw_para)

    if not paragraphs:
        raise SegmentationError("No sentences could be extracted from the essay text.")

    return paragraphs
