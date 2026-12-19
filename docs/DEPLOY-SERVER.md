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
| LLM tracing | **Reuse `langfuse-web`** | Joins network `langfuse_network`; host `http://langfuse-web:3000`; off until keys are set |
| PDF parsing | **Optional: existing `grobid`**, default off | Stopped container; see [GROBID](#grobid-optional). Without it, PDFs are parsed with pypdf |
| Kafka | **Create** (`kafka`, KRaft, 1 broker) | No Kafka on the host |
| Qdrant | **Create** (`qdrant`) | No vector DB on the host |
| Spark | **Create** (`spark-master`, `spark-worker`) | Not on the host |
| Airflow | **Create** (`airflow`, plus its own `airflow-db` Postgres) | Metadata DB kept separate so no existing Postgres is touched |
| Indexer, API + UI | **Create** (`indexer`, `api`) | This project's code; the UI is served by `api` at `/ui` (no extra container) |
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
| `ANTHROPIC_API_KEY` | Optional. Without it, `/ask` returns retrieved passages only. |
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
airflow-db storage-init airflow api` and must **not** list `minio` or `grobid`.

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
