"""Query API: hybrid search and grounded Q&A over the indexed documents.

Run: uvicorn ragapp.api:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

import anthropic
from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from . import llm
from .config import settings
from .embedder import warmup
from .metrics import ASK_LATENCY
from .search import search
from .store import close_client, ensure_collection, get_client
from .tracing import flush, observation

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


async def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if settings.api_key and x_api_key != settings.api_key:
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


@app.get("/health")
async def health():
    info = await get_client().get_collection(settings.collection_name)
    return {
        "status": "ok",
        "collection": settings.collection_name,
        "points": info.points_count,
        "llm_enabled": llm.llm_enabled(),
        "llm_model": settings.llm_model,
    }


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
            result = {
                "answer": None,
                "citations": [],
                "note": "ANTHROPIC_API_KEY is not set: returning retrieved context only.",
            }
        else:
            with observation(
                "generate", as_type="generation", model=settings.llm_model,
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
    return result
