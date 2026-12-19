.PHONY: up down build test fetch trigger ask search logs ps

COMPOSE ?= docker compose
N ?= 50
Q ?= abs:"retrieval-augmented generation"
S3_ENDPOINT_HOST ?= http://localhost:19100

up:            ## start the stack
	$(COMPOSE) up -d
build:         ## build all images
	$(COMPOSE) build
down:          ## stop (keeps volumes)
	$(COMPOSE) down
ps:
	$(COMPOSE) ps
logs:          ## follow indexer + api logs
	$(COMPOSE) logs -f indexer api

test:          ## unit tests (+ integration tests if QDRANT_URL is set)
	PYTHONPATH=src:services python -m pytest -q

fetch:         ## download N arXiv papers into the raw zone: make fetch N=200 Q='abs:"vector database"'
	S3_ENDPOINT=$(S3_ENDPOINT_HOST) python scripts/fetch_arxiv.py --max $(N) --query '$(Q)'

trigger:       ## run the Airflow DAG now
	$(COMPOSE) exec airflow airflow dags trigger document_pipeline

search:        ## make search Q="how do rerankers help?"
	curl -s -XPOST localhost:18000/search -H 'content-type: application/json' -d '{"query": "$(Q)", "k": 5}' | python3 -m json.tool

ask:           ## make ask Q="what is hybrid retrieval?"
	curl -s -XPOST localhost:18000/ask -H 'content-type: application/json' -d '{"question": "$(Q)"}' | python3 -m json.tool
