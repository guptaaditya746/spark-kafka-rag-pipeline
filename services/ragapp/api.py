"""Query API: hybrid search and grounded Q&A over the indexed documents.

Run: uvicorn ragapp.api:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path

import anthropic
from botocore.exceptions import ClientError
from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.responses import FileResponse, RedirectResponse, Response
from qdrant_client import models as qm
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from . import llm, llm_ollama, sources
from .config import settings
from .embedder import warmup
from .metrics import ASK_LATENCY
from .search import search
from .store import close_client, ensure_collection, get_client
from .tracing import flush, observation, trace_url

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("ragapp.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await ensure_collection()
    await warmup()
    yield
    flush()
    await close_client()


app = FastAPI(title="spark-kafka-rag-pipeline API", version="1.0", lifespan=lifespan)


UI_FILE = Path(__file__).parent / "static" / "index.html"
DOC_ID = re.compile(r"^[0-9a-f]{64}$")


async def require_api_key(
    x_api_key: str | None = Header(default=None),
    key: str | None = Query(default=None, include_in_schema=False),  # for plain links (PDF viewer)
) -> None:
    if settings.api_key and (x_api_key or key) != settings.api_key:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or missing API key")


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    k: int = Field(default=8, ge=1, le=50)
    source: str | None = None
    doc_id: str | None = None
    mode: str = Field(default="hybrid", pattern="^(hybrid|dense|sparse)$")


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    k: int = Field(default=settings.rag_top_k, ge=1, le=30)
    source: str | None = None


def _public(hit: dict) -> dict:
    return {k: hit.get(k) for k in ("chunk_id", "doc_id", "title", "source", "source_url", "chunk_index", "score", "text")}


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse("/ui")


@app.get("/ui", include_in_schema=False)
async def ui():
    return FileResponse(UI_FILE, media_type="text/html")


@app.get("/health")
async def health():
    info = await get_client().get_collection(settings.collection_name)
    return {
        "status": "ok",
        "collection": settings.collection_name,
        "points": info.points_count,
        "llm_provider": llm.provider(),
        "llm_enabled": llm.llm_enabled(),
        "llm_model": llm.model_name(),
    }


@app.get("/llm/status", dependencies=[Depends(require_api_key)])
async def llm_status():
    """Check the configured LLM provider without generating anything."""
    info = {"provider": llm.provider(), "model": llm.model_name(), "enabled": llm.llm_enabled()}
    if llm.provider() == "ollama":
        info.update(base_url=settings.ollama_base_url, **await llm_ollama.status())
    return info


@app.get("/metrics", include_in_schema=False)
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/search", dependencies=[Depends(require_api_key)])
async def search_endpoint(req: SearchRequest):
    hits = await search(req.query, req.k, req.source, req.doc_id, req.mode)
    return {"query": req.query, "mode": req.mode, "hits": [_public(h) for h in hits]}


@app.post("/ask", dependencies=[Depends(require_api_key)])
async def ask(req: AskRequest):
    t0 = time.perf_counter()
    with ASK_LATENCY.time(), observation("rag.ask", as_type="chain", input={"question": req.question}) as trace:
        with observation("retrieve", as_type="retriever", input={"query": req.question, "k": req.k}) as r:
            hits = await search(req.question, req.k, req.source)
            r.update(output=[{"chunk_id": h.get("chunk_id"), "score": h["score"]} for h in hits])

        if not hits:
            result = {"answer": "No indexed documents matched the question.", "citations": []}
        elif not llm.llm_enabled():
            result = {"answer": None, "citations": [], "note": llm.disabled_note()}
        else:
            with observation(
                "generate", as_type="generation", model=llm.model_name(),
                input={"question": req.question, "n_docs": len(hits)},
            ) as gen:
                try:
                    result = await llm.answer(req.question, hits)
                except anthropic.RateLimitError:
                    raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "LLM rate limited, retry later")
                except anthropic.APIStatusError as exc:
                    log.error("LLM error %s: %s", exc.status_code, exc.message)
                    raise HTTPException(status.HTTP_502_BAD_GATEWAY, "LLM request failed")
                except anthropic.APIConnectionError:
                    raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "LLM unreachable")
                except llm_ollama.LLMUnavailable as exc:
                    log.error("%s", exc)
                    raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Ollama unreachable or timed out")
                except llm_ollama.LLMFailed as exc:
                    log.error("%s", exc)
                    raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc))
                await sources.locate_pages(result["citations"])
                gen.update(
                    output=result["answer"],
                    model=result.get("model"),
                    usage_details={
                        "input": result["usage"]["input_tokens"],
                        "output": result["usage"]["output_tokens"],
                    },
                )
        result["contexts"] = [_public(h) for h in hits]
        result["latency_ms"] = round((time.perf_counter() - t0) * 1000)
        trace.update(output=result.get("answer"))
        result["trace_url"] = trace_url()
    return result


@app.get("/documents/{doc_id}/file", dependencies=[Depends(require_api_key)])
async def document_file(doc_id: str):
    """Stream the original file from the object store (opened by the UI at #page=N)."""
    if not DOC_ID.match(doc_id):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "doc_id must be a sha256 hex digest")
    points, _ = await get_client().scroll(
        settings.collection_name,
        scroll_filter=qm.Filter(must=[qm.FieldCondition(key="doc_id", match=qm.MatchValue(value=doc_id))]),
        limit=1,
        with_payload=["path"],
    )
    key = sources.object_key(points[0].payload.get("path")) if points else None
    if not key:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")
    try:
        data, content_type = await asyncio.to_thread(sources.fetch, key)
    except ClientError as exc:
        log.warning("object store error for %s: %s", key, exc)
        raise HTTPException(status.HTTP_404_NOT_FOUND, "original file not available")
    if key.lower().endswith(".pdf"):
        content_type = "application/pdf"
    name = key.rsplit("/", 1)[-1]
    return Response(data, media_type=content_type, headers={
        "Content-Disposition": f'inline; filename="{name}"',
        "Cache-Control": "private, max-age=3600",  # content-addressed: never changes
    })
