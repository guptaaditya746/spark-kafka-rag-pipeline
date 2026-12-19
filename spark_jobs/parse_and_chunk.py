"""Spark batch job: raw documents (S3/MinIO) -> parsed docs + chunks (Parquet) -> Kafka.

Stages
  1. discover   read raw/ with the binaryFile source, content-address each file
                (sha256 -> doc_id) and anti-join against already processed docs,
                so reruns are incremental and duplicate uploads are skipped.
  2. parse      mapInPandas over partitions: GROBID (if configured) or pypdf.
                Failures are quarantined, never dropped silently.
  3. chunk      paragraph/sentence-aware sliding window (docproc.chunking).
  4. persist    silver/chunks + silver/document_text as Parquet (partitioned by
                ingest_date); quarantine/ for parse failures.
  5. publish    chunks -> Kafka topic (key = chunk_id) via Spark's Kafka sink.
                The indexer service consumes this topic and upserts to Qdrant.
     commit     silver/documents is written LAST: it is the "processed" manifest
                that discover() anti-joins against, so a crash before this point
                means a safe retry rather than silently skipped documents.
  6. report     run summary JSON to runs/<run_id>.json (read by Airflow for
                quality gates and the index-freshness check).

Usage:
  spark-submit parse_and_chunk.py --run-id manual__2026-01-01 [--limit 500]
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone

import pandas as pd
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql import types as T

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("parse_and_chunk")

BUCKET = os.getenv("DOCS_BUCKET", "documents")
S3_ENDPOINT = os.getenv("S3_ENDPOINT", "http://minio:9000")
# Leave keys empty on AWS to use the instance role / default credential chain.
S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY") or None
S3_SECRET_KEY = os.getenv("S3_SECRET_KEY") or None
S3_PATH_STYLE = os.getenv("S3_PATH_STYLE", "true").lower() == "true"  # MinIO: true, AWS: false
KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "kafka:9092")
KAFKA_TOPIC = os.getenv("KAFKA_CHUNKS_TOPIC", "docs.chunks")
GROBID_URL = os.getenv("GROBID_URL") or None
CHUNK_MAX_WORDS = int(os.getenv("CHUNK_MAX_WORDS", "220"))
CHUNK_OVERLAP_WORDS = int(os.getenv("CHUNK_OVERLAP_WORDS", "40"))
PIPELINE_VERSION = "1"

PARSED_SCHEMA = T.StructType(
    [
        T.StructField("doc_id", T.StringType()),
        T.StructField("path", T.StringType()),
        T.StructField("title", T.StringType()),
        T.StructField("text", T.StringType()),
        T.StructField("n_pages", T.IntegerType()),
        T.StructField("n_chars", T.IntegerType()),
        T.StructField("parser", T.StringType()),
        T.StructField("error", T.StringType()),
    ]
)

CHUNK_SCHEMA = T.StructType(
    [
        T.StructField("chunk_id", T.StringType()),
        T.StructField("doc_id", T.StringType()),
        T.StructField("chunk_index", T.IntegerType()),
        T.StructField("text", T.StringType()),
        T.StructField("n_words", T.IntegerType()),
        T.StructField("content_hash", T.StringType()),
    ]
)


META_SCHEMA = T.StructType(
    [
        T.StructField("object_key", T.StringType()),
        T.StructField("title", T.StringType()),
        T.StructField("source", T.StringType()),
        T.StructField("source_url", T.StringType()),
        T.StructField("authors", T.ArrayType(T.StringType())),
        T.StructField("published", T.StringType()),
    ]
)


def s3(path: str) -> str:
    return f"s3a://{BUCKET}/{path}"


def build_spark(app_name: str) -> SparkSession:
    builder = (
        SparkSession.builder.appName(app_name)
        .config("spark.hadoop.fs.s3a.endpoint", S3_ENDPOINT)
        .config("spark.hadoop.fs.s3a.path.style.access", str(S3_PATH_STYLE).lower())
        .config("spark.hadoop.fs.s3a.connection.ssl.enabled", str(S3_ENDPOINT.startswith("https")).lower())
        .config("spark.sql.sources.partitionOverwriteMode", "dynamic")
        .config("spark.sql.session.timeZone", "UTC")
    )
    if S3_ACCESS_KEY and S3_SECRET_KEY:
        builder = builder.config("spark.hadoop.fs.s3a.access.key", S3_ACCESS_KEY).config(
            "spark.hadoop.fs.s3a.secret.key", S3_SECRET_KEY
        )
    return builder.getOrCreate()


def path_exists(spark: SparkSession, path: str) -> bool:
    jvm = spark.sparkContext._jvm
    conf = spark.sparkContext._jsc.hadoopConfiguration()
    p = jvm.org.apache.hadoop.fs.Path(path)
    return p.getFileSystem(conf).exists(p)


# ---------------------------------------------------------------- executors ---


def parse_partition(batches):
    """Runs on executors. Imports are local so the driver need not have them."""
    from docproc import parse_document

    for pdf in batches:
        rows = []
        for doc_id, path, content in zip(pdf["doc_id"], pdf["path"], pdf["content"]):
            try:
                doc = parse_document(bytes(content), path, grobid_url=GROBID_URL)
                text = doc.text or ""
                rows.append(
                    (doc_id, path, doc.title, text, doc.n_pages, len(text), doc.parser,
                     None if text else "empty_text")
                )
            except Exception as exc:  # quarantine, do not fail the whole job
                rows.append((doc_id, path, None, None, None, 0, "failed", f"{type(exc).__name__}: {exc}"[:500]))
        yield pd.DataFrame(rows, columns=PARSED_SCHEMA.fieldNames())


def chunk_partition(batches):
    from docproc import chunk_text

    cols = CHUNK_SCHEMA.fieldNames()
    for pdf in batches:
        rows = []
        for doc_id, text in zip(pdf["doc_id"], pdf["text"]):
            for c in chunk_text(doc_id, text, CHUNK_MAX_WORDS, CHUNK_OVERLAP_WORDS):
                rows.append((c.chunk_id, doc_id, c.chunk_index, c.text, c.n_words, c.content_hash))
        yield pd.DataFrame(rows, columns=cols)


# -------------------------------------------------------------------- stages ---


def discover(spark: SparkSession, limit: int | None) -> DataFrame:
    raw = (
        spark.read.format("binaryFile")
        .option("recursiveFileLookup", "true")
        .option("pathGlobFilter", "*.{pdf,PDF,txt,md}")
        .load(s3("raw/"))
        .select(
            F.sha2(F.col("content"), 256).alias("doc_id"),
            F.col("path"),
            F.col("length").alias("size_bytes"),
            F.col("content"),
        )
        .dropDuplicates(["doc_id"])  # same bytes uploaded twice -> one document
    )
    if path_exists(spark, s3("silver/documents")):
        done = spark.read.parquet(s3("silver/documents")).select("doc_id")
        raw = raw.join(done, "doc_id", "left_anti")
    if limit:
        raw = raw.limit(limit)
    return raw


def attach_metadata(spark: SparkSession, docs: DataFrame) -> DataFrame:
    """Join optional sidecar metadata written by the fetcher (meta/*.jsonl)."""
    if not path_exists(spark, s3("meta")):
        return docs.withColumn("source", F.lit(None).cast("string")).withColumn(
            "source_url", F.lit(None).cast("string")
        ).withColumn("authors", F.lit(None).cast("array<string>")).withColumn(
            "published", F.lit(None).cast("string")
        )
    meta = (
        spark.read.schema(META_SCHEMA)
        .option("recursiveFileLookup", "true")
        .json(s3("meta/"))
        .filter(F.col("object_key").isNotNull())
        .select(
            F.col("object_key"),
            F.col("title").alias("meta_title"),
            "source",
            "source_url",
            "authors",
            "published",
        )
        .dropDuplicates(["object_key"])
    )
    docs = docs.withColumn("object_key", F.regexp_extract("path", rf"{BUCKET}/(.*)$", 1))
    return (
        docs.join(meta, "object_key", "left")
        .withColumn("title", F.coalesce("meta_title", "title"))
        .drop("meta_title", "object_key")
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default=datetime.now(timezone.utc).strftime("manual__%Y%m%dT%H%M%S"))
    ap.add_argument("--limit", type=int, default=None, help="process at most N new documents")
    ap.add_argument("--no-publish", action="store_true", help="skip the Kafka publish step")
    args = ap.parse_args(argv)

    spark = build_spark(f"parse_and_chunk[{args.run_id}]")
    ingest_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    started = datetime.now(timezone.utc)

    new_docs = discover(spark, args.limit).cache()
    n_new = new_docs.count()
    log.info("discovered %d new documents", n_new)
    summary: dict = {
        "run_id": args.run_id,
        "started_at": started.isoformat(),
        "ingest_date": ingest_date,
        "new_documents": n_new,
        "pipeline_version": PIPELINE_VERSION,
        "parser": "grobid+pypdf" if GROBID_URL else "pypdf",
    }

    if n_new:
        # Parsing is CPU-heavy and skewed (page counts vary): spread it wide.
        n_parts = max(spark.sparkContext.defaultParallelism * 2, min(n_new, 200))
        parsed = (
            new_docs.select("doc_id", "path", "content")
            .repartition(n_parts)
            .mapInPandas(parse_partition, PARSED_SCHEMA)
            .join(new_docs.select("doc_id", "size_bytes"), "doc_id")
            .withColumn("run_id", F.lit(args.run_id))
            .withColumn("ingest_date", F.lit(ingest_date))
            .withColumn("processed_at", F.current_timestamp())
        )
        # Correctness, not just speed: materialise and cut the lineage here.
        # Otherwise a later action may re-evaluate discover() *after*
        # silver/documents was written, and the anti-join silently drops this
        # run's documents (cache() is best-effort and does not prevent that).
        parsed = attach_metadata(spark, parsed).localCheckpoint(eager=True)

        good = parsed.filter(F.col("error").isNull())
        bad = parsed.filter(F.col("error").isNotNull())

        chunks = (
            good.select("doc_id", "text")
            .mapInPandas(chunk_partition, CHUNK_SCHEMA)
            .join(good.select("doc_id", "title", "source", "source_url", "path"), "doc_id")
            .withColumn("run_id", F.lit(args.run_id))
            .withColumn("ingest_date", F.lit(ingest_date))
            .localCheckpoint(eager=True)
        )

        n_good = good.count()
        n_bad = bad.count()
        if n_good + n_bad != n_new:  # reconciliation: nothing may vanish between stages
            raise RuntimeError(f"reconciliation failed: discovered {n_new}, parsed {n_good} + failed {n_bad}")

        # Writes are ordered so that silver/documents (the "already processed"
        # manifest used by discover()) is committed LAST. A crash before that
        # point re-processes the documents next run; chunk appends and Kafka
        # re-publishes are harmless because Qdrant point ids are deterministic.
        (chunks.write.mode("append").partitionBy("ingest_date").parquet(s3("silver/chunks")))
        (good.select("doc_id", "text", "ingest_date").write.mode("append")
         .partitionBy("ingest_date").parquet(s3("silver/document_text")))
        if n_bad:
            bad.drop("text").write.mode("append").json(s3(f"quarantine/run_id={args.run_id}"))

        stats = chunks.agg(
            F.count("*").alias("chunks"),
            F.avg("n_words").alias("avg_words"),
            F.min("n_words").alias("min_words"),
            F.max("n_words").alias("max_words"),
        ).first()
        summary.update(
            parsed_ok=n_good,
            parse_failed=n_bad,
            chunks=int(stats["chunks"] or 0),
            avg_chunk_words=round(float(stats["avg_words"] or 0), 1),
            min_chunk_words=int(stats["min_words"] or 0),
            max_chunk_words=int(stats["max_words"] or 0),
            parsers=dict(parsed.groupBy("parser").count().rdd.map(tuple).collect()),
        )

        if not args.no_publish and summary["chunks"]:
            (
                chunks.select(
                    F.col("chunk_id").alias("key"),
                    F.to_json(
                        F.struct(
                            "chunk_id", "doc_id", "chunk_index", "text", "n_words",
                            "content_hash", "title", "source", "source_url", "path", "run_id",
                        )
                    ).alias("value"),
                )
                .write.format("kafka")
                .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP)
                .option("kafka.enable.idempotence", "true")
                .option("kafka.compression.type", "zstd")
                .option("topic", KAFKA_TOPIC)
                .save()
            )
            summary["published_topic"] = KAFKA_TOPIC
            log.info("published %d chunks to %s", summary["chunks"], KAFKA_TOPIC)

        # Commit marker: from here on these documents count as processed.
        # Failed parses are recorded too, so a broken PDF is not retried forever
        # (fix the parser, then delete its row to retry).
        parsed.drop("text").write.mode("append").partitionBy("ingest_date").parquet(s3("silver/documents"))
    else:
        summary.update(parsed_ok=0, parse_failed=0, chunks=0)

    summary["finished_at"] = datetime.now(timezone.utc).isoformat()
    summary["duration_s"] = round((datetime.now(timezone.utc) - started).total_seconds(), 1)
    body = json.dumps(summary, indent=2, default=str)
    _write_summary(spark, args.run_id, body)
    log.info("run summary:\n%s", body)
    spark.stop()
    return 0


def _write_summary(spark: SparkSession, run_id: str, body: str) -> None:
    """Write a single small JSON object via the Hadoop FS API (no part-files)."""
    jvm = spark.sparkContext._jvm
    conf = spark.sparkContext._jsc.hadoopConfiguration()
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in run_id)
    p = jvm.org.apache.hadoop.fs.Path(s3(f"runs/{safe}.json"))
    out = p.getFileSystem(conf).create(p, True)
    out.write(bytearray(body.encode()))
    out.close()


if __name__ == "__main__":
    sys.exit(main())
