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
    text_b = "Intro. The beta method is great at recall. More text."
    a0 = text_b.index("beta")
    cit = NS(type="char_location", document_index=1, cited_text="beta method is great",
             start_char_index=a0, end_char_index=a0 + len("beta method is great"))
    resp = NS(
        content=[
            NS(type="thinking", thinking=""),
            NS(type="text", text="Answer: ", citations=None),
            NS(type="text", text="beta.", citations=[cit, cit]),  # duplicate is collapsed
        ],
        model="claude-opus-5-5",
        stop_reason="end_turn",
        usage=NS(input_tokens=100, output_tokens=10),
    )
    hits = [{"chunk_id": "a:0", "doc_id": "a", "text": "x"},
            {"chunk_id": "b:3", "doc_id": "b", "title": "B", "text": text_b, "path": "s3a://documents/raw/b.pdf"}]
    out = llm.parse_response(resp, hits)
    assert out["answer"] == "Answer: beta."
    assert out["segments"] == [{"text": "Answer: ", "citations": []}, {"text": "beta.", "citations": [1]}]
    [c] = out["citations"]
    assert (c["n"], c["ref"], c["chunk_id"], c["doc_id"], c["path"]) == (1, 2, "b:3", "b", "s3a://documents/raw/b.pdf")
    assert c["position"] == len("Answer: beta.")  # marker goes after the cited sentence
    assert c["excerpt"] == {"before": "Intro. The ", "highlight": "beta method is great", "after": " at recall. More text."}


def test_highlight_span_falls_back_to_search_when_offsets_disagree():
    text = "alpha beta gamma"
    assert llm.highlight_span(text, "beta", 6, 10) == (6, 10)
    assert llm.highlight_span(text, "beta", 0, 3) == (6, 10)  # wrong offsets: search instead
    assert llm.highlight_span(text, "delta", 0, 3) is None


def test_find_page_tolerates_pdf_line_breaks_and_hyphenation(monkeypatch):
    from ragapp import sources

    pages = ["Title page", "We propose a re-\ntrieval augmented model.\nIt works", "Results"]
    monkeypatch.setattr(sources, "_page_texts", lambda key: tuple(sources._norm(p) for p in pages))
    assert sources.find_page("k.pdf", "We propose a retrieval augmented model.") == 2
    assert sources.find_page("k.pdf", "nowhere in this document at all") is None


def test_object_key_only_for_configured_bucket():
    from ragapp import sources

    assert sources.object_key("s3a://documents/raw/arxiv/1.pdf") == "raw/arxiv/1.pdf"
    assert sources.object_key("s3a://other-bucket/raw/1.pdf") is None
    assert sources.object_key(None) is None