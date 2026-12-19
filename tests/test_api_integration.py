"""Runs against a live Qdrant (QDRANT_URL). Skipped otherwise."""

import os

import pytest

pytestmark = pytest.mark.skipif(not os.getenv("QDRANT_URL"), reason="needs QDRANT_URL")


def test_index_then_search_and_ask_without_llm(monkeypatch):
    monkeypatch.setenv("COLLECTION_NAME", "pytest_docs")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    import asyncio
    import importlib

    import ragapp.config

    importlib.reload(ragapp.config)
    from fastapi.testclient import TestClient

    from ragapp import api, indexer, search, store

    for m in (store, indexer, search, api):
        m.settings = ragapp.config.settings
    msgs = [
        {"chunk_id": f"d{i}:0", "doc_id": f"d{i}", "text": t, "title": f"Doc {i}", "source": "test"}
        for i, t in enumerate(
            [
                "Kafka is a distributed log used for streaming data between services.",
                "Qdrant stores vectors and supports hybrid dense and sparse retrieval.",
                "Airflow schedules batch pipelines as DAGs of tasks.",
            ]
        )
    ]

    async def seed():
        await store.ensure_collection()
        await indexer.index_batch(msgs)
        await store.close_client()

    asyncio.run(seed())
    with TestClient(api.app) as client:
        assert client.get("/health").json()["points"] >= 3
        hits = client.post("/search", json={"query": "which tool schedules DAGs?", "k": 1}).json()["hits"]
        assert hits[0]["doc_id"] == "d2"
        r = client.post("/ask", json={"question": "what stores vectors?", "k": 2}).json()
        assert r["answer"] is None and r["contexts"][0]["doc_id"] == "d1"
