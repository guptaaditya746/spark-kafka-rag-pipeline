from typing import Literal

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

    # Answer generation for /ask.
    #   anthropic: Claude with verified quoted-span citations (needs ANTHROPIC_API_KEY;
    #              without it /ask returns retrieval results only)
    #   ollama:    a local model via the Ollama HTTP API; no API key or cost.
    #              Citations are unverified source references ([n] markers).
    #   none:      retrieval only
    llm_provider: Literal["anthropic", "ollama", "none"] = "anthropic"
    rag_top_k: int = 8

    # anthropic
    llm_model: str = "claude-opus-5-5"
    llm_effort: str = "medium"
    llm_max_tokens: int = 16000

    # ollama
    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "llama3.2:1b"
    ollama_connect_timeout_s: float = 5.0
    ollama_timeout_s: float = 120.0  # read timeout: covers model load + generation
    ollama_num_ctx: int = 8192  # Ollama's default context is too small for k chunks
    ollama_num_predict: int = 512  # max answer tokens
    ollama_temperature: float = 0.1
    ollama_keep_alive: str = "10m"  # keep the model loaded between questions

    # Object store holding the original documents (citation page lookup, PDF links)
    s3_endpoint: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_path_style: bool = True
    aws_region: str = "us-east-1"
    docs_bucket: str = "documents"

    # Browser-facing Langfuse URL for trace links (the API itself may reach
    # Langfuse on an internal name such as http://langfuse-web:3000)
    langfuse_public_url: str | None = None

    @field_validator("llm_provider", mode="before")
    @classmethod
    def _provider_default(cls, v):
        return "anthropic" if v in (None, "") else str(v).strip().lower()

    @field_validator("embed_threads", "qdrant_api_key", "s3_endpoint", "s3_access_key",
                     "s3_secret_key", "langfuse_public_url", mode="before")
    @classmethod
    def _empty_is_none(cls, v):
        # docker compose passes unset optional vars as "" rather than omitting them
        return None if v == "" else v


settings = Settings()
