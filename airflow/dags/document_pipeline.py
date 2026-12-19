"""Document ingestion pipeline: raw docs -> Spark parse/chunk -> Kafka -> Qdrant.

    has_new_documents ─► parse_and_chunk (Spark) ─► quality_gate ─► wait_for_index ─► report
          (short-circuit)        writes silver/ +       fails on bad      polls Qdrant until
                                 publishes to Kafka     parse/chunk stats  all chunks of this run
                                                                           are searchable
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timedelta

import boto3
import requests
from airflow.providers.apache.spark.operators.spark_submit import SparkSubmitOperator
from airflow.sdk import Asset, dag, task

log = logging.getLogger(__name__)

BUCKET = os.getenv("DOCS_BUCKET", "documents")
QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")
COLLECTION = os.getenv("COLLECTION_NAME", "documents")
MAX_PARSE_FAILURE_RATE = float(os.getenv("MAX_PARSE_FAILURE_RATE", "0.2"))
INDEX_TIMEOUT_S = int(os.getenv("INDEX_TIMEOUT_S", "1800"))
CHUNKS_ASSET = Asset(f"s3://{BUCKET}/silver/chunks")
INDEX_ASSET = Asset(f"qdrant://{COLLECTION}")


def s3_client():
    return boto3.client(
        "s3",
        endpoint_url=os.getenv("S3_ENDPOINT", "http://minio:9000"),
        aws_access_key_id=os.getenv("S3_ACCESS_KEY") or None,  # None -> instance role on AWS
        aws_secret_access_key=os.getenv("S3_SECRET_KEY") or None,
        region_name=os.getenv("AWS_REGION", "us-east-1"),
    )


def safe_run_id(run_id: str) -> str:
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in run_id)


SPARK_ENV_KEYS = ("S3_ENDPOINT", "S3_ACCESS_KEY", "S3_SECRET_KEY", "DOCS_BUCKET", "GROBID_URL",
                  "CHUNK_MAX_WORDS", "CHUNK_OVERLAP_WORDS", "KAFKA_BOOTSTRAP", "KAFKA_CHUNKS_TOPIC",
                  "S3_PATH_STYLE")


@dag(
    dag_id="document_pipeline",
    schedule=os.getenv("DOCUMENT_PIPELINE_SCHEDULE", "@hourly"),
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,  # runs are incremental; never process the same docs twice in parallel
    default_args={"owner": "data-platform", "retries": 2, "retry_delay": timedelta(minutes=2)},
    tags=["rag", "spark", "kafka", "qdrant"],
    doc_md=__doc__,
)
def document_pipeline():
    @task.short_circuit
    def has_new_documents() -> bool:
        resp = s3_client().list_objects_v2(Bucket=BUCKET, Prefix="raw/", MaxKeys=1)
        found = resp.get("KeyCount", 0) > 0
        log.info("raw/ has objects: %s", found)
        return found

    parse_and_chunk = SparkSubmitOperator(
        task_id="parse_and_chunk",
        conn_id="spark_default",
        application="/opt/platform/spark_jobs/parse_and_chunk.py",
        name="parse_and_chunk",
        application_args=["--run-id", "{{ run_id }}"]
        + (["--limit", os.environ["PIPELINE_MAX_DOCS"]] if os.getenv("PIPELINE_MAX_DOCS") else []),
        conf={
            "spark.driver.host": os.getenv("SPARK_DRIVER_HOST", "airflow"),
            "spark.driver.bindAddress": "0.0.0.0",
            "spark.executor.memory": os.getenv("SPARK_EXECUTOR_MEMORY", "2g"),
            "spark.sql.shuffle.partitions": os.getenv("SPARK_SHUFFLE_PARTITIONS", "16"),
            **{f"spark.executorEnv.{k}": os.environ[k] for k in SPARK_ENV_KEYS if os.getenv(k)},
        },
        outlets=[CHUNKS_ASSET],
        execution_timeout=timedelta(hours=2),
    )

    @task
    def quality_gate(run_id: str | None = None) -> dict:
        obj = s3_client().get_object(Bucket=BUCKET, Key=f"runs/{safe_run_id(run_id)}.json")
        summary = json.loads(obj["Body"].read())
        log.info("run summary: %s", json.dumps(summary, indent=2))
        new = summary.get("new_documents", 0)
        if new == 0:
            return summary
        failure_rate = summary.get("parse_failed", 0) / new
        problems = []
        accounted = summary.get("parsed_ok", 0) + summary.get("parse_failed", 0)
        if accounted != new:
            problems.append(f"reconciliation: {new} discovered but {accounted} parsed/failed")
        if failure_rate > MAX_PARSE_FAILURE_RATE:
            problems.append(f"parse failure rate {failure_rate:.0%} > {MAX_PARSE_FAILURE_RATE:.0%}")
        if summary.get("parsed_ok", 0) and not summary.get("chunks"):
            problems.append("documents parsed but produced no chunks")
        if summary.get("chunks") and not 20 <= summary.get("avg_chunk_words", 0) <= 400:
            problems.append(f"avg chunk size {summary.get('avg_chunk_words')} words out of range")
        if problems:
            raise ValueError("quality gate failed: " + "; ".join(problems))
        return summary

    @task(outlets=[INDEX_ASSET], execution_timeout=timedelta(seconds=INDEX_TIMEOUT_S + 60))
    def wait_for_index(summary: dict, run_id: str | None = None) -> dict:
        """Block until every chunk of this run is searchable in Qdrant."""
        expected = summary.get("chunks", 0)
        if not expected:
            return {"expected": 0, "indexed": 0, "seconds": 0}
        body = {"exact": True, "filter": {"must": [{"key": "run_id", "match": {"value": run_id}}]}}
        url = f"{QDRANT_URL}/collections/{COLLECTION}/points/count"
        start = time.monotonic()
        indexed = 0
        while time.monotonic() - start < INDEX_TIMEOUT_S:
            r = requests.post(url, json=body, timeout=10)
            if r.ok:
                indexed = r.json()["result"]["count"]
                log.info("indexed %d / %d chunks", indexed, expected)
                if indexed >= expected:
                    return {"expected": expected, "indexed": indexed, "seconds": round(time.monotonic() - start)}
            time.sleep(10)
        raise TimeoutError(f"only {indexed}/{expected} chunks indexed after {INDEX_TIMEOUT_S}s")

    @task
    def report(summary: dict, index: dict) -> None:
        log.info(
            "run complete: %s new docs, %s chunks, spark %.0fs, index catch-up %ss",
            summary.get("new_documents"), summary.get("chunks"),
            summary.get("duration_s", 0), index.get("seconds"),
        )

    summary = quality_gate()
    has_new_documents() >> parse_and_chunk >> summary
    report(summary, wait_for_index(summary))


document_pipeline()
