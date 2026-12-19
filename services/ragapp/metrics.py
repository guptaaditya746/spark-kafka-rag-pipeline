from prometheus_client import Counter, Gauge, Histogram

CHUNKS_INDEXED = Counter("rag_chunks_indexed_total", "Chunks upserted into Qdrant")
CHUNKS_FAILED = Counter("rag_chunks_failed_total", "Chunks sent to the dead-letter topic")
EMBED_BATCH_SECONDS = Histogram(
    "rag_embed_batch_seconds", "Embed + upsert latency per batch",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30),
)
KAFKA_CONSUMER_LAG = Gauge("rag_kafka_consumer_lag", "Highwater - offset", ["topic", "partition"])
SEARCH_LATENCY = Histogram("rag_search_seconds", "Hybrid search latency")
ASK_LATENCY = Histogram(
    "rag_ask_seconds", "End-to-end /ask latency (retrieval + LLM)",
    buckets=(0.5, 1, 2, 5, 10, 20, 40, 80),
)
LLM_TOKENS = Counter("rag_llm_tokens_total", "LLM tokens", ["kind"])
