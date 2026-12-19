"""Hybrid retrieval: dense (bge) + sparse (BM25) fused server-side with RRF."""

from __future__ import annotations

from qdrant_client.http import models as qm

from .config import settings
from .embedder import embed_query
from .metrics import SEARCH_LATENCY
from .store import DENSE, SPARSE, get_client


def _filter(source: str | None, doc_id: str | None) -> qm.Filter | None:
    must = []
    if source:
        must.append(qm.FieldCondition(key="source", match=qm.MatchValue(value=source)))
    if doc_id:
        must.append(qm.FieldCondition(key="doc_id", match=qm.MatchValue(value=doc_id)))
    return qm.Filter(must=must) if must else None


async def search(
    query: str, k: int = 8, source: str | None = None, doc_id: str | None = None, mode: str = "hybrid"
) -> list[dict]:
    with SEARCH_LATENCY.time():
        dense, sparse = await embed_query(query)
        flt = _filter(source, doc_id)
        client = get_client()
        if mode == "dense":
            res = await client.query_points(
                settings.collection_name, query=dense, using=DENSE, query_filter=flt, limit=k, with_payload=True
            )
        elif mode == "sparse":
            res = await client.query_points(
                settings.collection_name, query=sparse, using=SPARSE, query_filter=flt, limit=k, with_payload=True
            )
        else:
            prefetch_limit = max(k * 5, 40)
            res = await client.query_points(
                settings.collection_name,
                prefetch=[
                    qm.Prefetch(query=dense, using=DENSE, filter=flt, limit=prefetch_limit),
                    qm.Prefetch(query=sparse, using=SPARSE, filter=flt, limit=prefetch_limit),
                ],
                query=qm.FusionQuery(fusion=qm.Fusion.RRF),
                limit=k,
                with_payload=True,
            )
    return [{"id": str(p.id), "score": p.score, **(p.payload or {})} for p in res.points]
