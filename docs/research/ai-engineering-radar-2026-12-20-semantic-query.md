# AI Engineering Implementation Radar

**Research date:** 2026-12-20 (Europe/Berlin)  
**Research window:** 2026-11-21–2026-12-20 primary; expanded to 2026-09-21–2026-12-20 and the preceding 12 months; foundational exceptions explicitly noted.  
**Previous report considered:** None supplied or accessible in this conversation. This is the baseline edition.  
**Areas investigated:** semantic query execution, optimization and caching; uncertainty-aware data engineering; entity resolution and schema contracts; evidence-producing and executable evaluation; synthetic-world and causal evaluation; benchmark engineering.

## Executive technical summary

The most useful emerging architectural change is the separation of **semantic inference from mechanically checkable execution**. In data engineering, a natural-language predicate is becoming a persistent, costed, sometimes probabilistic database primitive. In evaluation, a verdict is becoming a versioned program or evidence artifact, rather than a single generated score. These two developments can reinforce each other: semantic data processing produces candidate facts, while independently defined obligations test the facts and resulting artifacts.

Four discoveries fall in the primary window: DecideSQL (December 1), SemMV (December 3), RAPTOR (December 16) and Agent-as-a-Verifier (November 25). The strongest immediately reusable ideas are a decision cache with explicit missingness, a two-sided selective verification algorithm, and a verifier that can itself be evaluated against multiple valid and invalid outcomes. CausalVerify is a particularly valuable warning that executable code is not equivalent to correct analysis.

**Priority:** Start with DecideSQL and SemMV for semantic pipelines; CausalVerify and VerifierBench for evaluation design; General Verifier for evidence-bearing contracts. Use RAPTOR only after establishing a trustworthy quality objective and holdout set. SemBench and SemCEB provide the measurement infrastructure needed to avoid optimizing against misleading proxies.

### Research and verification boundary

This is a targeted public-web and GitHub source inspection, not an exhaustive census of every venue or hosting platform. I searched for fresh papers, primary artifacts, related benchmarks, and integration APIs, then opened individual implementation files when available. Eight discoveries were selected rather than padding to fifteen. No experiments were executed, packages installed, or repositories modified. No independent reproduction is claimed. Some GitHub directory and API tree requests failed; direct file URLs often succeeded. Source links are mostly mutable `main` links because commit IDs were not reliably exposed; record the exact revision locally before reproducing. Last meaningful commit dates, full maintenance histories, test coverage, and licenses not established below are **UNVERIFIED**. Paper dates are not assumed to be software release dates. The code inspected is a snapshot, not an audit of every dependency or an assurance of production readiness.

Labels: **CODE-VERIFIED** = behavior visible in inspected source; **DOCUMENTED** = official documentation; **PAPER-REPORTED** = research authors' findings; **INDEPENDENTLY REPRODUCED** = independently established (none claimed here); **INFERRED** = my technical interpretation/proposal; **UNVERIFIED** = insufficient evidence. Code verification is scoped to the named functions, not the whole system. All pseudocode below is original illustrative pseudocode, not copied project source or a runnable experiment.

## Discovery index

