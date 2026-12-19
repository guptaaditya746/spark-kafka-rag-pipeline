# One image, two processes: `python -m ragapp.indexer` and `uvicorn ragapp.api:app`.
FROM python:3.11-slim-bookworm

COPY docker/certs/ /usr/local/share/ca-certificates/extra/
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
 && update-ca-certificates && rm -rf /var/lib/apt/lists/*
ENV PIP_CERT=/etc/ssl/certs/ca-certificates.crt \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONUNBUFFERED=1 \
    FASTEMBED_CACHE_PATH=/opt/models \
    HF_HUB_DISABLE_TELEMETRY=1

WORKDIR /app
COPY services/requirements.txt .
RUN pip install -r requirements.txt

# Bake embedding models into the image: no model download at container start,
# and the containers can run without internet access.
ARG EMBED_MODEL=BAAI/bge-small-en-v1.5
ARG SPARSE_EMBED_MODEL=Qdrant/bm25
RUN python -c "from fastembed import TextEmbedding, SparseTextEmbedding; \
TextEmbedding('${EMBED_MODEL}'); SparseTextEmbedding('${SPARSE_EMBED_MODEL}')"
ENV HF_HUB_OFFLINE=1

COPY services/ragapp ./ragapp
RUN useradd -m -u 1000 app && chown -R app /opt/models
USER app
EXPOSE 8000 9108
CMD ["uvicorn", "ragapp.api:app", "--host", "0.0.0.0", "--port", "8000"]
