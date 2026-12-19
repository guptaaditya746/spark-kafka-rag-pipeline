"""Original source files and page lookup for citation highlights.

Chunks only carry text, but readers want to jump to the page in the original
PDF. The raw file is still in the object store (the chunk payload keeps its
``path``), so the page is found at query time: extract each page's text once
per document (documents are content-addressed, so the cache never goes stale)
and look for the cited passage in it.
"""

from __future__ import annotations

import asyncio
import io
import logging
import re
from functools import lru_cache
from urllib.parse import urlparse

import boto3
from botocore.config import Config

from .config import settings

log = logging.getLogger(__name__)

_NON_ALNUM = re.compile(r"[\W_]+", re.UNICODE)


def _norm(text: str) -> str:
    """Lowercase alphanumerics only, so PDF line breaks, hyphenation and
    whitespace differences between the parser and pypdf do not matter."""
    return _NON_ALNUM.sub("", text.lower())


@lru_cache(maxsize=1)
def _s3():
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint or None,
        aws_access_key_id=settings.s3_access_key or None,
        aws_secret_access_key=settings.s3_secret_key or None,
        region_name=settings.aws_region,
        config=Config(s3={"addressing_style": "path" if settings.s3_path_style else "auto"},
                      retries={"max_attempts": 3}),
    )


def object_key(path: str | None) -> str | None:
    """`s3a://<bucket>/<key>` -> key, only for the configured documents bucket."""
    if not path:
        return None
    u = urlparse(path)
    if u.scheme not in ("s3", "s3a") or u.netloc != settings.docs_bucket:
        return None
    key = u.path.lstrip("/")
    return key or None


def fetch(key: str) -> tuple[bytes, str]:
    obj = _s3().get_object(Bucket=settings.docs_bucket, Key=key)
    return obj["Body"].read(), obj.get("ContentType") or "application/octet-stream"


@lru_cache(maxsize=64)
def _page_texts(key: str) -> tuple[str, ...]:
    from pypdf import PdfReader

    data, _ = fetch(key)
    pages = []
    for page in PdfReader(io.BytesIO(data)).pages:
        try:
            pages.append(_norm(page.extract_text() or ""))
        except Exception:  # one broken page should not break the lookup
            pages.append("")
    return tuple(pages)


def find_page(key: str, passage: str) -> int | None:
    """1-based page whose text contains the passage (or its longest probe)."""
    target = _norm(passage)
    if len(target) < 12:
        return None
    pages = _page_texts(key)
    # Try the whole passage, then shorter probes from its start and end: a
    # passage can straddle a page break or contain text pypdf renders differently.
    probes = [target] + [p for n in (160, 80, 40) if len(target) > n for p in (target[:n], target[-n:])]
    for probe in probes:
        for i, text in enumerate(pages):
            if probe in text:
                return i + 1
    return None


async def locate_pages(citations: list[dict]) -> None:
    """Add ``page`` (1-based or None) to each citation, in place."""

    def work() -> None:
        for c in citations:
            key = object_key(c.get("path"))
            c["page"] = None
            # quoted spans: page of the quote; source references: page the chunk starts on
            text = c.get("cited_text") or c.pop("locate_text", None)
            if not key or not key.lower().endswith(".pdf") or not text:
                continue
            try:
                c["page"] = find_page(key, text)
            except Exception as exc:  # the answer is still useful without a page
                log.warning("page lookup failed for %s: %s", key, exc)

    await asyncio.to_thread(work)
