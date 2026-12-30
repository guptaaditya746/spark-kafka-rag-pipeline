# Where a successful Spark job can lose work

Consider an input A and an empty ledger. Discovery computes {A} minus {}. Counting one row executes that plan once. If a later action reads a newly committed ledger containing A, the same difference now returns zero rows. Writing zero Kafka messages can succeed. Re-evaluation depends on what the plan reads. A static list captured at planning time need not change.

Run this small dependency-free model from the root with Python 3.

```python
papers, done = {"A"}, set()
def discover():
    return papers - done

assert len(discover()) == 1
done.update(discover())
assert list(discover()) == []
```

In spark_jobs/parse_and_chunk.py the eager local checkpoints cut lineage for parsed rows and chunks. Reconciliation checks successful plus failed documents against discovery. Chunk and text appends, quarantine and enabled publication precede the silver/documents marker. Checkpoint blocks can disappear with the executor. Retry from durable input. A materialized run directory costs extra I/O but can survive that loss.

| Interruption | What to verify before retry |
| --- | --- |
| Before the marker | Count distinct chunk IDs by run. Appends can repeat. Serialize overlapping runs. |
| After publication | Compare the expected key set with indexed IDs and dead letters. A successful producer write says nothing about search readiness. |
| After upsert, before offset commit | The same chunk maps to the same point. A changed splitter can reuse ordinals or leave stale tail points. Rebuild a versioned collection and validate before switching readers. |
| Parsing failed or publishing disabled | Inspect quarantine and manifest before retry. Ordinary discovery skips recorded documents. Reconcile from saved chunks in isolation. |

The producer and consumer have separate commits. The demo collapses both into one loop to illustrate key stability. The real consumer commits offsets after processing. Check services/ragapp/indexer.py and services/ragapp/store.py when changing that order.

For a small corpus I would start with a single parser and a durable work table. Spark distributes uneven PDF work and Kafka lets embedding lag independently. They cost worker memory, retained messages and additional failure boundaries. The Terraform files under infra/terraform describe an optional deployment. No cloud account is needed for the demo.

Test retrieval with known supporting pages, a lexical query and a paraphrase per question. Compare dense, sparse and fused recall at the same k. Inspect phrase matches separately. A sentence may occur on several pages or contradict the proposed answer. The historical page sample tests localization only.
