from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Qdrant
    qdrant_url: str = "http://qdrant:6333"
    qdrant_api_key: str | None = None
    collection_name: str = "documents"

    # Embeddings (fastembed / ONNX, CPU-only)
    embed_model: str = "BAAI/bge-small-en-v1.5"
    sparse_embed_model: str = "Qdrant/bm25"
    embed_dim: int = 384
    embed_threads: int | None = None

    # Kafka
    kafka_bootstrap: str = "kafka:9092"
    kafka_chunks_topic: str = "docs.chunks"
    kafka_dlq_topic: str = "docs.chunks.dlq"
    kafka_group_id: str = "qdrant-indexer"
    batch_size: int = 64
    batch_flush_ms: int = 1000

    # API
    api_key: str = ""
    metrics_port: int = 9108  # indexer exposes Prometheus metrics here

    # LLM (Claude). Without ANTHROPIC_API_KEY, /ask returns retrieval results only.
    llm_model: str = "claude-opus-5-5"
    llm_effort: str = "medium"
    llm_max_tokens: int = 16000
    rag_top_k: int = 8

    @field_validator("embed_threads", "qdrant_api_key", mode="before")
    @classmethod
    def _empty_is_none(cls, v):
        # docker compose passes unset optional vars as "" rather than omitting them
        return None if v == "" else v


settings = Settings()
