from types import SimpleNamespace as NS

from ragapp import indexer, llm
from ragapp.store import point_id


def test_validate_rejects_bad_messages():
    assert indexer.validate({"chunk_id": "a", "doc_id": "d", "text": "one two three four"}) is None
    assert "missing" in indexer.validate({"chunk_id": "a", "text": "x y z"})
    assert indexer.validate({"chunk_id": "a", "doc_id": "d", "text": "hi"}) == "text too short"


def test_point_ids_are_deterministic():
    assert point_id("doc:00001") == point_id("doc:00001")
    assert point_id("doc:00001") != point_id("doc:00002")


def test_build_points_keeps_payload_and_named_vectors():
    msgs = [{"chunk_id": "d:0", "doc_id": "d", "text": "a b c", "title": "T", "junk": 1}]
    from qdrant_client.http import models as qm

    sparse = qm.SparseVector(indices=[1], values=[0.5])
    (p,) = indexer.build_points(msgs, [[0.1, 0.2]], [sparse])
    assert set(p.vector) == {"dense", "sparse"}
    assert p.payload["title"] == "T" and "junk" not in p.payload


def test_build_content_one_document_block_per_hit():
    hits = [{"text": "alpha", "title": "Paper A", "chunk_index": 0}, {"text": "beta", "doc_id": "x"}]
    content = llm.build_content("q?", hits)
    assert [b["type"] for b in content] == ["document", "document", "text"]
    assert content[0]["citations"] == {"enabled": True}
    assert content[0]["title"].startswith("[1] Paper A")


def test_parse_response_maps_citations_to_chunks():
    cit = NS(type="char_location", document_index=1, cited_text="beta is great")
    resp = NS(
        content=[
            NS(type="thinking", thinking=""),
            NS(type="text", text="Answer: ", citations=None),
            NS(type="text", text="beta.", citations=[cit]),
        ],
        model="claude-opus-5-5",
        stop_reason="end_turn",
        usage=NS(input_tokens=100, output_tokens=10),
    )
    hits = [{"chunk_id": "a:0", "doc_id": "a"}, {"chunk_id": "b:3", "doc_id": "b", "title": "B"}]
    out = llm.parse_response(resp, hits)
    assert out["answer"] == "Answer: beta."
    assert out["citations"] == [
        {"ref": 2, "cited_text": "beta is great", "chunk_id": "b:3", "doc_id": "b", "title": "B", "source_url": None}
    ]
