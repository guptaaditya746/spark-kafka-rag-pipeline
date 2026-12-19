"""Grounded answer generation with Claude.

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


def llm_enabled() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))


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


def parse_response(response, hits: list[dict]) -> dict:
    """Flatten text blocks into an answer and map citations back to chunks."""
    answer_parts: list[str] = []
    citations: list[dict] = []
    for block in response.content:
        if block.type != "text":
            continue  # thinking / fallback markers
        answer_parts.append(block.text)
        for c in getattr(block, "citations", None) or []:
            idx = getattr(c, "document_index", None)
            hit = hits[idx] if idx is not None and 0 <= idx < len(hits) else {}
            citations.append(
                {
                    "ref": (idx + 1) if idx is not None else None,
                    "cited_text": getattr(c, "cited_text", None),
                    "chunk_id": hit.get("chunk_id"),
                    "doc_id": hit.get("doc_id"),
                    "title": hit.get("title"),
                    "source_url": hit.get("source_url"),
                }
            )
    return {
        "answer": "".join(answer_parts).strip(),
        "citations": citations,
        "model": response.model,
        "stop_reason": response.stop_reason,
        "usage": {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        },
    }


async def answer(question: str, hits: list[dict]) -> dict:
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
