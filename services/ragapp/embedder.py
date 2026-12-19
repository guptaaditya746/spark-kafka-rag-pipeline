import asyncio
import logging

from fastembed import SparseTextEmbedding, TextEmbedding
from qdrant_client.http import models as qm

from .config import settings

log = logging.getLogger(__name__)

_dense: TextEmbedding | None = None
_sparse: SparseTextEmbedding | None = None


def _dense_model() -> TextEmbedding:
    global _dense
    if _dense is None:
        log.info("loading dense model %s", settings.embed_model)
        _dense = TextEmbedding(model_name=settings.embed_model, threads=settings.embed_threads)
    return _dense


def _sparse_model() -> SparseTextEmbedding:
    global _sparse
    if _sparse is None:
        log.info("loading sparse model %s", settings.sparse_embed_model)
        _sparse = SparseTextEmbedding(model_name=settings.sparse_embed_model)
    return _sparse


def embed_documents_sync(texts: list[str]) -> tuple[list[list[float]], list[qm.SparseVector]]:
    dense = [v.tolist() for v in _dense_model().passage_embed(texts)]
    sparse = [
        qm.SparseVector(indices=v.indices.tolist(), values=v.values.tolist())
        for v in _sparse_model().passage_embed(texts)
    ]
    return dense, sparse


def embed_query_sync(text: str) -> tuple[list[float], qm.SparseVector]:
    # query_embed applies the model's query prefix (bge) / query-side BM25 weighting
    dense = next(iter(_dense_model().query_embed(text))).tolist()
    sv = next(iter(_sparse_model().query_embed(text)))
    return dense, qm.SparseVector(indices=sv.indices.tolist(), values=sv.values.tolist())


async def embed_documents(texts: list[str]):
    return await asyncio.to_thread(embed_documents_sync, texts)


async def embed_query(text: str):
    return await asyncio.to_thread(embed_query_sync, text)


async def warmup() -> None:
    await asyncio.to_thread(_dense_model)
    await asyncio.to_thread(_sparse_model)
