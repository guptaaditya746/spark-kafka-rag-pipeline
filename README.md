# Distributed RAG Pipeline for Scientific Documents

Can a reader trace a generated answer back to the right page after a failed indexing run? This pipeline separates document processing, search and passage verification.

**Try it offline** with Python 3.10+ from the repository root.

```sh
python3 examples/replay.py
python3 -m pytest -q tests/test_replay.py
```

The first command needs only the standard library. Two synthetic papers go through the project chunker. After one interrupted write, replay produces two points and the next scan emits zero writes. The second command requires pytest. [Inspect the failure sequence and recovery options](docs/replay.md).

An end-to-end data platform that turns a pile of documents into knowledge an LLM can use. It lands raw PDFs in object storage. **Apache Airflow** schedules **Apache Spark** to parse and chunk them. **Apache Kafka** streams the chunks to an embedding service, which writes dense and sparse vectors to **Qdrant**. A FastAPI service answers questions with **Claude**, and every answer comes with citations to the exact chunks it used. The same `docker compose` stack runs on a laptop, on a home-lab server or on a single AWS EC2 node (Terraform included).

```mermaid
flowchart LR
    subgraph Ingest
      F["fetch_arxiv.py<br/>(or any uploader)"] -->|PDF + metadata| S3[("S3 / MinIO<br/>raw/ · meta/")]
    end
    subgraph Batch["Batch: Airflow 3 + Spark 4"]
      A["Airflow DAG<br/>document_pipeline"] -->|spark-submit| SP["Spark job<br/>discover → parse → chunk"]
      SP -->|Parquet| SL[("silver/documents<br/>silver/chunks<br/>quarantine/ · runs/")]
    end
    subgraph Stream["Streaming"]
      K[("Kafka<br/>docs.chunks")] --> IX["indexer<br/>fastembed dense + BM25"]
      IX -->|bad msgs| DLQ[("docs.chunks.dlq")]
    end
    S3 --> SP
    SP -->|Kafka sink| K
    IX -->|upsert, uuid5 ids| Q[("Qdrant<br/>hybrid collection")]
    API["RAG API<br/>/search · /ask"] -->|RRF hybrid query| Q
    API -->|documents + citations| C["Claude"]
    API -.->|traces| LF["Langfuse"]
    IX -.->|metrics| P["Prometheus / Grafana"]
    A -->|quality gate +<br/>wait until indexed| Q
```

## What each piece does

| Stage | Technology | Details |
|---|---|---|
| Landing zone | S3 / MinIO | `raw/` holds the documents and `meta/` holds sidecar JSONL metadata (title, authors, URL). Documents are content-addressed: `doc_id = sha256(bytes)`. |
| Orchestration | Airflow 3.4 (TaskFlow + `SparkSubmitOperator`) | Short-circuits when there's nothing to do, then runs Spark. A quality gate fails the run on a high parse-failure rate or abnormal chunk sizes. A freshness check waits until every chunk of the run is searchable. Emits Assets (`s3://…/silver/chunks`, `qdrant://documents`). |
| Batch processing | Spark 4.1 standalone cluster | `binaryFile` reader, then an anti-join against already-processed `doc_id`s, so runs are incremental and idempotent. Parsing and chunking run in `mapInPandas` on executors. PDFs go to GROBID when it's configured (structure-aware) and to pypdf otherwise. Writes Parquet partitioned by `ingest_date`. Failures go to `quarantine/` and are never silently dropped. |
| Transport | Kafka 3.9 (KRaft) | Spark's Kafka sink publishes chunks keyed by `chunk_id`, zstd-compressed. A dead-letter topic receives invalid messages along with the error as a header. |
| Embedding | fastembed (ONNX, CPU) | Dense `BAAI/bge-small-en-v1.5` (384-d) plus sparse BM25. Models are baked into the image, so containers start without internet access. |
| Vector store | Qdrant 1.20 | Named dense and sparse vectors (IDF modifier) and payload indexes on `doc_id`, `source` and `run_id`. Point ids are `uuid5(chunk_id)`, so Kafka replays overwrite instead of duplicating. |
| Serving | FastAPI and the Claude API | `/search` runs hybrid retrieval with server-side Reciprocal Rank Fusion. `/ask` sends each retrieved chunk to Claude as a `document` block with citations enabled, so answers carry verifiable cited spans. Server-side refusal fallback is enabled. With `LLM_PROVIDER=ollama`, a local model answers instead (no API key), with unverified `[n]` source references. |
| Observability | Prometheus, Grafana, Langfuse | Tracks indexing throughput, consumer lag, embed latency, search and ask latency, and LLM tokens. `/ask` produces Langfuse traces with retriever and generation spans. |
| Deployment | Docker Compose and Terraform (AWS) | Infrastructure: an S3 data lake (KMS, versioning, lifecycle), a least-privilege IAM instance role, IMDSv2, access through SSM Session Manager (no SSH and no open ports by default), and an EC2 node bootstrapped by cloud-init. |

## Results from the first end-to-end run

