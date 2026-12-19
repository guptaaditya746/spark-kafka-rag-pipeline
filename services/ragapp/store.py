"""Qdrant collection management: named dense + sparse (BM25/IDF) vectors."""

import logging
import uuid

from qdrant_client import AsyncQdrantClient
from qdrant_client.http import models as qm
from qdrant_client.http.exceptions import UnexpectedResponse

from .config import settings

log = logging.getLogger(__name__)

DENSE = "dense"
SPARSE = "sparse"
POINT_NS = uuid.UUID("6f1c2b1e-8d4a-4c7e-9a52-3b0d7e9f4a21")

_client: AsyncQdrantClient | None = None


def point_id(chunk_id: str) -> str:
    """Deterministic id: re-delivered Kafka messages overwrite, never duplicate."""
    return str(uuid.uuid5(POINT_NS, chunk_id))


def get_client() -> AsyncQdrantClient:
    global _client
    if _client is None:
        _client = AsyncQdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key, timeout=30)
    return _client


async def ensure_collection() -> None:
    client = get_client()
    if not await client.collection_exists(settings.collection_name):
        await client.create_collection(
            collection_name=settings.collection_name,
            vectors_config={DENSE: qm.VectorParams(size=settings.embed_dim, distance=qm.Distance.COSINE)},
            sparse_vectors_config={SPARSE: qm.SparseVectorParams(modifier=qm.Modifier.IDF)},
            optimizers_config=qm.OptimizersConfigDiff(indexing_threshold=10000),
        )
        log.info("created collection %s", settings.collection_name)
    for field, schema in (
        ("doc_id", qm.PayloadSchemaType.KEYWORD),
        ("source", qm.PayloadSchemaType.KEYWORD),
        ("run_id", qm.PayloadSchemaType.KEYWORD),
    ):
        try:
            await client.create_payload_index(settings.collection_name, field, field_schema=schema)
        except UnexpectedResponse:
            pass


async def close_client() -> None:
    global _client
    if _client is not None:
        await _client.close()
        _client = None
