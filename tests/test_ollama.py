"""Ollama provider: prompt grounding, [n] parsing, HTTP behaviour, provider dispatch."""

import asyncio

import httpx
import pytest

from ragapp import llm, llm_ollama
from ragapp.config import Settings, settings

HITS = [
    {"chunk_id": f"d{i}:0000{i}", "doc_id": f"d{i}", "title": f"Paper {i}", "text": f"Chunk text {i}.",
     "path": f"s3a://documents/raw/{i}.pdf"}
    for i in range(1, 4)
]


def test_prompt_numbers_every_retrieved_chunk():
    prompt = llm_ollama.build_prompt("What is RAG?", HITS)
    for i, h in enumerate(HITS, start=1):
        assert f"[{i}] {h['title']}\n{h['text']}" in prompt
    assert prompt.rstrip().endswith("Answer with [n] citations:")
    assert "ONLY the numbered sources" in llm_ollama.SYSTEM_PROMPT


def test_parse_answer_maps_markers_and_drops_invalid_numbers():
    out = llm_ollama.parse_answer("RAG grounds answers [1]. It helps recall [2, 3][7]. Done.", HITS)
    assert out["answer"] == "RAG grounds answers. It helps recall. Done."
    assert out["invalid_markers"] == 1
    assert [s["citations"] for s in out["segments"]] == [[1], [2, 3], []]
    c1, c2, c3 = out["citations"]
    assert (c1["ref"], c1["chunk_id"], c1["position"]) == (1, "d1:00001", len("RAG grounds answers"))
    assert c2["position"] == c3["position"] == len("RAG grounds answers. It helps recall")
    for c in out["citations"]:  # clearly not quoted spans
        assert c["type"] == "source_reference" and c["verified"] is False
        assert c["cited_text"] is None and c["excerpt"] is None


def test_parse_answer_reuses_citation_number_for_repeated_source():
    out = llm_ollama.parse_answer("A [2]. B [Source 2]. C [1]", HITS)
    assert [(c["n"], c["ref"]) for c in out["citations"]] == [(1, 2), (2, 1)]
    assert [s["citations"] for s in out["segments"]] == [[1], [1], [2]]


def test_parse_answer_without_markers_has_no_citations():
    out = llm_ollama.parse_answer("An answer with no markers.", HITS)
    assert out["citations"] == [] and out["answer"] == "An answer with no markers."


def _use_transport(monkeypatch, handler):
    def client():
        return httpx.AsyncClient(base_url="http://ollama.test", transport=httpx.MockTransport(handler))
    monkeypatch.setattr(llm_ollama, "_client", client)


def test_answer_sends_configured_options_and_labels_references(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["body"] = __import__("json").loads(request.content)
        return httpx.Response(200, json={
            "model": "llama3.2:1b", "done_reason": "stop", "prompt_eval_count": 900, "eval_count": 30,
            "message": {"role": "assistant", "content": "RAG retrieves evidence first [1]."},
        })

    _use_transport(monkeypatch, handler)
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    out = asyncio.run(llm.answer("What is RAG?", HITS))
    body = seen["body"]
    assert seen["path"] == "/api/chat" and body["stream"] is False
    assert body["model"] == settings.ollama_model
    assert body["options"] == {"temperature": settings.ollama_temperature,
                               "num_ctx": settings.ollama_num_ctx, "num_predict": settings.ollama_num_predict}
    assert out["citation_mode"] == "source_references"
    assert out["model"] == "ollama/llama3.2:1b"
    assert out["usage"] == {"input_tokens": 900, "output_tokens": 30}
    assert "not verified quotes" in out["note"]


def test_answer_flags_uncited_answers_as_unverified(monkeypatch):
    _use_transport(monkeypatch, lambda r: httpx.Response(200, json={"message": {"content": "Some claim."}}))
    out = asyncio.run(llm_ollama.answer("q", HITS))
    assert out["citations"] == [] and "unverified" in out["note"]


def test_answer_errors_are_typed(monkeypatch):
    _use_transport(monkeypatch, lambda r: httpx.Response(404, json={"error": "model 'x' not found"}))
    with pytest.raises(llm_ollama.LLMFailed, match="not found"):
        asyncio.run(llm_ollama.answer("q", HITS))

    def refuse(request):
        raise httpx.ConnectError("connection refused", request=request)

    _use_transport(monkeypatch, refuse)
    with pytest.raises(llm_ollama.LLMUnavailable):
        asyncio.run(llm_ollama.answer("q", HITS))

    def slow(request):
        raise httpx.ReadTimeout("timed out", request=request)

    _use_transport(monkeypatch, slow)
    with pytest.raises(llm_ollama.LLMUnavailable, match="timed out"):
        asyncio.run(llm_ollama.answer("q", HITS))


def test_provider_settings_from_environment(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "Ollama")
    monkeypatch.setenv("OLLAMA_TIMEOUT_S", "45")
    s = Settings()
    assert s.llm_provider == "ollama" and s.ollama_timeout_s == 45
    monkeypatch.setenv("LLM_PROVIDER", "")
    assert Settings().llm_provider == "anthropic"  # unset keeps the previous behaviour
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    with pytest.raises(ValueError):
        Settings()


def test_enabled_per_provider(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    for provider, enabled in (("ollama", True), ("anthropic", False), ("none", False)):
        monkeypatch.setattr(settings, "llm_provider", provider)
        assert llm.llm_enabled() is enabled
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    assert llm.llm_enabled() is True
