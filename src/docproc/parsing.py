"""Turn raw document bytes into clean text.

PDFs go to GROBID when ``GROBID_URL`` is set (structure-aware: title, abstract,
section headings) and fall back to pypdf otherwise or on GROBID failure.
Plain text / markdown is decoded directly.
"""

from __future__ import annotations

import io
import logging
import re
import unicodedata
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

TEI_NS = {"tei": "http://www.tei-c.org/ns/1.0"}
_WS_RE = re.compile(r"[ \t\f\v]+")
_MULTI_NL_RE = re.compile(r"\n{3,}")
_HYPHEN_BREAK_RE = re.compile(r"(\w)-\n(\w)")


@dataclass
class ParsedDocument:
    text: str
    title: str | None = None
    n_pages: int | None = None
    parser: str = "unknown"
    sections: list[str] = field(default_factory=list)


def clean_text(text: str) -> str:
    """Normalise unicode, re-join hyphenated line breaks, collapse whitespace."""
    # PDF extractors can emit UTF-16 surrogate halves (e.g. math alphanumerics
    # such as U+1D4B3 split in two). Re-pair valid pairs; replace lone halves,
    # which are not encodable as UTF-8 and break Arrow/Parquet/Kafka downstream.
    text = text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    text = unicodedata.normalize("NFKC", text).replace("\x00", "").replace("\ufffd", "")
    text = _HYPHEN_BREAK_RE.sub(r"\1\2", text)
    lines = [_WS_RE.sub(" ", ln).strip() for ln in text.splitlines()]
    text = "\n".join(lines)
    return _MULTI_NL_RE.sub("\n\n", text).strip()


def _parse_pdf_pypdf(data: bytes) -> ParsedDocument:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception as exc:  # one broken page should not kill the document
            log.warning("pypdf page extraction failed: %s", exc)
    title = None
    try:
        meta_title = (reader.metadata or {}).get("/Title")
        title = str(meta_title).strip() or None if meta_title else None
    except Exception:
        pass
    return ParsedDocument(
        text=clean_text("\n\n".join(pages)),
        title=title,
        n_pages=len(reader.pages),
        parser="pypdf",
    )


def tei_to_document(tei_xml: bytes | str) -> ParsedDocument:
    """Convert GROBID TEI XML to text, keeping section headings as markers."""
    from lxml import etree

    root = etree.fromstring(tei_xml.encode() if isinstance(tei_xml, str) else tei_xml)

    def _text(el) -> str:
        return " ".join("".join(el.itertext()).split())

    title_el = root.find(".//tei:titleStmt/tei:title", TEI_NS)
    title = _text(title_el) if title_el is not None else None

    parts: list[str] = []
    sections: list[str] = []
    abstract = root.find(".//tei:profileDesc/tei:abstract", TEI_NS)
    if abstract is not None and _text(abstract):
        parts.append("Abstract\n" + _text(abstract))
        sections.append("Abstract")

    for div in root.findall(".//tei:text/tei:body/tei:div", TEI_NS):
        head = div.find("tei:head", TEI_NS)
        heading = _text(head) if head is not None else ""
        paras = [_text(p) for p in div.findall("tei:p", TEI_NS)]
        paras = [p for p in paras if p]
        if not paras:
            continue
        if heading:
            sections.append(heading)
            parts.append(heading + "\n" + "\n\n".join(paras))
        else:
            parts.append("\n\n".join(paras))

    return ParsedDocument(
        text=clean_text("\n\n".join(parts)),
        title=title or None,
        parser="grobid",
        sections=sections,
    )


def _parse_pdf_grobid(data: bytes, grobid_url: str, timeout: float) -> ParsedDocument:
    import requests

    resp = requests.post(
        grobid_url.rstrip("/") + "/api/processFulltextDocument",
        files={"input": ("doc.pdf", data, "application/pdf")},
        data={"consolidateHeader": "0"},
        timeout=timeout,
    )
    resp.raise_for_status()
    return tei_to_document(resp.content)


def parse_document(
    data: bytes,
    path: str,
    grobid_url: str | None = None,
    grobid_timeout: float = 120.0,
) -> ParsedDocument:
    """Parse one document. Raises ValueError for unsupported types."""
    lower = path.lower()
    if lower.endswith(".pdf"):
        if grobid_url:
            try:
                doc = _parse_pdf_grobid(data, grobid_url, grobid_timeout)
                if doc.text:
                    return doc
                log.warning("grobid returned empty text for %s, falling back", path)
            except Exception as exc:
                log.warning("grobid failed for %s (%s), falling back to pypdf", path, exc)
        return _parse_pdf_pypdf(data)
    if lower.endswith((".txt", ".md", ".markdown")):
        return ParsedDocument(text=clean_text(data.decode("utf-8", errors="replace")), parser="text")
    raise ValueError(f"unsupported document type: {path}")
