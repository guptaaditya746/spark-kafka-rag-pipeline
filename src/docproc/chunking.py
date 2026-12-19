"""Paragraph-aware sliding-window chunking.

Chunks are built from whole sentences where possible, sized in words (a cheap,
deterministic proxy for tokens: ~1.3 tokens per English word), with a word
overlap between neighbours so that facts split across a boundary still land
whole in at least one chunk.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

_SENT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    chunk_index: int
    text: str
    n_words: int
    content_hash: str


def _sentences(text: str) -> list[str]:
    out: list[str] = []
    for para in text.split("\n\n"):
        para = " ".join(para.split())
        if para:
            out.extend(s for s in _SENT_RE.split(para) if s)
    return out


def chunk_text(
    doc_id: str,
    text: str,
    max_words: int = 220,
    overlap_words: int = 40,
    min_words: int = 20,
) -> list[Chunk]:
    if overlap_words >= max_words:
        raise ValueError("overlap_words must be smaller than max_words")

    # Split over-long "sentences" (tables, reference lists) into hard windows.
    units: list[list[str]] = []
    for sent in _sentences(text):
        words = sent.split()
        for i in range(0, len(words), max_words):
            units.append(words[i : i + max_words])

    chunks_words: list[list[str]] = []
    current: list[str] = []
    carried = 0  # words at the start of `current` copied from the previous chunk
    for unit in units:
        if current and len(current) + len(unit) > max_words:
            chunks_words.append(current)
            current = current[-overlap_words:] if overlap_words else []
            carried = len(current)
        current = current + unit
    if current:
        # Merge a tiny tail into the previous chunk instead of emitting noise.
        if chunks_words and len(current) < min_words:
            chunks_words[-1] = chunks_words[-1] + current[carried:]
        else:
            chunks_words.append(current)

    chunks = []
    for idx, words in enumerate(chunks_words):
        if len(words) < min_words and len(chunks_words) > 1:
            continue
        body = " ".join(words)
        chunks.append(
            Chunk(
                chunk_id=f"{doc_id}:{idx:05d}",
                chunk_index=idx,
                text=body,
                n_words=len(words),
                content_hash=hashlib.sha256(body.encode()).hexdigest()[:16],
            )
        )
    return chunks