These come from a 4 vCPU / 16 GB sandbox with 1 Spark worker (2 cores) and 1 indexer, using 60 recent arXiv papers on retrieval-augmented generation:

| Metric | Value |
|---|---|
| Documents parsed | 60/60 (0 quarantined) |
| Chunks produced | 3,165 (avg 203 words, min 45, max 260) |
| Spark parse + chunk + Parquet + Kafka publish | **36 s** |
| Re-run with no new documents (incremental) | 8 s; 0 documents reprocessed |
| Incremental run with 4 new documents | 17 s; 217 new chunks indexed |
| Embedding + indexing throughput | ~17 chunks/s on 4 vCPU (CPU-bound) |
| Duplicates after two indexer crashes and Kafka replays | 0 (3,165 chunks → 3,165 points) |

The run also produced three findings that changed the design:

1. **Lone UTF-16 surrogates.** pypdf emits these for some math glyphs. They are not valid UTF-8, so Arrow rejected the whole Spark partition. `clean_text()` now re-pairs valid surrogates and drops lone halves (there's a regression test).
2. **Compression compatibility.** Spark publishes zstd-compressed batches, but aiokafka needs an optional extra to read them. The indexer crashed, and because offsets are committed only after a successful upsert, no data was lost.
3. **Horizontal scaling on a shared host.** Two indexer replicas on 4 vCPUs were *slower* (8 vs 17 chunks/s) because each ONNX runtime takes every core. Scale indexer replicas with cores, and set `EMBED_THREADS = cores / replicas`.
4. **Silent data loss from lineage re-evaluation (caught in the second incremental run).** The job wrote the "processed" manifest (`silver/documents`) first. A later Spark action then re-evaluated the discover step, and its anti-join now excluded the run's own documents. Four documents were marked processed but never chunked, and the run still reported success. The fixes:
   - `localCheckpoint(eager=True)` cuts the lineage, because `cache()` is only an optimisation.
   - The manifest is now written **last**, as a commit marker.
   - The job and the Airflow quality gate both check that discovered = parsed + failed.

   After the fix the same 4 documents produced 217 chunks, and Qdrant grew from exactly 3,165 to 3,382 points.

## Quick start (local)

```bash
cp .env.example .env              # set S3_SECRET_KEY; ANTHROPIC_API_KEY to enable /ask answers
docker compose build
docker compose up -d
```

Then load some data and run the pipeline:

```bash
pip install boto3 requests
make fetch N=100 Q='abs:"retrieval-augmented generation"'   # PDFs -> MinIO raw/
make trigger                                                # or wait for the hourly schedule
make search Q="how do rerankers improve medical QA?"
make ask Q="what failure modes of RAG do these papers report?"
```

| UI | URL |
|---|---|
| Airflow | http://localhost:18080 |
| Spark master | http://localhost:18081 |
| **Q&A UI with citation highlights** | http://localhost:18000/ui |
| RAG API docs | http://localhost:18000/docs |
| Qdrant dashboard | http://localhost:16333/dashboard |
| MinIO console | http://localhost:19101 |
| Grafana (profile `monitoring`) | http://localhost:13000 |
| Kafka UI (profile `ui`) | http://localhost:18082 |

Without `ANTHROPIC_API_KEY`, `/ask` still runs retrieval and returns the context it would have sent.

## Citation highlights

`/ask` returns more than a list of sources. For every claim it returns the exact supporting passage and the page it sits on in the original file. The UI at `/ui` shows this: click a citation number to see the cited passage highlighted inside its chunk, with a link that opens the original PDF at that page.

![Citation highlights in the UI](docs/img/ui-citations.png)

*Screenshot of the UI against the live sandbox stack. The answer text is a simulated model reply, because the sandbox had no API key; retrieval, highlight spans, page numbers and PDF links are real.*

How it works, using only services already in the stack:

1. **Exact spans.** Each chunk goes to Claude as a `document` block with citations enabled. Claude returns `cited_text` plus character offsets into that chunk. The API checks that the offsets reproduce the cited text, and falls back to searching for it when they don't. It then returns `excerpt: {before, highlight, after}`.
2. **Answer positions.** Each citation gets a number `n` and a `position` in the answer, the point where its marker goes. `segments` gives the answer already split at those points.
3. **Page numbers.** Chunks don't store page numbers. The original file is still in MinIO/S3, so the API extracts each page's text once per document and caches it (documents are content-addressed, so the cache never goes stale). It then looks for the cited passage, comparing letters and digits only, so line breaks and hyphenation don't matter. On 40 sentences sampled at random from indexed chunks, it found the page for 39.
4. **Original files.** `GET /documents/{doc_id}/file` streams the PDF from the object store, so the browser never needs direct MinIO access. `#page=N` opens it at the cited page in browsers that support it (Chrome, Firefox, Edge).
5. **Tracing.** When Langfuse is configured, the answer includes a link to its trace. Set `LANGFUSE_PUBLIC_URL` to the Langfuse address as your browser reaches it.

With `LLM_PROVIDER=ollama`, a small local model can't produce verified spans. Its `[n]` markers become `type: "source_reference"` citations (`verified: false`, no `excerpt`), pointing to the retrieved chunk and the page it starts on. The response then sets `citation_mode: "source_references"` rather than `"quoted_spans"`, and the UI labels each citation accordingly. See [docs/DEPLOY-SERVER.md](docs/DEPLOY-SERVER.md#ollama-local-answers).

Citation fields in the `/ask` response: `type`, `verified`, `n`, `position`, `ref` (index into `contexts`), `cited_text`, `start_char`, `end_char`, `excerpt`, `page`, `doc_id`, `chunk_id`, `title`, `source_url`.

## Reusing existing infrastructure (home-lab server)

If MinIO and Langfuse already run on the host in other compose projects, don't start duplicates. `docker-compose.lab.yml` joins their Docker networks instead, and `docker-compose.grobid-external.yml` optionally does the same for an existing GROBID. Block B of `.env.example` enables both through `COMPOSE_FILE`, so plain `docker compose up -d` picks them up.

[docs/DEPLOY-SERVER.md](docs/DEPLOY-SERVER.md) is the step-by-step guide. It lists which services are reused and which are created, and has the start, check and stop commands, which affect only this project.

## Deploying to AWS

```bash
cd infra/terraform
terraform init
terraform apply -var 'repo_url=https://github.com/<you>/spark-kafka-rag-pipeline.git'
```

This creates the bucket, IAM role and instance. To use `/ask`, first store the LLM key in SSM Parameter Store and pass its name as `anthropic_api_key_ssm_param`. The instance clones the repo, so the repo must be public, or you need to change `user_data` to authenticate. To reach the UIs, run the `api_port_forward` / `airflow_port_forward` commands from `terraform output`.

**Path to managed services:** each container maps to a managed AWS service without code changes to the pipeline logic. Kafka → MSK Serverless, Spark → EMR Serverless (same job file, `s3a://` paths), Airflow → MWAA (same DAG), Qdrant → Qdrant Cloud or a self-managed cluster on EKS. The single-node layout is the cost-conscious starting point.

## Repository layout

```
src/docproc/              pure-Python parsing (GROBID/pypdf) + chunking; runs inside Spark executors
spark_jobs/               parse_and_chunk.py — the Spark batch job
airflow/dags/             document_pipeline.py — Airflow 3 DAG
services/ragapp/          indexer (Kafka→Qdrant), API (/search, /ask, /documents) and the /ui page (static/)
scripts/                  arXiv fetcher, storage init
docker/                   images: spark (also the Airflow driver base), airflow, app
monitoring/               Prometheus scrape config, Grafana dashboard
infra/terraform/          AWS: S3, IAM, EC2 (SSM), cloud-init bootstrap
tests/                    unit tests + Qdrant integration test
```

## Configuration knobs worth experimenting with

| Variable | Default | Effect |
|---|---|---|
| `CHUNK_MAX_WORDS` / `CHUNK_OVERLAP_WORDS` | 220 / 40 | chunk granularity vs. context completeness |
| `GROBID_URL` | unset | structure-aware PDF parsing (section headings, abstract) |
| `EMBED_MODEL` / `EMBED_DIM` | bge-small / 384 | e.g. `BAAI/bge-base-en-v1.5` / 768. The model is baked into the image: rebuild with `--build-arg EMBED_MODEL=…`, and use a new `COLLECTION_NAME` because the vector size changes |
| `mode` field of `/search` | `hybrid` | `dense`, `sparse` or `hybrid`, for A/B retrieval comparisons |
| `SPARK_WORKERS`, `SPARK_WORKER_CORES` | 1, 2 | batch scale-out |
| `INDEXER_REPLICAS`, `EMBED_THREADS` | 1, all cores | streaming scale-out (≤ topic partitions = 6) |
| `LLM_MODEL`, `LLM_EFFORT` | `claude-opus-5-5`, `medium` | answer quality vs. latency and cost |

## Research notes

Two reading lists of recent open-source techniques relevant to this pipeline, each with code links and a suggested experiment:

- [AI Engineering Radar: verification and reconciliation (20 Dec 2026)](docs/research/ai-engineering-radar-2026-12-20.md): source-span alignment for citations, verifier testing, entity reconciliation, executable evaluation worlds and statistically valid human audits.
- [AI Engineering Radar: semantic query processing (20 Dec 2026)](docs/research/ai-engineering-radar-2026-12-20-semantic-query.md): probabilistic semantic SQL, semantic materialized views, agent-guided plan search, semantic cardinality benchmarks, evidence-backed verification and synthetic causal evaluation.

## Credits

This project combines and extends two MIT-licensed repositories (see [NOTICE.md](NOTICE.md)):

- [Goodnight77/Realtime-search-kafka-Qdrant](https://github.com/Goodnight77/Realtime-search-kafka-Qdrant): the streaming embedding and hybrid search core
- [hoangsonww/End-to-End-Data-Pipeline](https://github.com/hoangsonww/End-to-End-Data-Pipeline): the Spark, Airflow and Terraform scaffolding
