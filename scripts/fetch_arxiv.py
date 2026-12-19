#!/usr/bin/env python3
"""Download arXiv papers (PDF + metadata) into the raw zone of the object store.

    python scripts/fetch_arxiv.py --query "cat:cs.CL AND abs:retrieval" --max 500

Writes  raw/arxiv/<id>.pdf   and   meta/arxiv/<batch>.jsonl  (one line per paper,
joined to the PDF by `object_key` in the Spark job). Idempotent: papers already
in the bucket are skipped. Respects arXiv's API etiquette (3s between calls).
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import boto3
import requests
from botocore.exceptions import ClientError

API = "https://export.arxiv.org/api/query"
NS = {"a": "http://www.w3.org/2005/Atom"}
UA = {"User-Agent": "spark-kafka-rag-pipeline/1.0 (document ingestion demo)"}


def s3_client():
    return boto3.client(
        "s3",
        endpoint_url=os.getenv("S3_ENDPOINT") or None,  # unset -> AWS S3
        aws_access_key_id=os.getenv("S3_ACCESS_KEY") or None,  # unset -> default AWS chain
        aws_secret_access_key=os.getenv("S3_SECRET_KEY") or None,
        region_name=os.getenv("AWS_REGION", "us-east-1"),
    )


def search(query: str, start: int, page: int) -> list[dict]:
    r = requests.get(
        API,
        params={"search_query": query, "start": start, "max_results": page,
                "sortBy": "submittedDate", "sortOrder": "descending"},
        headers=UA, timeout=60,
    )
    r.raise_for_status()
    out = []
    for e in ET.fromstring(r.content).findall("a:entry", NS):
        arxiv_id = e.findtext("a:id", "", NS).rsplit("/abs/", 1)[-1]
        pdf = next((l.get("href") for l in e.findall("a:link", NS) if l.get("title") == "pdf"), None)
        if not pdf:
            continue
        out.append({
            "arxiv_id": arxiv_id,
            "title": " ".join(e.findtext("a:title", "", NS).split()),
            "abstract": " ".join(e.findtext("a:summary", "", NS).split()),
            "authors": [a.findtext("a:name", "", NS) for a in e.findall("a:author", NS)],
            "published": e.findtext("a:published", "", NS),
            "pdf_url": pdf,
        })
    return out


def exists(s3, bucket: str, key: str) -> bool:
    try:
        s3.head_object(Bucket=bucket, Key=key)
        return True
    except ClientError:
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--query", default="cat:cs.CL AND abs:retrieval")
    ap.add_argument("--max", type=int, default=100)
    ap.add_argument("--bucket", default=os.getenv("DOCS_BUCKET", "documents"))
    ap.add_argument("--delay", type=float, default=3.0, help="seconds between arXiv requests")
    args = ap.parse_args()

    s3 = s3_client()
    batch = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    meta_lines, fetched, skipped, start, page = [], 0, 0, 0, min(100, args.max)
    while fetched + skipped < args.max:
        papers = search(args.query, start, page)
        time.sleep(args.delay)
        if not papers:
            break
        start += len(papers)
        for p in papers:
            if fetched + skipped >= args.max:
                break
            key = f"raw/arxiv/{p['arxiv_id'].replace('/', '_')}.pdf"
            if exists(s3, args.bucket, key):
                skipped += 1
                continue
            try:
                r = requests.get(p["pdf_url"], headers=UA, timeout=120)
                r.raise_for_status()
            except requests.RequestException as exc:
                print(f"skip {p['arxiv_id']}: {exc}", file=sys.stderr)
                continue
            s3.put_object(Bucket=args.bucket, Key=key, Body=r.content, ContentType="application/pdf")
            meta_lines.append(json.dumps({
                "object_key": key, "source": "arxiv",
                "source_url": f"https://arxiv.org/abs/{p['arxiv_id']}",
                "title": p["title"], "authors": p["authors"],
                "published": p["published"], "abstract": p["abstract"],
            }))
            fetched += 1
            print(f"[{fetched}] {p['arxiv_id']}  {p['title'][:80]}")
            time.sleep(args.delay)
    if meta_lines:
        s3.put_object(Bucket=args.bucket, Key=f"meta/arxiv/{batch}.jsonl",
                      Body=io.BytesIO("\n".join(meta_lines).encode()).getvalue())
    print(f"done: {fetched} downloaded, {skipped} already present")
    return 0


if __name__ == "__main__":
    sys.exit(main())
