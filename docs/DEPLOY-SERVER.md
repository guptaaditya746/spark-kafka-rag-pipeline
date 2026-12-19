# Deploying on an existing Docker server

This guide runs the pipeline on an Ubuntu host that already has other Docker
projects. It reuses the MinIO and Langfuse that are already running and adds
only what is missing. It never starts, stops or recreates containers that
belong to other projects.

Everything this project creates has the compose project name
`spark-kafka-rag-pipeline`. That covers containers, volumes and its own network
(`spark-kafka-rag-pipeline_default`). Every command below acts on that project only.

## What is reused and what is created

| Need | Decision | How |
|---|---|---|
| Object storage | **Reuse `minio-lab`** | Airflow, Spark and the API join network `data-platform`; endpoint `http://minio-lab:9000`; dedicated bucket `rag-documents` (created if missing; existing buckets untouched). The API reads originals for citation page numbers and PDF links |
| Answer generation | **Reuse host Ollama** (`llama3.2:1b`) | `LLM_PROVIDER=ollama`; the `api` container reaches it as `host.docker.internal:11434`. No API key, no model download. See [Ollama](#ollama-local-answers) |
| LLM tracing | **Reuse `langfuse-web`** | Joins network `langfuse_network`; host `http://langfuse-web:3000`; off until keys are set |
| PDF parsing | **Optional: existing `grobid`**, default off | Stopped container; see [GROBID](#grobid-optional). Without it, PDFs are parsed with pypdf |
| Kafka | **Create** (`kafka`, KRaft, 1 broker) | No Kafka on the host |
| Qdrant | **Create** (`qdrant`) | No vector DB on the host |
| Spark | **Create** (`spark-master`, `spark-worker`) | Not on the host |
| Airflow | **Create** (`airflow`, plus its own `airflow-db` Postgres) | Metadata DB kept separate so no existing Postgres is touched |
| Indexer, API + UI | **Create** (`indexer`, `api`) | This project's code; the UI is served by `api` at `/ui` (no extra container) |
| Ollama relay | **Create** (`ollama-relay`, profile `ollama-relay`) | Only needed because host Ollama listens on `127.0.0.1`; listens on the Docker bridge IP, never on public interfaces |
| Prometheus/Grafana | Not started | Optional profile `monitoring` adds this project's own pair |

New host ports, all bound to `127.0.0.1` and checked against the ports already in use:

| Port | Service |
|---|---|
| 18080 | Airflow UI |
| 18000 | RAG API and Q&A UI (`/ui`) |
| 18081 | Spark UI |
| 16333 | Qdrant |
| 19094 | Kafka (external listener) |

Nothing is published on public interfaces, so SSH and Tailscale access are unaffected.

## 1. Pre-flight checks (read-only)

```bash
docker network ls --format '{{.Name}}' | grep -E '^(data-platform|langfuse_network)$'
docker inspect minio-lab langfuse-web --format '{{.Name}}: {{range $k,$v := .NetworkSettings.Networks}}{{$k}} {{end}}'
ss -ltn | grep -E ':(18080|18000|18081|16333|19094)\b' || echo "ports free"
free -g
ss -ltn | grep ':11434\b'                 # where Ollama listens
ollama list | grep -E '^llama3.2:1b'
docker network inspect bridge --format '{{(index .IPAM.Config 0).Gateway}}'
```

The first two commands must show both networks, and must show `minio-lab` on
`data-platform` and `langfuse-web` on `langfuse_network`. If a name differs,
put the real name in `.env`.

Without GROBID the stack needs about 6 GB of RAM: Spark worker 3 GB, Airflow,
and the embedding model.

## 2. Configure

```bash
git clone https://github.com/guptaaditya746/spark-kafka-rag-pipeline.git
cd spark-kafka-rag-pipeline
cp .env.example .env
chmod 600 .env
```

In `.env`, comment out block **A** and uncomment block **B**. Then fill in these values:

| Variable | Value |
|---|---|
| `S3_ACCESS_KEY`, `S3_SECRET_KEY` | **Required.** Credentials for `minio-lab`. The key needs permission to create and read/write bucket `rag-documents`. Better: create a dedicated MinIO user limited to that bucket. |
| `AIRFLOW_DB_PASSWORD` | Any new random value. Used only by this project's `airflow-db`. |
| `LLM_PROVIDER` | `ollama` (set in block B): answers from the host's `llama3.2:1b`, no key. See [Ollama](#ollama-local-answers). |
| `ANTHROPIC_API_KEY` | Only with `LLM_PROVIDER=anthropic`. Without it, `/ask` returns retrieved passages only. |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | Optional. Create a project in your Langfuse UI and copy its API keys. |
| `LANGFUSE_PUBLIC_URL` | Optional. Langfuse as your browser reaches it, e.g. `http://localhost:3004` through the SSH tunnel. Used for trace links in the UI. |
| `API_KEY` | Optional. Requires an `x-api-key` header on `/search` and `/ask`. |

`.env` is ignored by git. Keep secrets only there.

With block B, `COMPOSE_FILE` makes plain `docker compose` commands use the
server override `docker-compose.lab.yml`. Check the result:

```bash
docker compose config --services
```

The output must list `kafka kafka-init qdrant indexer spark-master spark-worker
airflow-db storage-init airflow api ollama-relay` and must **not** list `minio` or `grobid`.

If a required value is missing, the command stops with a message naming it.

## 3. Start, check, stop

All of these act only on project `spark-kafka-rag-pipeline`.

**Build and start:**
```bash
docker compose build
docker compose up -d
```

The first build downloads Spark, Airflow and embedding models and takes a while.

**Check:**
```bash
docker compose ps
docker compose logs storage-init          # "created bucket rag-documents" or "exists"
curl -fs http://127.0.0.1:18000/health
curl -fs http://127.0.0.1:18000/llm/status    # Ollama: "reachable": true, "model_available": true
docker compose logs -f indexer api
```

**Load documents and run the pipeline:**
```bash
docker compose run --rm storage-init python /scripts/fetch_arxiv.py --max 50
docker compose exec airflow airflow dags trigger document_pipeline
```

**Stop:**
```bash
docker compose stop     # pause: keeps containers and data
docker compose down     # remove this project's containers and its default network
```

Neither command touches `minio-lab`, `langfuse-web`, their networks or their data;
compose never removes external networks. Data stays in:
- volumes `spark-kafka-rag-pipeline_{kafka-data,qdrant-data,airflow-db}`;
- bucket `rag-documents` in MinIO.

Only `docker compose down -v` deletes those volumes. Do not use
`docker system prune` or `docker volume prune` on a shared host.

**Reach the UIs from your laptop** through SSH. Over Tailscale, use the server's
Tailscale name as `<server>`:
```bash
ssh -N -L 18080:127.0.0.1:18080 -L 18000:127.0.0.1:18000 -L 18081:127.0.0.1:18081 -L 3004:127.0.0.1:3004 <user>@<server>
```

Then open http://localhost:18000/ui to ask questions and inspect citation highlights.
If `API_KEY` is set, open `http://localhost:18000/ui?key=<API_KEY>` once; the browser remembers it.

## Ollama (local answers)

`/ask` can use the Ollama already installed on the host, so no paid API key is needed.
Embeddings for indexing and search stay on this project's own FastEmbed models.
`nomic-embed-text` is not used. No model is downloaded.

**Settings in `.env`** (block B already sets the first two):

| Variable | Default | Purpose |
|---|---|---|
| `LLM_PROVIDER` | `anthropic` | `ollama` for local answers, `anthropic` for Claude, `none` for retrieval only |
| `COMPOSE_PROFILES` | | include `ollama-relay` when Ollama listens on `127.0.0.1` (see below) |
| `OLLAMA_BASE_URL` | `http://host.docker.internal:11434` | Ollama as seen from the `api` container |
| `OLLAMA_MODEL` | `llama3.2:1b` | must already appear in `ollama list` |
| `OLLAMA_CONNECT_TIMEOUT_S` / `OLLAMA_TIMEOUT_S` | `5` / `120` | connect / read timeout; the read timeout covers loading the model and generating on CPU |
| `OLLAMA_NUM_CTX` | `8192` | context window; must fit `k` chunks (about 300 tokens each) plus the prompt |
| `OLLAMA_NUM_PREDICT` | `512` | maximum answer tokens |
| `OLLAMA_TEMPERATURE` / `OLLAMA_KEEP_ALIVE` | `0.1` / `10m` | low randomness; keep the model loaded between questions |

**Networking.** `api` maps `host.docker.internal` to `host-gateway`, the Docker
bridge gateway, usually `172.17.0.1`. Check the `ss -ltn | grep ':11434'` output
from the pre-flight checks:

- **`127.0.0.1:11434`** (the default install): containers cannot reach it. Keep
  `ollama-relay` in `COMPOSE_PROFILES`. The relay (`alpine/socat`) listens on
  `OLLAMA_RELAY_BIND:11434` and forwards to `127.0.0.1:11434`. Set
  `OLLAMA_RELAY_BIND` to the bridge gateway from the pre-flight check if it is
  not `172.17.0.1`.
  - The bridge IP is reachable from the host and its containers only, not from
    the LAN or tailnet. Ollama's own configuration is not changed.
  - Any container on this host can reach Ollama through the relay. Stop the
    relay (`docker compose stop ollama-relay`) when you don't need it.
- **`172.17.0.1:11434`, or another address containers can reach:** remove
  `ollama-relay` from `COMPOSE_PROFILES`, otherwise the relay can't bind the port.
- **Do not** set `OLLAMA_HOST=0.0.0.0` on the host to make this work. That
  exposes Ollama on every interface, including Tailscale.

If `/llm/status` reports `"reachable": false` while the relay is running, a host
firewall is probably dropping container-to-host traffic. With UFW, allow only
container subnets to reach the port:
`sudo ufw allow from 172.16.0.0/12 to any port 11434 proto tcp`.

**Citations with Ollama.** The local model gets the retrieved chunks numbered
`[1]`…`[k]` and is told to answer only from them and to cite them as `[n]`.

- The response sets `citation_mode: "source_references"`. Each citation has
  `type: "source_reference"`, `verified: false`, the chunk it points to, and the
  page where that chunk starts.
- These citations say which retrieved chunk the model claims to have used. They
  are not checked quotes. Claude (`LLM_PROVIDER=anthropic`) returns
  `type: "quoted_span"` citations instead, with the exact highlighted text.
- Numbers outside `1..k` are dropped.
- An answer that cites nothing gets a note marking it unverified. The UI labels
  each citation "source reference" or "exact quote".

**Errors.** `/ask` returns 503 if Ollama is unreachable or times out, and 502
with Ollama's message if, for example, the model isn't installed.

A 1B model is fast on CPU but answers simply and sometimes skips citations.
For better answers, install a larger model yourself and set `OLLAMA_MODEL`.

## GROBID (optional)

The existing `grobid` container (`grobid/grobid:0.9.0-full`) is the same image
and version this project was built against. Its API, `/api/processFulltextDocument`,
is compatible. It is stopped (exit code 143, i.e. stopped with SIGTERM), so it
is not used by default.

To use it, first check it:

```bash
docker inspect grobid --format 'image={{.Config.Image}} restart={{.HostConfig.RestartPolicy.Name}} nets={{range $k,$v := .NetworkSettings.Networks}}{{$k}} {{end}}'
docker start grobid
docker run --rm --network <its network> curlimages/curl -fs http://grobid:8070/api/isalive
```

The last command prints `true` when GROBID is ready (wait about a minute after start).
The full image needs about 4 GB of RAM on top of the stack.

- **If its network is user-defined (not `bridge`):** in `.env`, set the
  GROBID lines from block B (`COMPOSE_FILE` with
  `:docker-compose.grobid-external.yml`, `GROBID_NETWORK`, `GROBID_URL`).
  Then run `docker compose up -d spark-worker`.
- **If its network is `bridge`:** containers cannot reach it by name. Leave
  GROBID off, or attach it to a user-defined network without recreating it:
  `docker network connect data-platform grobid`. Then use
  `GROBID_NETWORK=data-platform`.

If GROBID is unreachable or fails on a file, parsing falls back to pypdf and the
pipeline keeps running.
