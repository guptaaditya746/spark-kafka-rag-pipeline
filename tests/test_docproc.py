from pathlib import Path

import pytest

from docproc import chunk_text, parse_document
from docproc.parsing import clean_text, tei_to_document

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE_URL = "https://arxiv.org/pdf/1706.03762v7"  # "Attention Is All You Need"


@pytest.fixture(scope="session")
def sample_pdf() -> bytes:
    """Real-world PDF, downloaded once and cached (not committed: arXiv licence)."""
    path = FIXTURES / "sample.pdf"
    if not path.exists():
        requests = pytest.importorskip("requests")
        try:
            r = requests.get(SAMPLE_URL, timeout=60)
            r.raise_for_status()
        except Exception as exc:
            pytest.skip(f"sample PDF unavailable offline: {exc}")
        FIXTURES.mkdir(exist_ok=True)
        path.write_bytes(r.content)
    return path.read_bytes()


def test_clean_text_joins_hyphenation_and_collapses_whitespace():
    assert clean_text("trans-\nformer   model\n\n\n\nnext") == "transformer model\n\nnext"


def test_clean_text_repairs_or_drops_surrogates():
    paired = "x \ud835\udcb3 y"  # valid surrogate pair for U+1D4B3 (math script X)
    lone = "a \ud835 b"
    assert clean_text(paired) == "x X y"  # re-paired, then NFKC-normalised
    out = clean_text(lone)
    out.encode("utf-8")  # must not raise
    assert out == "a b"


def test_parse_real_pdf_with_pypdf(sample_pdf):
    doc = parse_document(sample_pdf, "x/sample.pdf")
    assert doc.parser == "pypdf"
    assert doc.n_pages and doc.n_pages > 5
    assert "attention" in doc.text.lower()


def test_parse_text_and_unsupported():
    assert parse_document(b"hello  world", "a.txt").text == "hello world"
    with pytest.raises(ValueError):
        parse_document(b"x", "a.docx")


def test_grobid_tei_conversion():
    tei = b"""<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc><titleStmt>
    <title>My Paper</title></titleStmt></fileDesc><profileDesc><abstract><p>We study X.</p></abstract>
    </profileDesc></teiHeader><text><body><div><head>Introduction</head><p>First para.</p></div>
    <div><head>Empty</head></div></body></text></TEI>"""
    doc = tei_to_document(tei)
    assert doc.title == "My Paper"
    assert doc.sections == ["Abstract", "Introduction"]
    assert "Introduction\nFirst para." in doc.text


def test_chunking_covers_all_words_with_overlap():
    words = [f"w{i}" for i in range(1000)]
    text = ". ".join(" ".join(words[i : i + 10]) for i in range(0, 1000, 10)) + "."
    chunks = chunk_text("doc", text, max_words=100, overlap_words=20)
    assert len(chunks) > 5
    assert all(c.chunk_id.startswith("doc:") for c in chunks)
    joined = set(" ".join(c.text for c in chunks).replace(".", "").split())
    assert joined == set(words)
    # neighbours share the overlap window
    assert chunks[0].text.split()[-5:][-1].rstrip(".") in chunks[1].text


def test_chunking_is_deterministic_and_rejects_bad_overlap():
    t = "Alpha beta gamma. " * 200
    assert chunk_text("d", t) == chunk_text("d", t)
    with pytest.raises(ValueError):
        chunk_text("d", t, max_words=10, overlap_words=10)


def test_real_pdf_chunks_reasonable(sample_pdf):
    doc = parse_document(sample_pdf, "s.pdf")
    chunks = chunk_text("abc", doc.text)
    assert 15 < len(chunks) < 200
    assert max(c.n_words for c in chunks) <= 220 + 40 + 60