| ID | Technique | Project or paper | Implementation status | Novelty | Reusability | Links |
|---|---|---|---|---|---|---|
| DE-001 | Probabilistic semantic SQL | DecideSQL | Core engine inspected; early package | High | High | [Code](https://github.com/IBM-Labs/decide-sql) · [Paper](https://arxiv.org/abs/2612.00962) |
| DE-002 | Semantic materialized views | SemMV | Scan and maintenance scoring inspected; research prototype | High | High pattern / license unresolved | [Code](https://github.com/alkane7/SemMV) · [Paper](https://arxiv.org/abs/2612.05260) |
| DE-003 | Agent-guided query-plan search | RAPTOR | Agent entry and benchmark runner inspected; prototype | High | Medium–high | [Code](https://github.com/mitdbg/RAPTOR) · [Paper](https://arxiv.org/abs/2612.26961) |
| DE-004 | Semantic cardinality estimation benchmark | SemCEB | Runner and extension template inspected | Medium–high | High | [Code](https://github.com/utndatasystems/SemCEB) · [Paper](https://arxiv.org/abs/2606.23081) |
| DE-005 | Cross-engine semantic query evaluation | SemBench | Orchestrator inspected; 2026 venue / 2025 preprint | Medium | High | [Code](https://github.com/SemBench/SemBench) · [Paper](https://arxiv.org/abs/2511.01716) |
| EV-001 | Claim–obligation–certificate verification | General Verifier | Offline entry and CLI inspected; kernel not inspected | High | High pattern | [Code](https://github.com/sunyxedu/General-Verifier) · [Paper](https://arxiv.org/abs/2611.34132) |
| EV-002 | Evaluation of generated executable verifiers | VerifierBench / Gavel | Reproduction and metrics code inspected; generator internals not inspected | High | High | [Code](https://github.com/DwanZhang-AI/verifier-suite) · [Project](https://verifierbench.github.io/) |
| EV-003 | Synthetic causal twins and staged evaluation | CausalVerify | Scorer and reproduction driver inspected | High | High | [Code](https://github.com/causalverify/causalverify) · [Paper ID from release](https://arxiv.org/abs/2609.07944) |

Novelty/reusability are qualitative research judgments, not empirical scores. High novelty means an especially useful combination or extension of existing techniques; it does not assert historical priority. High reusability can refer to an architectural pattern even where direct code reuse is restricted.

## Detailed implementation discoveries

### DE-001 — DecideSQL: probabilistic semantic decisions inside DuckDB

**Category:** uncertainty-aware data engineering, semantic query execution  
**Project:** DecideSQL / IBM-Labs  
**Organization or authors:** Oktie Hassanzadeh, Long Vu, Dharmashankar Subramanian  
**Publication or release date:** 2026-12-01 preprint  
**Last meaningful update:** UNVERIFIED; source snapshot exposes package version 0.1.0  
**Implementation maturity:** early research package  
**License:** Apache-2.0  
**Verification status:** CODE-VERIFIED (engine and public export), DOCUMENTED, PAPER-REPORTED.

#### Problem being solved

A Boolean semantic filter conceals the underlying uncertainty and makes repeated inference expensive. An analyst querying the expected number of customer complaints concerning a specific risk needs both a reproducible decision record and a reference against which the probability is calibrated.

#### Technical innovation

The combination of probability-returning classifiers, vectorized SQL functions, stored decisions, and calibration permits relational aggregation over uncertain facts. The innovation is not probability theory itself, but bringing model decisions into the query layer as reusable, measurable data.

#### Implementation references

| Resource | Direct link | What to inspect |
|---|---|---|
| Repository | [IBM-Labs/decide-sql](https://github.com/IBM-Labs/decide-sql) | Setup, models, license |
| Paper | [arXiv 2612.00962](https://arxiv.org/abs/2612.00962) | Probabilistic semantics, label planning |
| Core | [engine.py](https://github.com/IBM-Labs/decide-sql/blob/main/src/decide_sql/engine.py) | `DecideSQL`, `_fetch`, `prob`, `_udf` |
| API | [__init__.py](https://github.com/IBM-Labs/decide-sql/blob/main/src/decide_sql/__init__.py) | Public exports |
| Example / recorded benchmark | [Repository documentation](https://github.com/IBM-Labs/decide-sql#readme) | Python/SQL and offline datasets |
| Companion study | [Do Semantic Query Engines Need LLMs?](https://arxiv.org/abs/2612.00949) | Decision models versus LLMs |

#### How the implementation works

CODE-VERIFIED: `DecideSQL` attaches the source database read-only and registers `decide` and `decide_raw` as Arrow UDFs. Aggregate macros propagate missing inputs rather than silently treating them as false. `_fetch` hashes texts and looks up decisions by domain/decider/question; it batches deduplicated cache misses to a live backend under a lock, persists the returned probabilities, and uses NaN for absent values. `prob` applies a calibration map and optionally routes scores in a configured interval to a second backend, retaining the primary result when the secondary result is unavailable. Probe mode records needed keys without inference, using a constant placeholder. `_udf` is the vectorized boundary. External-access configuration can be locked down. Documentation describes SQL probability aggregates and a labeling planner; the latter was not traced to its implementation.

```mermaid
flowchart LR
    A[SQL + text predicate] --> B[Arrow UDF]
    B --> C{Stored decision?}
    C -->|yes| D[Probability]
    C -->|no| E[Decision model]
    E --> F[Decision store]
    F --> D
    D --> G[Calibration and optional cascade]
    G --> H[SQL aggregation]
```

#### Code-level implementation pattern

Original illustrative pseudocode based on `engine.py::_fetch` and `prob`:

```python
key = (model_revision, predicate_version, hash_text(text))
p = cache.get(key)
if p is MISSING:
    p = backend.classify(text, predicate)
    cache.put(key, p)
if p is None:
    return UNKNOWN
p = calibrate(p, reference_id)
return stronger_check(text, predicate) if low <= p <= high else p
```

Model and predicate versioning in this example is a proposed hardening, not a claim about the exact upstream key schema.

#### What I should inspect first

1. [Public API](https://github.com/IBM-Labs/decide-sql/blob/main/src/decide_sql/__init__.py).
2. [Engine](https://github.com/IBM-Labs/decide-sql/blob/main/src/decide_sql/engine.py): constructor, `set_decider`, `_fetch`, `prob`, `_udf`.
3. [Examples and datasets](https://github.com/IBM-Labs/decide-sql#readme): compare recorded versus live paths.
4. [Paper](https://arxiv.org/abs/2612.00962): safe-plan and independence assumptions. Test source could not be opened; add missingness, repeated-event and threshold tests yourself.

#### Evidence and limitations

PAPER-REPORTED: cached benchmark queries run in tens of milliseconds on a laptop. This measures stored-decision execution, not live inference speed. Calibration is relative to the chosen reference. Independence assumptions can break for duplicate complaints, correlated claims, or several predicates derived from the same document. Probe results can fail to predict inference-dependent branches in arbitrary SQL; the paper's exact prediction claim concerns its benchmark probability-carrying queries. Non-generative decision models are still learned evaluators; an LLM is optional, not mandatory. Integration effort low–medium for a small prototype, higher for data governance, model monitoring and correlated uncertainty. Maintenance longevity unverified.

#### How I could reuse this

Store atomic evidence decisions with source IDs and calibration versions. In an enterprise pipeline, expose expected counts and uncertain records to analysts; in RAG, use decision scores to prioritize evidence review without equating scores with truth. Reuse the SQL engine where appropriate, or reproduce its design around your own backend. **PoC:** classify 200 manually labeled ticket snippets, calibrate on a separate split, compare hard counts versus probabilistic expected counts on the test split, and measure Brier score, calibration error, live call counts and count error. Add duplicated snippets to test the independence assumption.

### DE-002 — SemMV: incremental semantic materialized views

**Category:** AI-native data engineering, selective inference, cache maintenance  
**Project:** SemMV, built on Palimpzest  
**Organization or authors:** Wanting Li, Hengze Lu, Zixin Wei, Shanghao Liu, Yongjun He, Wenqi Jiang  
**Publication or release date:** 2026-12-03 preprint  
**Last meaningful update:** UNVERIFIED  
**Implementation maturity:** research prototype / modified Palimpzest engine  
**License:** upstream Palimpzest MIT; SemMV-specific permission UNVERIFIED (repository explicitly limits that MIT license to Palimpzest)  
**Verification status:** CODE-VERIFIED (two-sided scan, maintenance value), DOCUMENTED (other components), PAPER-REPORTED.

#### Problem being solved

Repeated queries over changing data rerun expensive semantic filters even where an earlier query logically constrains the new one. Exact prompt caching cannot exploit semantic containment between different predicates.

#### Technical innovation

Materialized semantic decisions can partially answer related predicates; unresolved rows receive selective inference. A workload-dependent policy decides whether maintaining the stored decisions is economical. This turns semantic caching into a database maintenance problem.

#### Implementation references

| Resource | Direct link | What to inspect |
|---|---|---|
| Repository | [SemMV](https://github.com/alkane7/SemMV) | Environment and license boundary |
| Paper | [arXiv 2612.05260](https://arxiv.org/abs/2612.05260) | Relation validation and evaluation |
| Source map | [src/README.md](https://github.com/alkane7/SemMV/blob/main/src/README.md) | Rewriter, storage, validation paths |
| Algorithm | [reuse/two_sided.py](https://github.com/alkane7/SemMV/blob/main/src/palimpzest/semmv/reuse/two_sided.py) | `TwoSidedConfig`, `TwoSidedResult`, `two_sided_pipelined`, `side_rate` |
| Maintenance | [mv/maintenance_value.py](https://github.com/alkane7/SemMV/blob/main/src/palimpzest/semmv/mv/maintenance_value.py) | `calculate_maintenance_value_score` |

#### How the implementation works

DOCUMENTED: match a candidate view to a source, filter candidates by embeddings, classify predicate relationships with an LLM and check generated counterexamples. Rewrite the query to read the view for known rows and evaluate the residual. A stored subset's accepted rows imply acceptance by the superset query; rejecting rows in the superset implies rejection for its subset, provided the relation and stored decisions are correct.

CODE-VERIFIED: `two_sided_pipelined` consumes ranked scores, a row-level Boolean callback and configuration. It orders rows stably, probes evenly spaced ranks, estimates a split and scans outward in both directions. Each side accumulates its own observed errors and derives estimated precision and recall. A closed side stops starting calls but retains completed in-flight calls. `TwoSidedResult` distinguishes judged rows from accepted but unjudged rows, and stores call/check telemetry. Config validation rejects invalid targets and concurrency. The callback must be thread-safe; exceptions from future results can propagate. `side_rate` can use a posterior-mean window to reduce its bound, so do not equate its stopping estimate with a distribution-free certificate.

CODE-VERIFIED: `calculate_maintenance_value_score` consumes historical update/reuse counts and unit-cost samples, predicts future volume using exponential age weights, and subtracts expected maintenance expense from expected reuse savings. It validates aligned windows, positive half-life, and finite nonnegative inputs. No history yields zero value.

#### Code-level implementation pattern

Original pseudocode inspired by `two_sided_pipelined` and `calculate_maintenance_value_score`:

```python
known, residual = apply_validated_view_relation(query, view)
ranked = rerank(residual, query)
split = estimate_positive_fraction_from_probes(ranked)
while uncertainty_budget_not_met():
    row = next_unchecked_near_boundary(ranked, split)
    observations.add(row, expensive_check(row, query))
return known.union(accepted_rows(observations, ranked))
# independent background decision
refresh_value = predicted_reuses * saving - predicted_updates * refresh_cost
```

#### What I should inspect first

1. [Source map](https://github.com/alkane7/SemMV/blob/main/src/README.md): data contracts, `MaterializedViewPipeline`, versioning and optimizer hooks (paths documented, not all inspected).
2. [Two-sided scan](https://github.com/alkane7/SemMV/blob/main/src/palimpzest/semmv/reuse/two_sided.py): trace split, errors, concurrency and result types.
3. [Maintenance score](https://github.com/alkane7/SemMV/blob/main/src/palimpzest/semmv/mv/maintenance_value.py).
4. [Paper](https://arxiv.org/abs/2612.05260): validate relation-based rewrites and end-to-end workloads. No test suite independently verified.

#### Evidence and limitations

PAPER-REPORTED: against fresh execution, 57% fewer LLM calls and 40% lower average latency, with precision and recall against reference labels within 1% of baseline. These are author experiments, not independent reproduction. Repository documents a four-H100 experiment environment, a local reranker and a 70B LLM endpoint. Incorrect semantic relations can introduce systematic false results; synthetic counterexamples cannot prove logical entailment. Changes to predicate interpretation or model version also require invalidation. The modified package shares the Palimpzest namespace; avoid mixing environments. High engineering value, medium–high adoption effort; direct code redistribution or incorporation should wait for license clarification.

#### How I could reuse this

Implement versioned semantic decision views for claims, product classifications or data-contract violations; store judged and inferred rows separately. In a research assistant, share evidence assessments across related questions only when a validated containment relation exists. **PoC:** use 1,000 labeled support tickets, five nested or overlapping predicates and an update stream; compare exact-cache-only, full scan and partial reuse for call count, precision/recall, staleness and cost. Deliberately include a false containment relation to test fallback.

### DE-003 — RAPTOR: agent-driven optimization of semantic query plans

**Category:** agentic data engineering, cost-based query optimization  
**Project:** RAPTOR (mitdbg)  
**Organization or authors:** Joy Ren, Matthew Russo, Michael Cafarella, Tim Kraska, Samuel Madden  
**Publication or release date:** 2026-12-16 preprint; paper lists 2027 PVLDB reference format, not a completed 2027 event  
**Last meaningful update:** UNVERIFIED  
**Implementation maturity:** research prototype  
**License:** code UNVERIFIED; paper license is not code permission  
**Verification status:** CODE-VERIFIED (agent entry, run configuration, failure handling), PAPER-REPORTED.

#### Problem being solved

Semantic pipelines have a large physical-plan space: model choice, filter ordering, batching, retrieval and decomposition all interact. Enumerating rewrites individually can incur enormous inference cost.

#### Technical innovation

Use an LLM agent to propose multi-operation plan changes based on measured behavior and dataset characteristics rather than hard-coding the complete search strategy. An empirical feedback loop enables search over broader transformations.

#### Implementation references

| Resource | Direct link | What to inspect |
|---|---|---|
| Repository | [mitdbg/RAPTOR](https://github.com/mitdbg/RAPTOR) | Reproduction entry, benchmark contract |
| Paper | [arXiv 2612.26961](https://arxiv.org/abs/2612.26961) | Search method, comparison with MOAR |
| Core | [raptor/core_agent.py](https://github.com/mitdbg/RAPTOR/blob/main/raptor/core_agent.py) | `RAPTOR`, `RAPTOR.run`, `_resolve_subset`, cost accounting |
| Benchmark | [benchmarks/run_opt.py](https://github.com/mitdbg/RAPTOR/blob/main/benchmarks/run_opt.py) | Search settings, routing, sampling, final evaluation |

#### How the implementation works

CODE-VERIFIED: `RAPTOR.run` accepts a task, candidate plans, plan/operator result stores and either a subset path or sampler. The subset is resolved or built, and optional `OracleLabel` changes the search reference. It delegates to a bounded search loop and persists unfinished work before propagating fatal exceptions. The system briefing instructs the agent to inspect schema and data distributions, write plans, and use observed quality, latency and cost to choose transformations. The benchmark entry sets a 40-step search budget, optional repeated executions for lower variance and five final evaluations on full data (when enabled). Search observations and cumulative cost are recorded in the trajectory. The exact tool sandbox and complete search selection rules were not fully audited.

#### Code-level implementation pattern

Original illustrative pseudocode based on `RAPTOR.run` and `benchmarks/run_opt.py`:

```python
frontier = []
for step in range(max_steps):
    candidate = planner.propose(schema, sample_stats, frontier, trace)
    result = execute_restricted_plan(candidate, optimization_split)
    frontier = pareto_update(frontier, candidate, result)
    trace.record(candidate, result)
    if budget_exhausted(trace):
        break
return evaluate_on_hidden_holdout(select(frontier))
```

The hidden holdout and restricted plan executor are proposed production safeguards.

#### What I should inspect first

1. [Benchmark entry](https://github.com/mitdbg/RAPTOR/blob/main/benchmarks/run_opt.py): inputs, evaluation configuration and imported interfaces.
2. [Agent](https://github.com/mitdbg/RAPTOR/blob/main/raptor/core_agent.py): `RAPTOR.run`, `_resolve_subset`, `_run_search` and result logging. The full `_run_search` internals were not traced here.
3. [Paper](https://arxiv.org/abs/2612.26961): objective and MOAR baselines. Study your own leakage and sandbox tests before use; upstream tests not verified.

#### Evidence and limitations

PAPER-REPORTED: compared with MOAR, 28% of queries attained quality beyond its reported frontier; for the remaining queries the average cost was 3.79× lower at similar quality. Optimization cost and latency were also reported as 6.05× and 2.89× lower, respectively. These comparisons are workload-dependent. An LLM-generated search can overfit its labeled subset, exploit a quality proxy, or create executable plans with unwanted side effects. Optional LLM-generated oracle labels are not independent ground truth. Treat it as a controlled research optimizer; production adoption effort high without a restricted plan representation, budget limits and independent quality gates.

#### How I could reuse this

Use the bounded proposal/evaluation loop for document extraction pipelines, entity matching and data quality repairs. Rather than copying the entire agent, define a typed plan DSL and a small set of safe operators. **PoC:** optimize a three-stage extraction flow with a fixed budget; compare random/grid search and the agent under equal monetary budgets, and evaluate against unseen human labels and cost variance. Include a no-improvement baseline.

### DE-004 — SemCEB: measuring semantic operator selectivity

**Category:** data engineering evaluation / cost modeling  
**Project:** SemCEB  
**Organization or authors:** Andreas Zimmerer, Claudius Kühn, Yang Li, Mihail Stoian, Renata Borovica-Gajic, Andreas Kipf  
**Publication or release date:** 2026-06-22 preprint  
**Last meaningful update:** UNVERIFIED  
**Implementation maturity:** research benchmark  
**License:** MIT (repository)  
**Verification status:** CODE-VERIFIED (extension template and orchestration), PAPER-REPORTED.

#### Problem being solved

A planner needs to estimate the number of rows a semantic predicate will retain before paying for inference. Text distribution, predicate complexity and learned matching behavior make traditional column histograms insufficient.

#### Technical innovation

Isolate cardinality estimation as a distinct, measurable interface with preparation and per-query phases; include cost and memory rather than focusing only on estimation error. This is a practical basis for evaluating semantic statistics.

#### Implementation references

| Resource | Direct link | What to inspect |
|---|---|---|
| Repository | [SemCEB](https://github.com/utndatasystems/SemCEB) | Query set and experiment configuration |
| Paper | [arXiv 2606.23081](https://arxiv.org/abs/2606.23081) | Sampling and semantic histogram baselines |
| Plugin template | [custom_algorithm_template.py](https://github.com/utndatasystems/SemCEB/blob/main/src/semceb/algorithms/custom_algorithm_template.py) | `preparation`, `run`, `CardinalityEstimate` |
| Runner | [run.py](https://github.com/utndatasystems/SemCEB/blob/main/src/semceb/run.py) | Configured ground truth model, scale and categories |

#### How the implementation works

CODE-VERIFIED: the estimator template takes ownership of dataframes in `preparation`; subsequent calls accept a `QuerySpecification` and return a typed `CardinalityEstimate`. Memory and model-cost statistics are exposed separately. Unsupported queries have an explicit result kind. The template's estimator is deliberately a random placeholder returning an integer or unsupported; it is not a real baseline. `run_benchmark` instantiates `BenchmarkRunner` with algorithm configs, ground-truth model/prompt, data scales and query categories, then invokes its run method. Actual histogram and sampling implementation internals were not inspected.

#### Code-level implementation pattern

Original pseudocode inspired by the template methods:

```python
class SampleEstimator:
    def preparation(self, data, config):
        self.sample, self.population = prepare_stratified_sample(data, config)
    def run(self, query_spec):
        if not supports(query_spec):
            return unsupported(reason="operator not implemented")
        p = estimate_match_fraction(self.sample, query_spec)
        return estimate(self.population * p)
```

#### What I should inspect first

1. [Template](https://github.com/utndatasystems/SemCEB/blob/main/src/semceb/algorithms/custom_algorithm_template.py): contract and placeholder behavior.
2. [Runner](https://github.com/utndatasystems/SemCEB/blob/main/src/semceb/run.py): ground truth configuration and execution.
3. [Paper](https://arxiv.org/abs/2606.23081): predicate categories and baseline comparisons. The full test and algorithm directories were inaccessible.

#### Evidence and limitations

PAPER-REPORTED: 102 curated queries isolate individual semantic filters/joins. Sampling is robust across predicate families but expensive to scale, whereas the histogram adaptation is sensitive to predicate category. The benchmark's default ground truth is model-dependent; agreement with a chosen model is not truth. Isolation of single operators also omits multi-operator correlations. Low–medium integration effort for an estimator experiment; maturity of actual production estimators is separate.

#### How I could reuse this

Use it to build statistics for semantic filter pushdown, join ordering, and budgeting. **PoC:** compare stratified sampling against an embedding-based estimator; report q-error with an explicit convention for zero counts, latency, memory, cost and error by predicate family. Supply human labels on a subset to audit oracle error.

### DE-005 — SemBench: comparative evaluation of semantic query engines

**Category:** benchmarking infrastructure, cross-system adapters  
**Project:** SemBench  
**Organization or authors:** J. Lao and collaborators (full list in [publication record](https://research.vu.nl/en/publications/sembench-a-benchmark-for-semantic-query-processing-engines/))  
**Publication or release date:** 2025-11-03 preprint; PVLDB 2026 publication (foundational exception)  
**Last meaningful update:** UNVERIFIED; later community adoption is not a verified release  
**Implementation maturity:** multi-engine research benchmark  
**License:** dual MIT / Apache-2.0 for repository; dataset rights separate  
**Verification status:** CODE-VERIFIED (orchestrator); DOCUMENTED; PAPER-REPORTED.

#### Problem being solved

System-specific benchmarks are not sufficient to compare semantic operators fairly, particularly across models, scales and heterogeneous media. Quality, latency and monetary cost must be measured together.

#### Technical innovation

A reusable execution harness with per-system adapters and scenario evaluators. The value is not a new inference algorithm but reproducible comparative measurement.

#### Implementation references

| Resource | Direct link | What to inspect |
|---|---|---|
| Repository | [SemBench](https://github.com/SemBench/SemBench/) | Scenario definitions, supported systems |
| Paper | [arXiv 2511.01716](https://arxiv.org/abs/2511.01716) | Benchmark method |
| Orchestrator | [src/run.py](https://github.com/SemBench/SemBench/blob/main/src/run.py) | `run_benchmark`, `run_system_isolated`, `main` |
| Project | [SemBench project](https://sembench.github.io/SemBench/) | Research ecosystem |
| Licensing | [Issue 16](https://github.com/SemBench/SemBench/issues/16) | Code licensing clarification |

#### How the implementation works

CODE-VERIFIED: `main` parses system, scenario, query subset, model and scale; detects per-system virtual environments. `run_benchmark` dispatches via isolated subprocess or an in-process runner class; the latter is a fallback and not equivalent dependency isolation. It serializes per-query metrics, records exceptions as errors and calls the scenario evaluator for successfully executed systems. Evaluation failures are logged separately. Individual evaluator algorithms and tests were not verified, so it would be incorrect to claim the benchmark is entirely deterministic or judge-free.

#### Code-level implementation pattern

Original illustrative pseudocode based on `src/run.py`:

```python
for system in systems:
    result = isolated_adapter(system).execute(query, fixed_data, model)
    persist_raw_result(system, result)
    if result.ok:
        report(system, evaluator.score(result.rows), result.cost, result.latency)
    else:
        report_failure(system, result.error)
```

#### What I should inspect first

1. [Orchestrator](https://github.com/SemBench/SemBench/blob/main/src/run.py): dispatch and evaluation separation.
2. [Repository examples](https://github.com/SemBench/SemBench#readme): scenario and engine setup; inspect the documented runner/scenario/evaluator directories locally.
3. [Paper](https://arxiv.org/abs/2511.01716): interpretation of the results and experimental setup.

#### Evidence and limitations

PAPER-REPORTED: evaluation compares BigQuery, LOTUS, Palimpzest and ThalamusDB; multiple scenarios contain text, images and/or audio. This is valuable evidence for comparative design, not an up-to-date leaderboard verified by this run. Different model versions, caching, providers and evaluator definitions can materially alter rankings. The fallback into the current Python process may undermine reproducibility. Adoption effort medium. No independent reproduction performed.

#### How I could reuse this

Build a backend-neutral test harness for enterprise semantic operators. **PoC:** compare two engines over the same movie-review query subset and fixed label set, with matched model settings, cold/warm runs, repeated trials and explicit missing-output rates. Publish raw rows and metrics rather than only averages.

### EV-001 — General Verifier: evidence-backed claims and obligations

**Category:** evidence-native agent evaluation; hybrid symbolic / learned verification  
**Project:** General Verifier / Agent-as-a-Verifier  
**Organization or authors:** Yuxuan Sun and collaborators (paper author list in primary source)  
**Publication or release date:** 2026-11-25 preprint  
**Last meaningful update:** UNVERIFIED  
**Implementation maturity:** research prototype, CLI and documented MCP interface  
**License:** Apache-2.0  
**Verification status:** CODE-VERIFIED (CLI, offline entry and feature folding excerpts); DOCUMENTED (kernel rules, adapters); PAPER-REPORTED.

#### Problem being solved

A transcript can claim a successful action even where the delivered artifact is wrong. Conventional scalar judges cannot reliably distinguish a missing witness, a failed check and an incomplete task specification.

#### Technical innovation

Compile a task into independently checkable obligations, collect evidence for claims, and issue a structured certificate that links the verdict to the evidence. The proposal separates semantic judgment from mechanical admissibility rules; it is not full formal verification of natural language.

#### Implementation references

| Resource | Direct link | What to inspect |
|---|---|---|
| Repository | [General-Verifier](https://github.com/sunyxedu/General-Verifier) | Example captured task, architecture |
| Paper | [arXiv 2611.34132](https://arxiv.org/abs/2611.34132) | Protocol and experiments |
| Core entry | [verifier/offline.py](https://github.com/sunyxedu/General-Verifier/blob/main/verifier/offline.py) | `score`, configuration fingerprint, feature representation |
| CLI | [verifier/cli.py](https://github.com/sunyxedu/General-Verifier/blob/main/verifier/cli.py) | `score`, `certify`, `replay` |
| Documentation | [Reference](https://hemlix.me/General-Verifier/reference.html) | Inputs, sealed files, config and certificate fields |

#### How the implementation works

DOCUMENTED: capture task, trace, final response and world artifacts; reconstruct a dependency graph of claims; compile obligations from the task independent of the claimed outcome; criticize contract sufficiency; gather evidence through typed adapters or tool-executing model roles; audit evidence and produce a verdict. The project documents rules against treating a self-report as independent evidence and against turning weak evidence into decisive refutation.

CODE-VERIFIED: CLI `score` delegates to `offline.score`, prints the result and succeeds only for the verified verdict. `replay` reconstructs a claim store from an event log rather than rerunning model calls. The offline score interface accepts injectable backend/kernel factory parameters, role budgets and parallelism; it computes a pipeline fingerprint and configuration fields, exposes diagnostics for conditional versus final obligations and persists a feature result. The exact kernel evidence admissibility gates and individual regression tests could not be inspected, so those remain documented rather than code-certified here.

```mermaid
flowchart TD
    A[Original task] --> B[Contract compiler and critic]
    C[Captured trace and artifacts] --> D[Claim graph]
    B --> E[Obligations]
    D --> E
    E --> F[Independent check / typed adapter]
    F --> G[Evidence audit and admissibility rules]
    G --> H[Certificate or unresolved verdict]
```

#### Code-level implementation pattern

Original pseudocode inspired by `offline.score` and the documented evidence protocol:

```python
contract = compile_contract(task_only)
claims = extract_claims(sealed_artifacts)
for obligation in contract:
    witness = independent_check(obligation, sealed_artifacts)
    if witness is None:
        ledger.append(obligation, UNKNOWN)
    else:
        ledger.append(obligation, validate_evidence(witness, obligation))
return certify(contract, claims, ledger)
```

#### What I should inspect first

1. [Reference](https://hemlix.me/General-Verifier/reference.html): immutable inputs and event/certificate formats.
2. [CLI](https://github.com/sunyxedu/General-Verifier/blob/main/verifier/cli.py): compare replay with score.
3. [Offline scorer](https://github.com/sunyxedu/General-Verifier/blob/main/verifier/offline.py): feature folding and fingerprinting.
4. [Paper](https://arxiv.org/abs/2611.34132): obligation and evidence model. The repository lists tests, but access to the directory failed; audit the evidence kernel before deployment.

#### Evidence and limitations

PAPER-REPORTED: improvements on Terminal-Bench 2.1 relative to the paper's comparator, with additional test-time verification experiments. No numerical claim is included here without a separately inspected results table. Multiple LLM roles remain necessary; their errors may be correlated. A cryptographic seal establishes artifact integrity, not meaning or truth. A certificate can be wrong if the compiled contract is incomplete or evidence is misinterpreted. Use deterministic oracles instead when one already exists. Integration effort medium–high; costs, trust boundaries and adapter permissions require measurement.

#### How I could reuse this

Build an evidence ledger for research assistants: each extracted claim links to source span, extraction revision, obligation and independent witness. In data engineering, evaluate a proposed repair against original data-contract requirements, not its explanation. **PoC:** generate 30 correct/incorrect report artifacts with known arithmetic and citation errors. Compare a scalar judge to explicit obligations with deterministic arithmetic, span existence checks and human semantic review. Measure false verified rate, unresolved rate, cost and evidence completeness.

### EV-002 — VerifierBench / Gavel: test the generated test oracle

**Category:** executable verifier synthesis, meta-evaluation and mutation testing  
**Project:** verifier-suite, VerifierBench and Gavel  
**Organization or authors:** Jianing Yin, Ziyi Chen, Hao Wang, Yiyou Sun, Zijian Jin, Dawn Song, Daoan Zhang  
**Publication or release date:** October 2026 (repository announcement; exact day unverified)  
**Last meaningful update:** October 2026 release documented; subsequent commit dates UNVERIFIED  
**Implementation maturity:** research benchmark plus generation harness  
**License:** Apache-2.0; third-party assets retain separate terms  
**Verification status:** CODE-VERIFIED (bootstrap and metric/provenance checks); DOCUMENTED (generation pipeline); PAPER/PROJECT-REPORTED (results).

#### Problem being solved

A generated deterministic checker can be consistently wrong. Testing it on one reference output rewards over-specificity and fails to detect acceptance of invalid alternatives. A strong evaluator needs both valid variation and negative controls.

#### Technical innovation

Treat the verifier as the system under test: hold out labeled alternative outcomes, audit reference checkers and separate generation from replay. The most useful idea is testing acceptance semantics, not just whether a checker runs.

#### Implementation references

| Resource | Direct link | What to inspect |
|---|---|---|
| Repository | [verifier-suite](https://github.com/DwanZhang-AI/verifier-suite) | Reported results and protocol |
| Project | [VerifierBench](https://verifierbench.github.io/) | Benchmark construction and baselines |
| Generation docs | [gavel/README.md](https://github.com/DwanZhang-AI/verifier-suite/blob/main/gavel/README.md) | Paradigms and validation commands |
| Reproduction | [REPRODUCE.md](https://github.com/DwanZhang-AI/verifier-suite/blob/main/verifierbench/REPRODUCE.md) | Environment requirements |
| Core orchestration | [bootstrap.py](https://github.com/DwanZhang-AI/verifier-suite/blob/main/verifierbench/oneclick/bootstrap.py) | Preparation, runtime binding, execution |
| Core evaluation | [runner/metrics.py](https://github.com/DwanZhang-AI/verifier-suite/blob/main/verifierbench/oneclick/runner/metrics.py) | `verify_release`, `verify_artifact`, `per_task_rates` |

#### How the implementation works

DOCUMENTED: generate one executable checker from public task requirements and available evidence, validate it against anchor cases, and replay it over hidden valid/invalid task outcomes. V4V checks reference verifier and test quality; Gavel provides evidence profiles and generation/validation CLI. Generation internals were not independently inspected.

CODE-VERIFIED: `bootstrap.py::main` dispatches preparation/run/status, enforces worker bounds and configuration requirements, binds a workspace to a suite identity and delegates to a runner. The prepared release records runtime hashes, image identity and generation metadata. `metrics.py` verifies release manifests, environment bindings, artifact hashes and replay receipts; it rejects unsafe artifact paths. `per_task_rates` computes true-positive/negative rates from labeled outcomes, with abstentions and runtime errors separately counted. An unsuccessful execution cannot silently become a correct rejection. Aggregation uses the benchmark's imported paper-scoring implementation, not a new hand-written definition.

#### Code-level implementation pattern

Original illustrative pseudocode based on `per_task_rates` and the documented checker-generation protocol:

```python
verifier = generate_checker(public_task, observable_state_schema)
assert validates_on_anchors(verifier)
for case in hidden_labeled_cases:
    outcome = execute_checker_in_isolation(verifier, case.artifact)
    record(case.label, outcome, execution_status=outcome.status)
return confusion_matrix_and_abstention_rate()
```

#### What I should inspect first

1. [Gavel docs](https://github.com/DwanZhang-AI/verifier-suite/blob/main/gavel/README.md): evidence paradigms and validation entry point.
2. [Metrics](https://github.com/DwanZhang-AI/verifier-suite/blob/main/verifierbench/oneclick/runner/metrics.py): integrity checks before scoring and per-task confusion metrics.
3. [Bootstrap](https://github.com/DwanZhang-AI/verifier-suite/blob/main/verifierbench/oneclick/bootstrap.py): immutable environment and run artifacts.
4. [Reproduction guide](https://github.com/DwanZhang-AI/verifier-suite/blob/main/verifierbench/REPRODUCE.md). Generator internals, V4V implementation and hidden case content were not audited.

#### Evidence and limitations

PROJECT-REPORTED: 222 tasks and 4,993 hidden candidates. For the reported GPT-6-astra configuration, Gavel attained normalized balanced accuracy 68.3, versus 62.1 with the Pi harness. The accompanying TPR/TNR trade-off matters: Gavel accepts more valid outputs but also incorrectly accepts more invalid outcomes in some categories. The reported normalized balanced accuracy is TPR + TNR − 100 with rates in percentage points, not raw accuracy. The reference labels themselves require validation. An LLM generates checkers, even if a given replay uses only deterministic checks; do not assume every possible generated program is model-free. The full reproduction requires substantial disk space and specific Linux/Docker versions. High integration effort for full suite, low for the general test-oracle pattern.

#### How I could reuse this

Evaluate a custom RAG citation checker or enterprise schema verifier before using it as a reward or CI gate. **PoC:** create ten requirements, each with five valid variations and five incorrect outputs, hold out half of the cases, and generate two independent checkers. Compare acceptance sensitivity, specificity, abstentions, and invariance to formatting. Keep the test cases separate from the generation context.

### EV-003 — CausalVerify: executable synthetic twins and causal correctness

**Category:** simulation-based evaluation, causal/statistical validation  
**Project:** CausalVerify  
**Organization or authors:** Yonghong Zhang, Ricardo Correia, Isabel M. Parra, Yong Xie (repository citation)  
**Publication or release date:** v2 dated 2026-09-26 in repository release notes  
**Last meaningful update:** v2 release evidenced; current last commit date UNVERIFIED  
**Implementation maturity:** research benchmark with frozen reproduction bundle  
**License:** MIT code; CC BY 4.0 data (repository)  
**Verification status:** CODE-VERIFIED (scoring and reproducibility runner); PROJECT-REPORTED (experimental results).

#### Problem being solved

A model can identify the intended statistical method and write code that executes while estimating the wrong causal quantity. Evaluation based on fluent explanations or successful process exit does not detect this error.

#### Technical innovation

Separate method recognition, design commitment, code execution and estimand recovery. Use synthetic data with canonical estimators on the same realization and frozen design commitments made before the data are revealed. This is a reusable evaluation architecture for scientific agents and analytic pipelines.

#### Implementation references

| Resource | Direct link | What to inspect |
|---|---|---|
| Repository | [CausalVerify](https://github.com/causalverify/causalverify) | Release state, paired study, license |
| Scorer | [src/pipeline/score_l2b_plus.py](https://github.com/causalverify/causalverify/blob/main/src/pipeline/score_l2b_plus.py) | `score_output`, `extract_r_code`, `execute_r_code`, `extract_coefficient` |
| Reproduction | [reproduce/run_all.py](https://github.com/causalverify/causalverify/blob/main/reproduce/run_all.py) | Hash validation and replay of paper numbers |
| Benchmark description | [Repository release and layers](https://github.com/causalverify/causalverify#readme) | Frozen scenarios and distinct validity targets |

#### How the implementation works

CODE-VERIFIED: `score_output` reads a scenario, model response, tolerance and selected baseline. It detects a nonempty response, extracts R code, invokes execution, extracts an estimated coefficient and checks relative error if the baseline is available and non-negligible. It records intermediate outcomes, baseline source, execution error and estimated quantity. When the requested canonical reference is missing, it does not substitute the data-generating truth silently. A zero or near-zero baseline cannot pass this relative-error check; treat that as a distinct missing/unsuitable metric case in your own implementation.

CODE-VERIFIED: `reproduce/run_all.py` first verifies a pinned input manifest and then runs analysis scripts as subprocesses, collecting missing scripts and nonzero exit codes. It exits unsuccessfully if any check fails. DOCUMENTED: the later paired arm freezes structured design commitments, tests against synthetic twins with canonical estimates and standard errors, and reports layers separately. That arm's runner was not independently traced in this run.

#### Code-level implementation pattern

Original illustrative pseudocode inspired by `score_output` and the documented paired design:

```python
commitment = seal(model.design(task_description))
data, canonical = synthetic_world(seed, task_description)
program = model.implement(commitment, data.schema)
result = run_in_isolated_environment(program, data)
return {
    "design_valid": compare_design(commitment, gold_design),
    "executes": result.ok,
    "target_recovered": compare_estimate(result, canonical) if result.ok else None,
}
```

#### What I should inspect first

1. [Scorer](https://github.com/causalverify/causalverify/blob/main/src/pipeline/score_l2b_plus.py): the distinction between execution and estimand match.
2. [Reproduction driver](https://github.com/causalverify/causalverify/blob/main/reproduce/run_all.py): frozen input/analysis checks.
3. [Repository release description](https://github.com/causalverify/causalverify#readme): paired-arm design and evaluation tolerances; follow the documented synthetic twin and canonical estimator paths locally.

#### Evidence and limitations

PROJECT-REPORTED: among 426 workflows that executed, 15.5% failed the authors' verification. The paired study spans 23 paper–twin pairs. These findings do not establish that the models fail at the same rate in all real causal analyses. The earlier real-paper arm uses learned consensus labels and some coefficient extraction paths use a cached LLM judge, so the overall benchmark is not entirely judge-free. The simple relative-error scorer is sensitive near zero and to coefficient parsing. Recomputing frozen figures is not the same as independently regenerating model outputs or repeating the original study. Integration effort medium for a narrow simulation benchmark, high for broad causal domain coverage.

#### How I could reuse this

Create synthetic worlds for business analytics, ETL, retrieval or data reconciliation where the true answer is known by construction and the model must commit to a plan before observing outputs. **PoC:** generate 20 synthetic transaction tables with duplicates, refunds, time windows and hidden canonical totals. Measure design, execution, exact KPI recovery and robustness separately. Vary data seeds without changing the task definition.

## Cross-project implementation patterns

These are architectural interpretations of the inspected projects, not claims that they already interoperate.

| Pattern | Projects using it | Why it works | When to use it | Code references |
|---|---|---|---|---|
| Persistent model decisions | DecideSQL; SemMV (documented view storage) | Avoid duplicate inference and make semantics versionable | Recurring extraction and review | [engine.py](https://github.com/IBM-Labs/decide-sql/blob/main/src/decide_sql/engine.py), [SemMV source map](https://github.com/alkane7/SemMV/blob/main/src/README.md) |
| Selective expensive inference | DecideSQL, SemMV | Spend compute where cheap signals are ambiguous | Large semantic tables | [engine.py](https://github.com/IBM-Labs/decide-sql/blob/main/src/decide_sql/engine.py), [two_sided.py](https://github.com/alkane7/SemMV/blob/main/src/palimpzest/semmv/reuse/two_sided.py) |
| Search with empirical feedback | RAPTOR; SemMV maintenance scoring | Move beyond hard-coded static choices | Workloads with variable quality/cost | [core_agent.py](https://github.com/mitdbg/RAPTOR/blob/main/raptor/core_agent.py), [maintenance_value.py](https://github.com/alkane7/SemMV/blob/main/src/palimpzest/semmv/mv/maintenance_value.py) |
| Immutable experiment identity | VerifierBench, CausalVerify, General Verifier (documented input sealing) | Avoid silently mixing revisions, environments or evidence | CI and reproducible research | [metrics.py](https://github.com/DwanZhang-AI/verifier-suite/blob/main/verifierbench/oneclick/runner/metrics.py), [run_all.py](https://github.com/causalverify/causalverify/blob/main/reproduce/run_all.py), [GV reference](https://hemlix.me/General-Verifier/reference.html) |
| Generated program plus independent check | RAPTOR, Gavel, CausalVerify | Distinguish proposing an artifact from assessing it | Pipeline optimization and agent tasks | [core_agent.py](https://github.com/mitdbg/RAPTOR/blob/main/raptor/core_agent.py), [Gavel](https://github.com/DwanZhang-AI/verifier-suite/blob/main/gavel/README.md), [score_l2b_plus.py](https://github.com/causalverify/causalverify/blob/main/src/pipeline/score_l2b_plus.py) |
| Explicit unknown/error state | DecideSQL, SemCEB, VerifierBench | Do not confuse absence or failure with a negative semantic answer | Reliability-sensitive applications | [engine.py](https://github.com/IBM-Labs/decide-sql/blob/main/src/decide_sql/engine.py), [template](https://github.com/utndatasystems/SemCEB/blob/main/src/semceb/algorithms/custom_algorithm_template.py), [metrics.py](https://github.com/DwanZhang-AI/verifier-suite/blob/main/verifierbench/oneclick/runner/metrics.py) |
| Split execution from scoring | SemBench, CausalVerify, VerifierBench | Supports replay, multiple metrics and failure diagnosis | Evaluation platforms | [run.py](https://github.com/SemBench/SemBench/blob/main/src/run.py), [scorer](https://github.com/causalverify/causalverify/blob/main/src/pipeline/score_l2b_plus.py), [metrics](https://github.com/DwanZhang-AI/verifier-suite/blob/main/verifierbench/oneclick/runner/metrics.py) |

## Framework integration opportunities

| Framework | Interface / integration boundary | Proposed application | Status |
|---|---|---|---|
| DuckDB | Arrow Python UDF registration and SQL macros, demonstrated in DecideSQL | Calibrated claim predicates, expected counts, decision-cache lookups | Existing in DecideSQL; proposed enterprise use |
| Palimpzest | Optimizer/processor hooks described in SemMV's [source map](https://github.com/alkane7/SemMV/blob/main/src/README.md) | Semantic materialized views and rewrite candidates | Existing modified engine; not verified as upstream plugin |
| DeepEval | [`BaseMetric` custom metric](https://deepeval.com/docs/metrics-custom), `measure` and pass/fail contract | Wrap external mechanical checkers; retain failure/abstention separately | Documented API; proposed adapter |
| Ragas | [`SingleTurnMetric` / `single_turn_ascore`](https://docs.ragas.io/en/stable/concepts/metrics/overview/) | Evaluate cited-span integrity or oracle-backed task output without an LLM | Documented API; proposed adapter |
| DSPy | Optimizer feedback boundary | Use independently scored obligations as optimization feedback instead of a single judge score | Proposed; exact version-specific API not verified here |
| Hypothesis | Property-based generation boundary | Test invariance under order, formatting and valid alternative outputs | Proposed; exact interface not independently checked here |
| dbt | SQL data-test boundary | Assert deterministic invariants on a semantic decision table (e.g. missingness, model version, duplicate identity) | Proposed, no native plugin established |
| OpenLineage | Dataset/run metadata boundary | Attach predicate, model and evidence artifact IDs; preserve lineage across inference | Proposed; facet schema not inspected |
| Z3 / Lean | Constraint or proof checker boundary | Validate structured claims where a formal specification is possible | Proposed; not a natural-language oracle |

When wrapping an abstaining verifier in a binary metric, never silently map uncertainty to a semantic rejection: publish coverage and failure separately, and choose a CI policy explicitly. A deterministic adapter may still consume learned or incorrectly extracted inputs.

## Research-to-production opportunities

### Opportunity 1 — Evidence-native semantic warehouse

**Unresolved problem:** Analysts and agents cannot easily reproduce facts extracted from changing text or understand why semantic counts changed. **Components:** DecideSQL's probability/cache interface, SemMV's reuse/maintenance logic, General Verifier's evidence contract pattern. **Missing:** a unified versioned claim schema, model/reference version governance, correlation modeling, access control, and safe invalidation rules.

Minimal prototype: immutable source chunks and relational `decision`, `claim`, `obligation`, `evidence` tables in DuckDB; store raw and calibrated probabilities, source hashes and observed/inferred status. Add an exact arithmetic verifier and a manual semantic reviewer. Cache identical decisions first; add semantic containment only after verifying its error budget. Measure cost per verified claim, calibration, false accepted claims, cache hit rate and staleness after updates. Use independently authored acceptance conditions. Direct reuse of SemMV code requires license clarification.

```mermaid
flowchart LR
    S[Source snapshots] --> D[Versioned decisions]
    D --> C[Claims and query results]
    C --> O[Independent obligations]
    O --> E[Evidence ledger]
    E --> P[Published results or review]
    S --> I[Invalidation and refresh]
    I --> D
```

### Opportunity 2 — Verifier laboratory for research agents

**Unresolved problem:** generated tests become rewards and can be systematically over-strict or permissive. **Components:** VerifierBench's valid/invalid case split, CausalVerify's synthetic twins, General Verifier's certificate schema. **Missing:** domain-specific metamorphic relations, reliable label adjudication, independent holdouts, sandboxed verifier execution.

Minimal prototype: a dozen analytics/RAG tasks with exact ground truth and valid paraphrase/format variations; an independent simulator produces structured evidence. Generate checkers without access to hidden examples; score them against the frozen outcomes. Track TPR, TNR, abstention, false verified rate, per-task uncertainty and mutation detection. Add a human audit on ambiguous labels before relying on verifier scores for optimization.

### Opportunity 3 — Cost-based semantic ETL optimizer with reliability gates

**Unresolved problem:** cheap semantic plans frequently optimize proxy quality rather than the target. **Components:** RAPTOR's bounded plan search, SemCEB's statistics contract, SemBench's comparative harness, DecideSQL's decision cache. **Missing:** restricted plan DSL, privacy policies, cost model for correlated operators, independently measured quality and drift tests.

Minimal prototype: a semantic extraction pipeline with two models and three filter orders. Search on a stratified subset, reserve an unseen temporal holdout, enforce a minimum precision/recall threshold before minimizing cost. Compare against exhaustive grid search at matched budgets. Measure search overhead, final cost, latency percentiles, output quality, reproducibility and behavior under distribution shift.

## Prioritized reading and experimentation queue

### P0: Inspect immediately

1. DE-001 — [engine.py](https://github.com/IBM-Labs/decide-sql/blob/main/src/decide_sql/engine.py): decision caching, missingness and probability propagation.
2. DE-002 — [two_sided.py](https://github.com/alkane7/SemMV/blob/main/src/palimpzest/semmv/reuse/two_sided.py): selective inference and estimated-error stopping. Read the license qualification before copying code.
3. EV-002 — [runner/metrics.py](https://github.com/DwanZhang-AI/verifier-suite/blob/main/verifierbench/oneclick/runner/metrics.py): testing the test oracle and preserving run integrity.
4. EV-003 — [score_l2b_plus.py](https://github.com/causalverify/causalverify/blob/main/src/pipeline/score_l2b_plus.py): execution is a different validity layer from correctness.
5. EV-001 — [offline.py](https://github.com/sunyxedu/General-Verifier/blob/main/verifier/offline.py): evidence and certificate interface; investigate the kernel next.

### P1: Study next

1. DE-003 — [core_agent.py](https://github.com/mitdbg/RAPTOR/blob/main/raptor/core_agent.py): bounded search and cost accounting, after constructing an independent evaluator.
2. DE-004 — [custom_algorithm_template.py](https://github.com/utndatasystems/SemCEB/blob/main/src/semceb/algorithms/custom_algorithm_template.py): prototype a real cardinality estimator, not the placeholder.
3. DE-005 — [src/run.py](https://github.com/SemBench/SemBench/blob/main/src/run.py): comparative benchmark runner and fallback isolation behavior.

### P2: Monitor (not full implementation discoveries)

| Lead | Starting reference | Why monitor / verification boundary |
|---|---|---|
| CohesER (Dec 4, 2026) | [arXiv 2612.06806 search lead](https://arxiv.org/abs/2612.06806) | Pre-matching graph contraction for entity resolution; source-file inspection not completed; direct canonical abstract URL not opened in this run. |
| SERF | [Graphlet-AI/serf](https://github.com/Graphlet-AI/serf) | Block-level entity matching/canonicalization with DSPy. Search and opened repository snapshots described different model/pipeline configurations; current implementation and reported benchmark numbers UNVERIFIED. |
| Sema | [DuckDB publication page](https://duckdb.org/library/sema/) | First-class semantic query optimization; source and exact release revision not inspected. |
| Executable Schema Contracts | [arXiv 2606.05415](https://arxiv.org/abs/2606.05415) | Closed-world field discovery and provenance-aware linking; implementation availability UNVERIFIED. |
| Verification transport | [arXiv 2611.18471](https://arxiv.org/abs/2611.18471) | Whether equivalent executions receive consistent verdicts through abstraction boundaries; code not inspected. |

P2 links are discovery leads, not verified implementation recommendations. They do not contribute to the eight selected discoveries.

## Changes since previous research run

No prior report was supplied, so no change or inactivity claims are made. Use stable IDs DE-001–DE-005 and EV-001–EV-003 as this edition's baseline. In a subsequent run compare paper revisions, substantive commits, license changes, new tests and external reproduction rather than README timestamps. Suggested delta record: discovery ID, revision, date, changed source path, new evidence, revised assessment.

## Open research questions

- How should uncertainty be propagated when several semantic predicates depend on the same source, model or repeated entity? Independent-event formulas can exaggerate confidence.
- What is the appropriate reference for calibration: a human population, an adjudicated policy, a stronger model, or a changing enterprise definition? Each answers a different question.
- How can semantic materialized views be invalidated when definitions drift but the source bytes are unchanged?
- Can predicate containment be checked with a domain ontology or a bounded symbolic abstraction, using generated counterexamples only to reject rather than to prove relations?
- What statistical assumptions justify adaptive stopping under skewed ranking errors and changing workloads? Measure held-out empirical coverage instead of assuming theoretical guarantees.
- How can an agentic optimizer prevent leakage from its search data and optimize under hard quality constraints without gaming the evaluator?
- How do we establish completeness of a generated acceptance contract? A certificate may correctly verify the wrong specification.
- How can oracle evaluation cases cover multiple legitimate outcomes without overfitting checker generation to mutation templates?
- How should abstention and missingness enter downstream decisions? Preserve them as distinct states, report coverage, and assess their operational cost.
- How can artifact provenance and evidence sufficiency be represented in a common cross-system schema without treating a digest as semantic proof?

## References

### December 2026 and recent primary research

- [DecideSQL: Probabilistic Semantic Query Processing with Decision Models](https://arxiv.org/abs/2612.00962); [implementation](https://github.com/IBM-Labs/decide-sql); [companion decision-model study](https://arxiv.org/abs/2612.00949).
- [SemMV: Materialized Views for Semantic Query Processing over Evolving Data](https://arxiv.org/abs/2612.05260); [implementation](https://github.com/alkane7/SemMV).
- [Agent-Driven Optimization for Semantic Query Plans](https://arxiv.org/abs/2612.26961); [RAPTOR implementation](https://github.com/mitdbg/RAPTOR).
- [Agent-as-a-Verifier: From Scores to Evidence for General Verification](https://arxiv.org/abs/2611.34132); [implementation](https://github.com/sunyxedu/General-Verifier); [reference](https://hemlix.me/General-Verifier/reference.html).
- [VerifierBench project](https://verifierbench.github.io/); [Gavel and benchmark artifact](https://github.com/DwanZhang-AI/verifier-suite).
- [CausalVerify release and source](https://github.com/causalverify/causalverify).

### Comparative benchmark infrastructure

- [SemCEB paper](https://arxiv.org/abs/2606.23081); [implementation](https://github.com/utndatasystems/SemCEB).
- [SemBench paper](https://arxiv.org/abs/2511.01716); [implementation](https://github.com/SemBench/SemBench/); [project](https://sembench.github.io/SemBench/); [2026 publication record](https://research.vu.nl/en/publications/sembench-a-benchmark-for-semantic-query-processing-engines/).

### Verified framework documentation

- [DeepEval custom metrics](https://deepeval.com/docs/metrics-custom).
- [Ragas metric overview](https://docs.ragas.io/en/stable/concepts/metrics/overview/).

All inspected source references above were opened during this research run unless explicitly labeled a discovery lead or a documented-but-uninspected path. No code execution or independent benchmark reproduction was performed. The greatest remaining gaps are full test-suite inspection, immutable commit pinning, license confirmation for SemMV/RAPTOR, and coverage of the newer entity-resolution/schema/ontology work. These are deliberate limits of this baseline edition, not evidence that relevant implementations do not exist.
