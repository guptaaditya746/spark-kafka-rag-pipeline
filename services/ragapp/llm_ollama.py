"""Grounded answers from a local model served by Ollama (no API key, no cost).

Small local models cannot return verified quoted spans the way Claude's
citations do. Instead each retrieved chunk is numbered in the prompt, the model
is asked to cite with [n] markers, and markers are mapped back to the chunks.
These are *source references*: they say which retrieved chunk the model claims
to have used, not an exact supporting quote, and the response labels them so.
"""

from __future__ import annotations

import logging
import re

import httpx

from .config import settings
from .metrics import LLM_TOKENS

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You answer questions using ONLY the numbered sources in the user message.

Rules:
- Every sentence that states a fact must end with the number of the source it comes from, in square brackets, like [2]. Use several numbers like [1][3] if needed.
- Use only the source numbers shown. Never cite a source you did not use.
- If the sources do not contain the answer, reply exactly: "The documents do not contain this information." Do not use outside knowledge.
- Be concise: answer in at most 6 sentences."""

NOT_FOUND = "The documents do not contain this information."

# [3], [1, 2], [1][4], [Source 2] -> numbers
_MARKER = re.compile(r"\s?\[(?:sources?\s*)?(\d+(?:\s*,\s*\d+)*)\]", re.IGNORECASE)


class LLMUnavailable(Exception):
    """Ollama could not be reached or timed out."""


class LLMFailed(Exception):
    """Ollama answered with an error (e.g. the model is not installed)."""


def build_prompt(question: str, hits: list[dict]) -> str:
    parts = []
    for i, h in enumerate(hits, start=1):
        title = h.get("title") or h.get("doc_id", "document")
        parts.append(f"[{i}] {title}\n{h['text']}")
    return "Sources:\n\n" + "\n\n".join(parts) + f"\n\nQuestion: {question}\nAnswer with [n] citations:"


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=settings.ollama_base_url.rstrip("/"),
        timeout=httpx.Timeout(settings.ollama_timeout_s, connect=settings.ollama_connect_timeout_s),
    )


def _reference(n: int, ref: int, hit: dict) -> dict:
    return {
        "n": n,
        "type": "source_reference",  # the model says it used this chunk; not a verified quote
        "verified": False,
        "ref": ref,  # 1-based position in `contexts`
        "cited_text": None,
        "start_char": None,
        "end_char": None,
        "excerpt": None,
        "locate_text": (hit.get("text") or "")[:400],  # finds the page the chunk starts on
        "chunk_id": hit.get("chunk_id"),
        "doc_id": hit.get("doc_id"),
        "title": hit.get("title"),
        "source_url": hit.get("source_url"),
        "path": hit.get("path"),
    }


def parse_answer(text: str, hits: list[dict]) -> dict:
    """Split the answer at [n] markers and map valid numbers to retrieved chunks.

    Markers are removed from the text; each one attaches its citations to the
    text just before it. Numbers outside 1..len(hits) are dropped and counted.
    """
    segments: list[dict] = []
    citations: list[dict] = []
    by_ref: dict[int, int] = {}
    invalid = 0
    last = 0
    for m in _MARKER.finditer(text):
        piece = text[last:m.start()]
        if piece or not segments:
            segments.append({"text": piece, "citations": []})
        last = m.end()
        for raw in m.group(1).split(","):
            ref = int(raw)
            if not 1 <= ref <= len(hits):
                invalid += 1
                continue
            if ref not in by_ref:
                by_ref[ref] = len(citations) + 1
                citations.append(_reference(by_ref[ref], ref, hits[ref - 1]))
            if by_ref[ref] not in segments[-1]["citations"]:
                segments[-1]["citations"].append(by_ref[ref])
    if text[last:]:
        segments.append({"text": text[last:], "citations": []})

    raw = "".join(s["text"] for s in segments)
    lead = len(raw) - len(raw.lstrip())
    answer = raw.strip()
    offset = 0
    first_pos: dict[int, int] = {}
    for s in segments:
        offset += len(s["text"])
        for n in s["citations"]:
            first_pos.setdefault(n, max(0, min(len(answer), offset - lead)))
    for c in citations:
        c["position"] = first_pos.get(c["n"], len(answer))
    segments = [s for s in segments if s["text"] or s["citations"]]
    return {"answer": answer, "segments": segments, "citations": citations, "invalid_markers": invalid}


async def answer(question: str, hits: list[dict]) -> dict:
    body = {
        "model": settings.ollama_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(question, hits)},
        ],
        "stream": False,
        "keep_alive": settings.ollama_keep_alive,
        "options": {
            "temperature": settings.ollama_temperature,
            "num_ctx": settings.ollama_num_ctx,
            "num_predict": settings.ollama_num_predict,
        },
    }
    try:
        async with _client() as client:
            r = await client.post("/api/chat", json=body)
    except httpx.TimeoutException as exc:
        raise LLMUnavailable(f"Ollama timed out ({type(exc).__name__})") from exc
    except httpx.TransportError as exc:
        raise LLMUnavailable(f"Ollama unreachable at {settings.ollama_base_url}: {exc}") from exc
    if r.status_code != 200:
        try:
            detail = r.json().get("error", r.text)
        except ValueError:
            detail = r.text
        raise LLMFailed(f"Ollama returned {r.status_code}: {detail[:300]}")

    data = r.json()
    text = (data.get("message") or {}).get("content", "")
    usage = {"input_tokens": data.get("prompt_eval_count", 0) or 0, "output_tokens": data.get("eval_count", 0) or 0}
    LLM_TOKENS.labels("input").inc(usage["input_tokens"])
    LLM_TOKENS.labels("output").inc(usage["output_tokens"])

    out = parse_answer(text, hits)
    if out["invalid_markers"]:
        log.info("dropped %d citation markers outside 1..%d", out["invalid_markers"], len(hits))
    if out["answer"].strip().rstrip(".") == NOT_FOUND.rstrip("."):
        out["note"] = "The model found no answer in the retrieved documents."
    elif not out["citations"]:
        out["note"] = ("The model did not cite any retrieved source; treat this answer as unverified "
                       "and check the retrieved chunks.")
    else:
        out["note"] = ("Citations are source references chosen by the local model: they point to "
                       "retrieved chunks, not verified quotes.")
    out.update({
        "model": f"ollama/{data.get('model', settings.ollama_model)}",
        "stop_reason": data.get("done_reason"),
        "usage": usage,
    })
    return out


async def status() -> dict:
    """Whether Ollama answers and has the configured model (short timeouts)."""
    try:
        async with httpx.AsyncClient(base_url=settings.ollama_base_url.rstrip("/"),
                                     timeout=httpx.Timeout(3.0, connect=2.0)) as client:
            r = await client.get("/api/tags")
            r.raise_for_status()
        names = {m.get("name") for m in r.json().get("models", [])} | {m.get("model") for m in r.json().get("models", [])}
        return {"reachable": True, "model_available": settings.ollama_model in names}
    except (httpx.HTTPError, ValueError) as exc:
        return {"reachable": False, "model_available": False, "error": str(exc)[:200]}
