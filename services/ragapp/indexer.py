"""Streaming indexer: Kafka `docs.chunks` -> dense+sparse embeddings -> Qdrant.

Delivery semantics: offsets are committed only after a batch is upserted, so a
crash re-delivers (at-least-once). Point ids are uuid5(chunk_id), so replays
overwrite instead of duplicating -> effectively-once results in the index.
Messages that cannot be processed go to a dead-letter topic with the error.

Run:  python -m ragapp.indexer
"""

from __future__ import annotations

import asyncio
import json
import logging
import signal
import time

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer, TopicPartition
from prometheus_client import start_http_server
from qdrant_client.http import models as qm

from .config import settings
from .embedder import embed_documents, warmup
from .metrics import CHUNKS_FAILED, CHUNKS_INDEXED, EMBED_BATCH_SECONDS, KAFKA_CONSUMER_LAG
from .store import DENSE, SPARSE, close_client, ensure_collection, get_client, point_id

log = logging.getLogger("ragapp.indexer")
REQUIRED = ("chunk_id", "doc_id", "text")
PAYLOAD_FIELDS = (
    "chunk_id", "doc_id", "chunk_index", "text", "n_words", "title",
    "source", "source_url", "path", "run_id", "content_hash",
)


def validate(msg: dict) -> str | None:
    missing = [k for k in REQUIRED if not msg.get(k)]
    if missing:
        return f"missing fields: {missing}"
    if not isinstance(msg["text"], str) or len(msg["text"].split()) < 3:
        return "text too short"
    return None


def build_points(msgs: list[dict], dense, sparse) -> list[qm.PointStruct]:
    now = int(time.time())
    return [
        qm.PointStruct(
            id=point_id(m["chunk_id"]),
            vector={DENSE: d, SPARSE: s},
            payload={**{k: m.get(k) for k in PAYLOAD_FIELDS}, "indexed_at": now},
        )
        for m, d, s in zip(msgs, dense, sparse)
    ]


async def index_batch(msgs: list[dict]) -> int:
    if not msgs:
        return 0
    with EMBED_BATCH_SECONDS.time():
        dense, sparse = await embed_documents([m["text"] for m in msgs])
        await get_client().upsert(
            collection_name=settings.collection_name,
            points=build_points(msgs, dense, sparse),
            wait=True,
        )
    CHUNKS_INDEXED.inc(len(msgs))
    return len(msgs)


async def send_dlq(producer: AIOKafkaProducer, raw: bytes, key: bytes | None, error: str) -> None:
    CHUNKS_FAILED.inc()
    await producer.send_and_wait(
        settings.kafka_dlq_topic, value=raw, key=key, headers=[("error", error[:1000].encode())]
    )


async def run(stop: asyncio.Event) -> None:
    await ensure_collection()
    await warmup()
    consumer = AIOKafkaConsumer(
        settings.kafka_chunks_topic,
        bootstrap_servers=settings.kafka_bootstrap,
        group_id=settings.kafka_group_id,
        enable_auto_commit=False,
        auto_offset_reset="earliest",
        max_poll_records=settings.batch_size,
    )
    producer = AIOKafkaProducer(bootstrap_servers=settings.kafka_bootstrap, enable_idempotence=True)
    await consumer.start()
    await producer.start()
    log.info("indexer consuming %s from %s", settings.kafka_chunks_topic, settings.kafka_bootstrap)
    total = 0
    try:
        while not stop.is_set():
            records = await consumer.getmany(
                timeout_ms=settings.batch_flush_ms, max_records=settings.batch_size
            )
            if not records:
                continue
            good: list[dict] = []
            for tp, batch in records.items():
                hw = consumer.highwater(tp)
                if hw is not None and batch:
                    KAFKA_CONSUMER_LAG.labels(tp.topic, tp.partition).set(max(hw - batch[-1].offset - 1, 0))
                for rec in batch:
                    try:
                        msg = json.loads(rec.value)
                        err = validate(msg)
                    except (ValueError, TypeError) as exc:
                        msg, err = None, f"invalid json: {exc}"
                    if err:
                        await send_dlq(producer, rec.value, rec.key, err)
                    else:
                        good.append(msg)
            try:
                total += await index_batch(good)
            except Exception:
                # Qdrant/embedding outage: do not commit; back off and let the
                # consumer re-read from the last committed offset.
                log.exception("batch failed; seeking back to last commit")
                for tp in records:
                    committed = await consumer.committed(tp)
                    if committed is None:
                        await consumer.seek_to_beginning(tp)
                    else:
                        consumer.seek(tp, committed)
                await asyncio.sleep(5)
                continue
            await consumer.commit()
            log.info("indexed %d chunks (total=%d)", len(good), total)
    finally:
        await consumer.stop()
        await producer.stop()
        await close_client()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    start_http_server(settings.metrics_port)
    loop = asyncio.new_event_loop()
    stop = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    loop.run_until_complete(run(stop))


if __name__ == "__main__":
    main()
