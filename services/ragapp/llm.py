"""Grounded answer generation. Provider is chosen with LLM_PROVIDER.

anthropic (this module): Claude with verified quoted-span citations.
ollama (llm_ollama.py): a local model with unverified [n] source references.

Each retrieved chunk is passed as its own `document` content block with
citations enabled, so the answer comes back with machine-checkable citations
(the exact cited span + which chunk it came from) instead of prompt-engineered
"[1]" markers.
"""

from __future__ import annotations

import logging
import os

import anthropic

from .config import settings
from .metrics import LLM_TOKENS

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You answer questions about a document collection using only the documents provided in the user turn.

- Base every factual statement on the documents and cite them.
- If the documents do not contain the answer, say so plainly and state what they do cover; do not fill gaps from general knowledge.
- When documents disagree, say so and attribute each position.
- Be concise: a direct answer first, then supporting detail if it helps."""

_client: anthropic.AsyncAnthropic | None = None


def provider() -> str:
    return settings.llm_provider


def llm_enabled() -> bool:
    if provider() == "ollama":
        return True  # no key needed; reachability is reported by /llm/status
    if provider() == "anthropic":
        return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))
    return False


def model_name() -> str | None:
    return {"anthropic": settings.llm_model, "ollama": f"ollama/{settings.ollama_model}"}.get(provider())


def disabled_note() -> str:
    if provider() == "anthropic":
        return "ANTHROPIC_API_KEY is not set: returning retrieved context only."
    return "LLM_PROVIDER=none: returning retrieved context only."


def get_client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic()
    return _client


def build_content(question: str, hits: list[dict]) -> list[dict]:
    blocks: list[dict] = []
    for i, h in enumerate(hits, start=1):
        title = h.get("title") or h.get("path") or h.get("doc_id", "document")
        blocks.append(
            {
                "type": "document",
                "source": {"type": "text", "media_type": "text/plain", "data": h["text"]},
                "title": f"[{i}] {title} (part {h.get('chunk_index', '?')})",
                "context": f"source_url: {h.get('source_url') or 'n/a'}",
                "citations": {"enabled": True},
            }
        )
    blocks.append({"type": "text", "text": question})
    return blocks


CONTEXT_CHARS = 280  # text shown on each side of a highlight


def highlight_span(text: str, cited: str | None, start: int | None, end: int | None) -> tuple[int, int] | None:
    """Return the (start, end) of the cited passage in ``text``.

    Trusts the API's char_location offsets when they reproduce the cited text,
    otherwise falls back to searching for it (e.g. whitespace differences).
    """
    if not text or not cited:
        return None
    if start is not None and end is not None and 0 <= start < end <= len(text):
        if text[start:end].strip() == cited.strip():
            return start, end
    i = text.find(cited.strip())
    return (i, i + len(cited.strip())) if i >= 0 else None


def _citation(c, hits: list[dict]) -> dict:
    idx = getattr(c, "document_index", None)
    hit = hits[idx] if idx is not None and 0 <= idx < len(hits) else {}
    cited = getattr(c, "cited_text", None)
    span = highlight_span(hit.get("text") or "", cited,
                          getattr(c, "start_char_index", None), getattr(c, "end_char_index", None))
    excerpt = None
    if span:
        text, (a, b) = hit["text"], span
        excerpt = {
            "before": ("…" if a > CONTEXT_CHARS else "") + text[max(0, a - CONTEXT_CHARS):a],
            "highlight": text[a:b],
            "after": text[b:b + CONTEXT_CHARS] + ("…" if b + CONTEXT_CHARS < len(text) else ""),
        }
    return {
        "type": "quoted_span",  # exact supporting text, located by the API
        "verified": span is not None,
        "excerpt": excerpt,
        "ref": (idx + 1) if idx is not None else None,  # 1-based position in `contexts`
        "cited_text": getattr(c, "cited_text", None),
        # char_location offsets into the chunk text: the exact highlight span
        "start_char": getattr(c, "start_char_index", None),
        "end_char": getattr(c, "end_char_index", None),
        "chunk_id": hit.get("chunk_id"),
        "doc_id": hit.get("doc_id"),
        "title": hit.get("title"),
        "source_url": hit.get("source_url"),
        "path": hit.get("path"),
    }


def parse_response(response, hits: list[dict]) -> dict:
    """Flatten text blocks into an answer and map citations back to chunks.

    Returns ``answer`` plus ``segments`` (the answer split where citations
    attach, each with the citation numbers it carries) and a de-duplicated
    ``citations`` list. Each citation has a ``position`` (character offset in
    ``answer`` where its marker goes) and the highlight span inside its chunk.
    """
    raw_parts: list[tuple[str, list]] = []
    for block in response.content:
        if block.type == "text":  # skip thinking / fallback markers
            raw_parts.append((block.text, list(getattr(block, "citations", None) or [])))

    raw = "".join(t for t, _ in raw_parts)
    lead = len(raw) - len(raw.lstrip())
    answer_text = raw.strip()

    citations: list[dict] = []
    by_key: dict[tuple, int] = {}
    segments: list[dict] = []
    offset = 0
    for text, cits in raw_parts:
        offset += len(text)
        nums: list[int] = []
        for c in cits:
            item = _citation(c, hits)
            key = (item["chunk_id"], item["start_char"], item["end_char"], item["cited_text"])
            if key not in by_key:
                item["n"] = len(citations) + 1
                item["position"] = max(0, min(len(answer_text), offset - lead - (len(text) - len(text.rstrip()))))
                by_key[key] = item["n"]
                citations.append(item)
            if by_key[key] not in nums:
                nums.append(by_key[key])
        segments.append({"text": text, "citations": nums})

    return {
        "citation_mode": "quoted_spans",
        "answer": answer_text,
        "segments": segments,
        "citations": citations,
        "model": response.model,
        "stop_reason": response.stop_reason,
        "usage": {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        },
    }


async def answer(question: str, hits: list[dict]) -> dict:
    if provider() == "ollama":
        from . import llm_ollama

        result = await llm_ollama.answer(question, hits)
        result["citation_mode"] = "source_references"
        return result
    return await _answer_anthropic(question, hits)


async def _answer_anthropic(question: str, hits: list[dict]) -> dict:
    response = await get_client().beta.messages.create(
        model=settings.llm_model,
        max_tokens=settings.llm_max_tokens,
        system=SYSTEM_PROMPT,
        output_config={"effort": settings.llm_effort},
        # Server-side fallback: if the model declines on a policy classifier,
        # the API re-runs the request on a suitable fallback model in-call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": build_content(question, hits)}],
    )
    if response.stop_reason == "refusal":
        cat = getattr(response.stop_details, "category", None) if response.stop_details else None
        log.warning("LLM refused (category=%s) request_id=%s", cat, response._request_id)
    LLM_TOKENS.labels("input").inc(response.usage.input_tokens)
    LLM_TOKENS.labels("output").inc(response.usage.output_tokens)
    return parse_response(response, hits)
