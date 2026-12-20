# AI Engineering Implementation Radar

**Research date** · 20 December 2026  
**Research window** · 21 November to 20 December 2026 first, expanded to 22 September and then back to 21 December 2025. Older methods are marked by date.  
**Previous report considered** · No matching radar found in saved files. Baseline edition.  
**Areas investigated** · Semantic execution, entity reconciliation, source alignment, verifier testing, executable worlds, statistical audits and framework extensions.

## Executive technical summary

**Start with the verifier.** When two papers independently support an answer, a grader tied to one paper ID can penalize a correct response. VerifierBench provides a way to measure that error. LangExtract helps locate the actual passage. A human audit can estimate how often the resulting claim is supported. These answer three different questions.

**The strongest recent implementation is LOTUS’s December 18 change.** It exposes two independent decisions in code. The optimizer chooses which operations to run and where to spend model calls. The serving layer chooses how far each input travels through a transformer. Study the optimizer first. The serving change requires control over the model runtime.

**The smallest change worth copying is DocETL’s regression test.** It forces a merge during batched comparison and checks whether a later pair disappears. Reproduce the scheduling invariant in a stubbed test before paying for model evaluation.

**Research to watch.** [RAPTOR, Ren et al., 16 December](https://arxiv.org/abs/2612.26961) uses an agent to explore plans and propose several rewrites together. PAPER-REPORTED against MOAR, 28% of queries exceeded the quality of every plan on its frontier. For the remaining queries the authors report a 3.79× cost advantage at similar quality. Public implementation UNVERIFIED in this scan. This is a separate project from LOTUS. The comparison does not establish a speedup over MOOSE.

### Scope and confidence

Eight techniques from seven repositories. CODE-VERIFIED means source inspection only. DOCUMENTED covers project guidance. PAPER-REPORTED identifies author results. INFERRED covers priorities, maturity, novelty, engineering effort and suggested experiments. UNVERIFIED covers unresolved facts. Nothing is labeled INDEPENDENTLY REPRODUCED. No packages installed, repository changes made or experiments run.

The dates distinguish paper dates, relevant commits and repository snapshots. A linked update is the most relevant located in the inspected history. It may precede unrelated recent activity. Original release dates beyond those shown, complete maintenance histories and formal fork or abandonment status are UNVERIFIED. Tests are evidence of intended behavior. Numerical results below come from papers. All code blocks are original sketches, not copied source. Read each implementation table from top to bottom.

## Discovery index

| ID | Technique | Project | Implementation status | Novelty | Reusability | Start here |
|---|---|---|---|---|---|---|
| DE-001 | Plan semantic filters and joins together | LOTUS | Experimental optimizer | High | High | [05_moose_filter_join.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/examples/lazy_frames/optimizer_examples/05_moose_filter_join.py) |
| DE-002 | Stop confident rows inside the model | LOTUS | Experimental serving code | High | Medium | [filter_early_exit.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/examples/op_examples/filter_early_exit.py) |
| DE-003 | Preserve candidate pairs when clusters change | DocETL | Maintained library, focused correction | Low | High | [test_op_edge_cases.py](https://github.com/ucbepic/docetl/blob/a01389b924eba0958f15a4a1601b44cd3b14c0d6/tests/test_op_edge_cases.py#L108-L149) |
| DE-004 | Align repeated evidence to distinct source spans | LangExtract | Library with benchmark and tests | Medium | High | [resolver_test.py](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/tests/resolver_test.py#L2577-L2640) |
| EV-001 | Test the verifier using alternative valid solutions | VerifierBench | Research release | High | High | [REPRODUCE.md](https://github.com/DwanZhang-AI/verifier-suite/blob/5a56b62f38ee65a38aca1623596bd7a9dabb9d41/verifierbench/REPRODUCE.md#L70-L76) |
| EV-002 | Evaluate desired changes and forbidden side effects | AppWorld | Executable research benchmark | Medium | High | [developing_new_task_generators.md](https://github.com/StonyBrookNLP/appworld/blob/42b5bcf3cd334fee33f0c37c02070a9f5807add5/guides/developing_new_task_generators.md#L600-L646) |
| EV-003 | Replay agent and user actions against a reference world | τ²-Bench | Maintained benchmark | Medium | High | [test_environment.py](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/tests/test_environment.py#L595-L650) |
| EV-004 | Estimate quality with a random human audit | PPI++ | Foundational statistical library | Medium | High | [test_mean.py](https://github.com/aangelopoulos/ppi_py/blob/3d1f0c668444907b39bd045cb9dd38e479ce7dd6/tests/test_mean.py#L16-L30) |

## Detailed implementation discoveries

### DE-001 · Plan semantic filters and joins together

**Category** · AI-native data engineering  
**Project and attribution** · LOTUS · lotus-data · [lotus-data/lotus](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/README.md)  
**Publication or release** · 18 Dec 2026 · MOOSE integration  
**Meaningful update located** · [2026-12-18 · Joint planning and early exit](https://github.com/lotus-data/lotus/commit/b85154d3d58f24fc303d434b830ff6e80d76950e)  
**Maturity and integration effort** · Experimental optimizer · Medium  
**License** · [Apache-2.0](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/LICENSE)  
**Verification** · CODE-VERIFIED · snapshot 2026-12-18

#### Problem being solved

A cheap filter can remove the only row needed by a downstream join. Tuning both operators independently also misses the value of reordering them.

#### Technical innovation

MOOSE searches execution order and how much work each operator can delegate to a cheaper predictor under pipeline precision and recall targets.

#### Implementation references and reading order

| Read | Direct link | What to inspect |
|---|---|---|
| 1 | [05_moose_filter_join.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/examples/lazy_frames/optimizer_examples/05_moose_filter_join.py) | Build a two-table plan |
| 2 | [optimizer.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/lotus/ast/optimizer/moose/optimizer.py#L282-L353) | Follow calibration, search and fallback |
| 3 | [solver.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/lotus/ast/optimizer/moose/solver.py#L150-L256) | Inspect candidate thresholds and oracle option |
| 4 | [test_moose_solver.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/tests/test_moose_solver.py#L56-L101) | Compare search with enumeration |
| 5 | [run_paper_queries.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/benchmarks/moose/run_paper_queries.py#L79-L163) | Read timing and reference-set scoring |

#### How the implementation works

1. MooseOptimizer.optimize accepts logical nodes and sample data. Calibration records proxy scores and reference decisions. Reusing calibration for another pipeline raises an error.
2. candidate_implementations uses threshold sweeps, statistical lower bounds and costs. Dependency constraints restrict legal orders. Dynamic programming searches combinations, retaining a full-model option.
3. solve recomputes the selected plan’s quality under its composition rules. If search fails or those bounds miss the targets, it returns the original nodes. The report exposes estimated cost and quality.

#### Code-level implementation pattern

Original illustrative pseudocode based on the reading path above.

```text
candidates = calibrate(plan, representative_rows)
choice = cheapest_legal_plan(candidates, targets)
return choice if choice and meets(compose(choice), targets) else plan
```

#### Evidence and limitations

The tests compare a three-operator search with exhaustive enumeration and check impossible targets. The benchmark compares reference, equal allocation and MOOSE on single-table workloads. Its reference is model output. Empty predictions receive precision 1, so read recall alongside it. No independently verified speedup or join accuracy result.

#### How I could reuse this

Adapt the planner to evidence selection over papers. Start with a cheap relevance filter and a claim-to-passage join. Hold out entire topics, compare both orders against exhaustive human-reviewed links and report missed necessary passages per euro. Use the planner in shadow mode until downstream recall is measured.

---

### DE-002 · Stop confident rows inside the model

**Category** · AI-native data engineering  
**Project and attribution** · LOTUS · lotus-data · [lotus-data/lotus](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/README.md)  
**Publication or release** · 18 Dec 2026 · early-exit integration  
**Meaningful update located** · [2026-12-18 · Joint planning and early exit](https://github.com/lotus-data/lotus/commit/b85154d3d58f24fc303d434b830ff6e80d76950e)  
**Maturity and integration effort** · Experimental serving code · High  
**License** · [Apache-2.0](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/LICENSE)  
**Verification** · CODE-VERIFIED · snapshot 2026-12-18

#### Problem being solved

An external small model adds a second inference pass to every uncertain case. A local transformer can reuse its own intermediate computation.

#### Technical innovation

An auxiliary classifier makes a binary decision at an intermediate layer. Difficult rows continue through the remaining layers using saved activations.

#### Implementation references and reading order

| Read | Direct link | What to inspect |
|---|---|---|
| 1 | [filter_early_exit.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/examples/op_examples/filter_early_exit.py) | Configure a semantic filter |
| 2 | [filter.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/lotus/early_exit/filter.py#L16-L110) | Inspect settings and threshold selection |
| 3 | [calibrate.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/lotus/early_exit/calibrate.py#L55-L96) | Trace teacher labels and head training |
| 4 | [engine.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/lotus/early_exit/engine.py#L281-L340) | Follow hidden states through continuation |
| 5 | [test_early_exit.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/tests/test_early_exit.py#L105-L274) | Check full-forward equivalence and group splits |

#### How the implementation works

1. calibrate_early_exit captures intermediate states and full-model answer log odds. The sign of those odds supplies teacher labels. Heads train at candidate depths.
2. early_exit_filter uses held-out scores to choose thresholds and accounts for continuation costs. It rejects incompatible chain-of-thought settings and incomplete layer/head configurations.
3. EarlyExitEngine.exit validates head identity and layer, batches unresolved states and finishes those rows. This needs model internals and compatible adapters.

#### Code-level implementation pattern

Original illustrative pseudocode based on the reading path above.

```text
state = run_prefix(batch, layer)
score = head(state)
pending = (low < score) & (score < high)
scatter_results(pending, run_suffix(state[pending]))
```

#### Evidence and limitations

The toy-model tests check continuation and whether confident rows really stop. These checks do not measure semantic accuracy. Calibration inherits full-model errors. The hardware, batch mix and fraction continuing determine whether there is a net gain.

#### How I could reuse this

Reuse only for high-volume binary tasks with local inference. Compare a fixed-depth classifier, full model and early exit on the same passages. Track wall time including calibration, GPU memory, disagreement with the teacher and disagreement with people separately.

---

### DE-003 · Preserve candidate pairs when clusters change

**Category** · AI-native data engineering  
**Project and attribution** · DocETL · ucbepic · [ucbepic/docetl](https://github.com/ucbepic/docetl/blob/a01389b924eba0958f15a4a1601b44cd3b14c0d6/README.md)  
**Publication or release** · 18 Dec 2026 · resolve refill fix  
**Meaningful update located** · [2026-12-18 · Refill correction](https://github.com/ucbepic/docetl/commit/303b20828e5715ea7c39016cbbd019e617068072)  
**Maturity and integration effort** · Maintained library, focused correction · Low  
**License** · [MIT](https://github.com/ucbepic/docetl/blob/a01389b924eba0958f15a4a1601b44cd3b14c0d6/LICENSE)  
**Verification** · CODE-VERIFIED · snapshot 2026-12-18

#### Problem being solved

A merge invalidates queued comparisons. Reading an entire extra batch and truncating it can silently lose still-valid pairs, even with a perfect comparator.

#### Technical innovation

The important change is a scheduling invariant. Advance the input cursor only over candidates actually examined. It applies to any model-assisted deduplication queue.

#### Implementation references and reading order

| Read | Direct link | What to inspect |
|---|---|---|
| 1 | [test_op_edge_cases.py](https://github.com/ucbepic/docetl/blob/a01389b924eba0958f15a4a1601b44cd3b14c0d6/tests/test_op_edge_cases.py#L108-L149) | Start with the five-record regression |
| 2 | [resolve.py](https://github.com/ucbepic/docetl/blob/a01389b924eba0958f15a4a1601b44cd3b14c0d6/docetl/operations/resolve.py#L199-L270) | Inspect the pair decision boundary |
| 3 | [resolve.py](https://github.com/ucbepic/docetl/blob/a01389b924eba0958f15a4a1601b44cd3b14c0d6/docetl/operations/resolve.py#L643-L715) | Walk the refill cursor and comparison loop |

#### How the implementation works

1. ResolveOperation.execute builds blocked candidate pairs and chooses a comparison batch size. The cascade path is separate.
2. In the ordinary batch loop, remove pairs whose members are no longer roots. Add one candidate at a time until full or exhausted. Store the resulting cursor as last_processed.
3. compare_pair can invoke a model. The regression replaces it with a controlled function, isolating scheduling from judgment. Merges affect the next batch’s eligibility.

#### Code-level implementation pattern

Original illustrative pseudocode based on the reading path above.

```text
while cursor < len(pairs) and len(batch) < limit:
    pair = pairs[cursor]
    cursor += 1
    if roots_still_active(pair): batch.append(pair)
```

#### Evidence and limitations

The fixture uses a batch size of two and two known matches. It targets a skipped late comparison. Blocking can still omit valid matches, and an incorrect early merge can suppress later evidence. No population-level recall gain established.

#### How I could reuse this

Use the cursor invariant in cross-paper entity resolution or reconciliation of customer records. Generate small merge graphs and vary batch sizes. Log each candidate as compared, invalidated with reason, or pending. Require zero unexplained losses before testing a learned comparator.

---

### DE-004 · Align repeated evidence to distinct source spans

**Category** · AI-native data engineering  
**Project and attribution** · LangExtract · Google · [google/langextract](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/README.md)  
**Publication or release** · 2 Jul 2026 · repeated-mention change  
**Meaningful update located** · [2026-07-02 · Monotonic occurrence alignment](https://github.com/google/langextract/commit/0dff5479aa51934c7d5833a7c38e2a5abba4e0c2)  
**Maturity and integration effort** · Library with benchmark and tests · Medium  
**License** · [Apache-2.0](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/LICENSE)  
**Verification** · CODE-VERIFIED · snapshot 2026-12-07

#### Problem being solved

An amount such as 0.42 can appear under several experimental conditions. Picking the first occurrence can attach a correct value to the wrong experiment.

#### Technical innovation

The optional exact dynamic-programming path chooses occurrences jointly in source order. Equal-valued extractions retain distinct object identities.

#### Implementation references and reading order

| Read | Direct link | What to inspect |
|---|---|---|
| 1 | [resolver_test.py](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/tests/resolver_test.py#L2577-L2640) | Inspect repeated mentions |
| 2 | [resolver.py](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/langextract/resolver.py#L983-L1084) | Separate exact, partial and fuzzy paths |
| 3 | [resolver.py](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/langextract/resolver.py#L1117-L1286) | Trace ordered occurrence selection |
| 4 | [fuzzy_benchmark.py](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/benchmarks/fuzzy_benchmark.py#L143-L234) | Inspect planted and gapped examples |

#### How the implementation works

1. Resolver turns structured model responses into extractions. Alignment tokenizes the source and extraction strings.
2. With the DP option, _find_token_occurrences and _select_monotonic_matches support ordered selection. The caller tracks aligned objects by identity to avoid conflating duplicates.
3. The resolver records token and character locations and alignment status. Depending on settings, remaining candidates can receive partial or fuzzy matches. Preserve unmatched entries for review.

#### Code-level implementation pattern

Original illustrative pseudocode based on the reading path above.

```text
matches = ordered_assignment(extractions, token_occurrences)
for item in extractions:
    persist(item.id, matches.get(item.id), source_version, status(item))
```

#### Evidence and limitations

The repeated-mention test checks successive occurrences. The fuzzy benchmark constructs controlled cases. Model output order can diverge from document order. Exact span recovery establishes presence, while the relationship between the number and its condition still needs checking.

#### How I could reuse this

Reuse offsets for click-to-highlight citations. Store document version, raw text coordinates and the surrounding condition. Duplicate a value across methods, reverse extraction order and measure both exact-span accuracy and correct condition attachment.

---

### EV-001 · Test the verifier using alternative valid solutions

**Category** · Evaluation and reliability  
**Project and attribution** · VerifierBench · Jianing Yin et al. · [DwanZhang-AI/verifier-suite](https://github.com/DwanZhang-AI/verifier-suite/blob/5a56b62f38ee65a38aca1623596bd7a9dabb9d41/README.md)  
**Publication or release** · 19 Oct 2026 · paper, 22 Oct code, 30 Oct revision  
**Meaningful update located** · [2026-10-22 · Initial code release](https://github.com/DwanZhang-AI/verifier-suite/commit/5a56b62f38ee65a38aca1623596bd7a9dabb9d41)  
**Maturity and integration effort** · Research release · Low for scorer, high for suite  
**License** · [Apache-2.0](https://github.com/DwanZhang-AI/verifier-suite/blob/5a56b62f38ee65a38aca1623596bd7a9dabb9d41/LICENSE) for project code. Third-party terms apply separately.  
**Verification** · CODE-VERIFIED · snapshot 2026-10-22 · [Paper](https://arxiv.org/abs/2610.28679) (PAPER-REPORTED)

#### Problem being solved

A verifier that accepts only the reference wording can reject correct answers while appearing strong on negative tests.

#### Technical innovation

Hidden alternatives and invalid candidates test the acceptance region of a generated program. The scorer separately counts accepted attacks, execution failures and abstentions.

#### Implementation references and reading order

| Read | Direct link | What to inspect |
|---|---|---|
| 1 | [REPRODUCE.md](https://github.com/DwanZhang-AI/verifier-suite/blob/5a56b62f38ee65a38aca1623596bd7a9dabb9d41/verifierbench/REPRODUCE.md#L70-L76) | Read denominators and replay rules |
| 2 | [metrics.py](https://github.com/DwanZhang-AI/verifier-suite/blob/5a56b62f38ee65a38aca1623596bd7a9dabb9d41/verifierbench/oneclick/runner/metrics.py#L84-L115) | Check candidate and receipt integrity |
| 3 | [metrics.py](https://github.com/DwanZhang-AI/verifier-suite/blob/5a56b62f38ee65a38aca1623596bd7a9dabb9d41/verifierbench/oneclick/runner/metrics.py#L116-L139) | Trace per-task and selected-round metrics |

#### How the implementation works

1. A model can write the verifier. The suite runs it against candidates with frozen labels. verify_round checks replay receipts, artifact bindings, counts and candidate identity.
2. per_task_rates requires positives, negatives and attack cases. Only completed verdicts can earn credit. An abstention on a negative earns no true negative.
3. The local routine returns ordinary balanced accuracy. The documented normalized score uses task-averaged sensitivity plus specificity minus 100 percentage points. The suite uses a complete median-BA round for repeated replays.

#### Code-level implementation pattern

Original illustrative pseudocode based on the reading path above.

```text
assert exactly_once(verdicts, frozen_ids)
tpr = completed_pass_on_valid / all_valid
tnr = completed_fail_on_invalid / all_invalid
normalized = 100 * (tpr + tnr - 1)
```

#### Evidence and limitations

PAPER-REPORTED across 222 tasks, 4,993 hidden cases and 19 models, normalized scores ranged from 10.6 to 62.1. A reject-everything rule scores zero on that scale. The code review covered scoring and integrity checks, not all source verifiers or the six-check audit. The full harness has substantial Docker and storage requirements.

#### How I could reuse this

Start with ten computed questions. For each, prepare an equivalent answer in another unit, another supported evidence path, a wrong setting and a wrong sign. Blind the verifier to these labels. Review false rejections separately from false acceptances. Keep the scorer independent of the model generating candidates.

---

### EV-002 · Evaluate desired changes and forbidden side effects

**Category** · Evaluation and reliability  
**Project and attribution** · AppWorld · Harsh Trivedi et al. · [StonyBrookNLP/appworld](https://github.com/StonyBrookNLP/appworld/blob/42b5bcf3cd334fee33f0c37c02070a9f5807add5/README.md)  
**Publication or release** · 26 Jul 2024 · paper  
**Meaningful update located** · [2026-09-03 · MCP 2.x support in surrounding project](https://github.com/StonyBrookNLP/appworld/commit/4ac5dd45d15a725fae10277b5b6e09ae0d3009e8)  
**Maturity and integration effort** · Executable research benchmark · Medium  
**License** · [Apache-2.0](https://github.com/StonyBrookNLP/appworld/blob/42b5bcf3cd334fee33f0c37c02070a9f5807add5/LICENSE) for plain source. Public redistribution of protected bundles and derivatives requires encryption per the linked project README.  
**Verification** · CODE-VERIFIED · snapshot 2026-09-03 · [Paper](https://arxiv.org/abs/2407.18901) (PAPER-REPORTED)

#### Problem being solved

Two workflows can produce the same answer while one also edits unrelated records. A text score cannot detect that damage.

#### Technical innovation

Task authors define assertions over database differences. This admits multiple valid action sequences and can constrain untouched data.

#### Implementation references and reading order

| Read | Direct link | What to inspect |
|---|---|---|
| 1 | [developing_new_task_generators.md](https://github.com/StonyBrookNLP/appworld/blob/42b5bcf3cd334fee33f0c37c02070a9f5807add5/guides/developing_new_task_generators.md#L600-L646) | Read the wallet address example |
| 2 | [evaluator.py](https://github.com/StonyBrookNLP/appworld/blob/42b5bcf3cd334fee33f0c37c02070a9f5807add5/src/appworld/evaluator.py#L452-L510) | Trace before and after database loading |
| 3 | [evaluator.py](https://github.com/StonyBrookNLP/appworld/blob/42b5bcf3cd334fee33f0c37c02070a9f5807add5/src/appworld/evaluator.py#L153-L181) | Compare partial and complete success |
| 4 | [test_appworld.py](https://github.com/StonyBrookNLP/appworld/blob/42b5bcf3cd334fee33f0c37c02070a9f5807add5/tests/package/test_appworld.py#L729-L753) | Inspect the remote-mode evaluation check |

#### How the implementation works

1. evaluate_task loads the task’s starting models and the submitted end databases for allowed apps. ModelCollectionPair exposes both views.
2. The task-specific evaluation module receives the pair and TestTracker. The guide checks which model changed and counts additions, updates and removals.
3. The tracker records requirements and failures. success compares passed and expected test counts. Require a nonempty specification in any adaptation.

#### Code-level implementation pattern

Original illustrative pseudocode based on the reading path above.

```text
delta = diff(before, after)
require(delta.tables == {"invoice_draft"})
require(delta.added == expected_drafts)
require(empty(delta.updated) and empty(delta.deleted))
```

#### Evidence and limitations

PAPER-REPORTED GPT-4o solved about 49% of normal and 30% of challenge tasks in the original study. These are historical agent results, not estimates of evaluator accuracy. The public harness and guide were inspected. Bundled private tasks were not. A transient forbidden read or write can escape a final-state check.

#### How I could reuse this

Adapt the assertion pattern to a disposable billing database. Inject duplicate drafts, changes to another tenant and a valid alternative ordering. Measure detected side effects and acceptance of legitimate variants. Reuse the design with your own fixtures. AppWorld bundles have additional terms.

---

### EV-003 · Replay agent and user actions against a reference world

**Category** · Evaluation and reliability  
**Project and attribution** · τ²-Bench · Sierra Research, Victor Barres et al. · [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/README.md)  
**Publication or release** · 9 Jun 2025 · paper  
**Meaningful update located** · [2026-07-13 · Full-duplex rescoring fix](https://github.com/sierra-research/tau2-bench/commit/bbccfc0c4e03b860becd8abdc1c3b2a78fef76fc)  
**Maturity and integration effort** · Maintained benchmark · Medium  
**License** · [MIT](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/LICENSE)  
**Verification** · CODE-VERIFIED · snapshot 2026-12-18 · [Paper](https://arxiv.org/abs/2506.07982) (PAPER-REPORTED)

#### Problem being solved

In shared workflows the user also changes state. Comparing the agent’s tool list with one ideal sequence can penalize legitimate recovery.

#### Technical innovation

The evaluator reconstructs two environments, checks agent and user state, and optionally evaluates named predicates. This supplies a second way to judge outcomes alongside task-specific diffs.

#### Implementation references and reading order

| Read | Direct link | What to inspect |
|---|---|---|
| 1 | [test_environment.py](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/tests/test_environment.py#L595-L650) | Compare recovery and failed action scenarios |
| 2 | [evaluator_env.py](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/src/tau2/evaluator/evaluator_env.py#L47-L117) | Inspect defaults and replay |
| 3 | [evaluator_env.py](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/src/tau2/evaluator/evaluator_env.py#L118-L165) | Read dual state checks and reward selection |
| 4 | [evaluator.py](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/src/tau2/evaluator/evaluator.py#L138-L165) | Locate the other evaluator branches |

#### How the implementation works

1. EnvironmentEvaluator.calculate_reward returns 1 for absent evaluation criteria and has another success shortcut when actions and assertions are both absent. Audit those cases before aggregation.
2. The predicted environment replays the full trajectory. The reference receives the initial history plus golden actions. Exceptions in golden tool calls are logged and evaluation continues.
3. Both database hashes must match for DB credit. Assertions run in the predicted environment. Configured reward components multiply. Other evaluator paths include natural-language assertions, so the environment branch alone is the scope of the judge-free claim.

#### Code-level implementation pattern

Original illustrative pseudocode based on the reading path above.

```text
require(nonempty_checks(task))
gold, observed = replay_twice(task, trace)
if gold.errors: quarantine(task)
else: report(equal_business_state(gold, observed), assertions(observed))
```

#### Evidence and limitations

The recovery test expects full reward after a failed attempt followed by recovery. A state comparison can be too strict for generated IDs and too permissive for forbidden intermediate actions. Quarantining broken reference runs is a proposed change. No replay accuracy or throughput measured here.

#### How I could reuse this

Keep a replayable event log for a research assistant. Simulate a user correcting the requested time range midway. Test stale filters, recovery and an equivalent query plan. Compare final-state credit, action policy violations and invalid fixtures as separate rates.

---

### EV-004 · Estimate quality with a random human audit

**Category** · Evaluation and reliability  
**Project and attribution** · PPI++ · Anastasios N. Angelopoulos, John C. Duchi and Tijana Zrnic · [aangelopoulos/ppi_py](https://github.com/aangelopoulos/ppi_py/blob/3d1f0c668444907b39bd045cb9dd38e479ce7dd6/README.md)  
**Publication or release** · 2 Nov 2023 · paper, revised 26 Mar 2024  
**Meaningful update located** · [2025-09-05 · Predict-Then-Debias addition in surrounding library](https://github.com/aangelopoulos/ppi_py/commit/35d13da5496e56f17093f168d21cafe9aa98ff3a)  
**Maturity and integration effort** · Foundational statistical library · Low code effort, medium sampling effort  
**License** · [MIT](https://github.com/aangelopoulos/ppi_py/blob/3d1f0c668444907b39bd045cb9dd38e479ce7dd6/LICENSE)  
**Verification** · CODE-VERIFIED · snapshot 2026-04-10 · [Paper](https://arxiv.org/abs/2311.01453) (PAPER-REPORTED)

#### Problem being solved

Reviewing only uncertain examples leaves no representative estimate of errors in confidently accepted answers. Treating predicted scores as labels can hide systematic bias.

#### Technical innovation

Prediction-powered inference estimates an aggregate using many cheap predictions and a smaller paired sample of predictions and human labels. The tuned coefficient controls how much the predictions contribute.

#### Implementation references and reading order

| Read | Direct link | What to inspect |
|---|---|---|
| 1 | [test_mean.py](https://github.com/aangelopoulos/ppi_py/blob/3d1f0c668444907b39bd045cb9dd38e479ce7dd6/tests/test_mean.py#L16-L30) | Read the coverage simulation |
| 2 | [ppi.py](https://github.com/aangelopoulos/ppi_py/blob/3d1f0c668444907b39bd045cb9dd38e479ce7dd6/ppi_py/ppi.py#L66-L134) | Inspect the corrected mean |
| 3 | [ppi.py](https://github.com/aangelopoulos/ppi_py/blob/3d1f0c668444907b39bd045cb9dd38e479ce7dd6/ppi_py/ppi.py#L135-L229) | Trace weight estimation and uncertainty |

#### How the implementation works

1. Provide Y and Yhat on the audited sample and Yhat_unlabeled on a separate comparable sample. Keep the predictor fixed for this basic design.
2. ppi_mean_ci estimates a coefficient when omitted. The point estimate combines a scaled prediction mean with a labeled residual correction.
3. The routine combines imputation and residual standard errors in quadrature and constructs a normal interval. No generative judge is required. Any learned proxy can still be biased.

#### Code-level implementation pattern

Original illustrative pseudocode based on the reading path above.

```text
# Unweighted sketch with fixed coefficient
estimate = mean(lam * pred_unreviewed) + mean(human - lam * pred_reviewed)
se = hypot(se_mean(lam * pred_unreviewed), se_mean(human - lam * pred_reviewed))
```

#### Evidence and limitations

The test draws biased predictions and checks repeated interval inclusion at five levels with tolerance. It is a synthetic regression check. The interval is asymptotic. Distribution shifts, shared-paper dependence, selective labeling and tiny samples can invalidate a simple analysis. No per-answer certification follows.

#### How I could reuse this

Estimate the proportion of released claims with sufficient evidence. Keep a random audit distinct from the review queue. On a fully labeled pilot, repeatedly hide labels and compare coverage and width against human-only intervals at equal audit budgets. If claims share papers, sample independent paper units and specify whether the estimand is paper- or claim-weighted.

## Cross-project implementation patterns

| Pattern | Projects | Why it works | When to use it | Code references |
|---|---|---|---|---|
| Account for every input | DocETL, VerifierBench | A dropped pair or missing verdict becomes observable | Any queue with skipping, deduplication or retries | [Cursor](https://github.com/ucbepic/docetl/blob/a01389b924eba0958f15a4a1601b44cd3b14c0d6/docetl/operations/resolve.py#L673-L694) · [Receipts](https://github.com/DwanZhang-AI/verifier-suite/blob/5a56b62f38ee65a38aca1623596bd7a9dabb9d41/verifierbench/oneclick/runner/metrics.py#L84-L99) |
| Separate identity from value | LangExtract, VerifierBench | Repeated text and equal answers can still represent different records | Citations, repeated mentions, alternative solutions | [Object identities](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/langextract/resolver.py#L986-L1013) · [Candidate handles](https://github.com/DwanZhang-AI/verifier-suite/blob/5a56b62f38ee65a38aca1623596bd7a9dabb9d41/verifierbench/oneclick/runner/metrics.py#L84-L99) |
| Test a shortcut against a slower reference | LOTUS, τ²-Bench | Disagreement localizes what changed | Plan rewrites or agent replay | [Exhaustive search](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/tests/test_moose_solver.py#L56-L93) · [Reference replay](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/src/tau2/evaluator/evaluator_env.py#L89-L131) |
| Specify allowed changes and preserved state | AppWorld, τ²-Bench | Side effects are measurable even when the response sounds right | Mutating workflows | [Diff checks](https://github.com/StonyBrookNLP/appworld/blob/42b5bcf3cd334fee33f0c37c02070a9f5807add5/guides/developing_new_task_generators.md#L611-L637) · [State checks](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/src/tau2/evaluator/evaluator_env.py#L118-L157) |
| Keep proxy and target distinct | LOTUS, PPI++ | The proxy can save compute while an independent sample measures error | Expensive human annotation | [Teacher labels](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/lotus/early_exit/calibrate.py#L73-L96) · [Residual correction](https://github.com/aangelopoulos/ppi_py/blob/3d1f0c668444907b39bd045cb9dd38e479ce7dd6/ppi_py/ppi.py#L190-L228) |

## Framework integration opportunities

The interfaces below exist. All proposed connections are **INFERRED designs**. No prebuilt integration between these projects was verified.

| Framework and inspected interface | Proposed connection | Guardrail |
|---|---|---|
| [DeepEval BaseMetric](https://github.com/confident-ai/deepeval/blob/aefa74102d0f865919349aff45f8bc67bf97c98b/deepeval/metrics/base_metric.py#L112-L185) · CODE-VERIFIED | Implement `measure` and `a_measure` around one pure claim checker. Set score and reason from its result. | Keep invalid fixtures out of scored examples and report their count. |
| [Ragas SimpleBaseMetric](https://docs.ragas.io/en/stable/references/metrics/?h=contextrelevance) · DOCUMENTED | Expose span recovery and condition preservation as separate metrics through the score/ascore interface. | The documentation was accessible. Current source for this adapter was not verified. |
| [DSPy Evaluate](https://github.com/stanfordnlp/dspy/blob/main/dspy/evaluate/evaluate.py#L175-L195) · CODE-VERIFIED, moving branch | Supply a callable taking example and prediction. Optimize on visible variants. | Keep unseen papers and hidden mutations outside optimization. |
| [DuckDB create_function](https://duckdb.org/docs/2.0/clients/python/function) · DOCUMENTED | Register a deterministic unit conversion check. Join evidence by document version and span ID. | Preserve source units and handle nulls explicitly. |
| [dbt singular data tests](https://docs.getdbt.com/docs/build/data-tests) · DOCUMENTED | Return rows with missing source versions, orphaned evidence or unexplained skipped pairs. | Track completeness separately from semantic agreement. |
| [OpenLineage custom facets](https://openlineage.io/docs/spec/facets/custom-facets/) · DOCUMENTED | Add a versioned facet with ledger URI, source version and verifier version. | Keep claim-level details in the ledger. Lineage alone cannot establish support. |
| [Hypothesis state machines](https://hypothesis.readthedocs.io/en/latest/stateful.html) · DOCUMENTED | Model insert, merge, refill and retry as rules. Assert queue conservation after each step. | Stub the model before introducing nondeterminism. |
| [Z3 programming guide](https://theory.stanford.edu/~nikolaj/programmingz3.html) · DOCUMENTED | Encode normalized bounds and units, then seek a counterexample to a derived inequality. | Audit the translation from prose. A solver checks the encoded formula only. |

## Research-to-production opportunities

### 1. Evidence-aware research QA release check

**Problem.** A correct number can be attached to a different experimental setting. A second paper can support the answer without appearing in the original gold set.

**Proposed design.** Use DE-004 for locations, EV-001 for verifier testing and EV-004 for a separate random audit. Represent each answer as a set of acceptable evidence bundles. Within a bundle, all necessary facts must hold. Across bundles, any complete compatible bundle suffices. Store dataset, split, metric, condition, unit, qualification and source version per fact. A cross-encoder can rank candidate bundles. Keep its score separate from verification.

```mermaid
flowchart TD
  A["Question and candidate answer"] --> B["Rank evidence across papers"]
  B --> C["Resolve spans and conditions"]
  C --> D{"Complete compatible bundle?"}
  D -->|Yes| E["Recompute or check claim"]
  D -->|Unclear| F["Review new evidence"]
  D -->|Contradiction| G["Record conflicting facts"]
  E --> H["Record verdict and evidence IDs"]
  F --> H
  G --> H
  H --> I["Random audit across outcomes"]
```

**Smallest prototype.** Select ten questions whose answers are computed from two quantities. Create six variants each. Keep all variants of a question together when splitting. The following is an invented fixture.

| Variant | Example given a reduction from 50 ms to 40 ms on split A | Expected handling |
|---|---|---|
| Canonical | 20% lower on A | Accept |
| Equivalent units | 0.050 s to 0.040 s on A, 20% lower | Accept |
| Alternate support | Another verified table gives both values on A | Accept |
| Missing qualifier | 20% lower across all splits | Flag overgeneralization |
| Mixed evidence | Baseline from A and final value from B | Reject this derivation |
| Reversed denominator | 25% lower on A | Reject arithmetic |

**Measurement.** Compare an exact citation-ID rule, a ranking threshold and a full-bundle rule on identical candidates. Report accepted valid alternatives, accepted invalid variants, unresolved cases, review minutes and retrieval misses. Count abstentions in the denominator. The 60 variants are clustered within ten questions. Use this pilot to find defects, not to certify production reliability.

**Missing component.** An adjudication policy for contradictory studies, newly discovered evidence and questions whose wording genuinely permits multiple scopes. Keep unknown evidence reviewable rather than permanently labeling it false.

### 2. Reconciliation pipeline with auditable compute savings

**Problem.** A cheap matcher may lose customer or meter links before expensive checks begin. Combine DE-001 for order and routing, DE-003 for candidate accounting and EV-002 for protected-state assertions. Start with two small anonymized exports, duplicate identifiers and a known mapping. Write proposed links to a staging table only.

**Measure** blocking recall, comparison coverage, false merges, calls per accepted match and unrelated writes. Compare against exhaustive matching on the small fixture. Keep records for one building together in the holdout. The missing piece is a business rule for which identifiers can be shared across tenants. Treat ambiguous links as review cases.

### 3. Regression testing for an agent that corrects billing drafts

**Problem.** A successful final draft can hide unauthorized intermediate edits. Combine EV-003 replay with EV-002 diffs and EV-001 adversarial variants. Build one disposable database, two tenants and three traces covering normal completion, retry and an edit to the wrong tenant followed by reversal. Evaluate both final state and event history.

**Measure** accepted recoveries, detected forbidden writes and broken reference fixtures. The missing component is a trustworthy event log with stable identities and a policy defining permissible intermediate actions.

## Prioritized reading and experimentation queue

### P0 · Inspect immediately

1. **EV-001** · [metrics.py](https://github.com/DwanZhang-AI/verifier-suite/blob/5a56b62f38ee65a38aca1623596bd7a9dabb9d41/verifierbench/oneclick/runner/metrics.py#L116-L139) · Work through accept-all, reject-all and abstain-all by hand.
2. **DE-004** · [resolver_test.py](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/tests/resolver_test.py#L2577-L2640) · Put the same number in two different settings.
3. **DE-003** · [test_op_edge_cases.py](https://github.com/ucbepic/docetl/blob/a01389b924eba0958f15a4a1601b44cd3b14c0d6/tests/test_op_edge_cases.py#L108-L149) · Trace the late pair through a refill.
4. **DE-001** · [test_moose_solver.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/tests/test_moose_solver.py#L56-L101) · Check the optimizer against a small exhaustive reference.

### P1 · Study next

1. **EV-002** · [developing_new_task_generators.md](https://github.com/StonyBrookNLP/appworld/blob/42b5bcf3cd334fee33f0c37c02070a9f5807add5/guides/developing_new_task_generators.md#L600-L646) · Write a forbidden-change assertion.
2. **EV-003** · [test_environment.py](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/tests/test_environment.py#L595-L650) · Compare recovery with an invalid-only attempt.
3. **EV-004** · [test_mean.py](https://github.com/aangelopoulos/ppi_py/blob/3d1f0c668444907b39bd045cb9dd38e479ce7dd6/tests/test_mean.py#L16-L30) · Design the human sampling frame before choosing the estimator.

### P2 · Monitor

1. **DE-002** · [test_early_exit.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/tests/test_early_exit.py#L105-L214) · Prioritize only after local inference is a measured bottleneck.
2. **RAPTOR** · [Paper and abstract](https://arxiv.org/abs/2612.26961) · Look for released workloads, model budgets and reproducible search traces before comparing it with DE-001.

## Changes since previous research run

Baseline only. The October verifier release and December LOTUS and DocETL changes are dated technical events. No prior recommendation was available to reassess. For the next run, compare the pinned revisions below, changes to tests and measured behavior. A fresh README timestamp alone should not trigger another entry.

## Open research questions

- How many false rejections come from incomplete evidence retrieval versus a verifier that rejects a complete alternative bundle? Replay each failure with manually supplied evidence to separate them.
- Can a model-calibrated plan preserve human-defined recall when near-duplicate documents shift the distribution? Compare topic-held-out and random-row splits.
- Which state differences can safely be ignored? Test canonicalization against deliberately changed tenant IDs as well as harmless generated IDs.
- How much does uncertainty widen when auditing whole papers instead of treating claims as independent? Define the sampling unit before reporting an interval.
- Can a generated verifier overfit the mutation generator? Hold back entire mutation families and collect examples written independently.

## References

### Data engineering

- **DE-001** [lotus-data/lotus](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/README.md) · [optimizer.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/lotus/ast/optimizer/moose/optimizer.py#L282-L353) · [2026-12-18 · Joint planning and early exit](https://github.com/lotus-data/lotus/commit/b85154d3d58f24fc303d434b830ff6e80d76950e)
- **DE-002** [lotus-data/lotus](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/README.md) · [filter.py](https://github.com/lotus-data/lotus/blob/b85154d3d58f24fc303d434b830ff6e80d76950e/lotus/early_exit/filter.py#L16-L110) · [2026-12-18 · Joint planning and early exit](https://github.com/lotus-data/lotus/commit/b85154d3d58f24fc303d434b830ff6e80d76950e)
- **DE-003** [ucbepic/docetl](https://github.com/ucbepic/docetl/blob/a01389b924eba0958f15a4a1601b44cd3b14c0d6/README.md) · [resolve.py](https://github.com/ucbepic/docetl/blob/a01389b924eba0958f15a4a1601b44cd3b14c0d6/docetl/operations/resolve.py#L199-L270) · [2026-12-18 · Refill correction](https://github.com/ucbepic/docetl/commit/303b20828e5715ea7c39016cbbd019e617068072)
- **DE-004** [google/langextract](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/README.md) · [resolver.py](https://github.com/google/langextract/blob/0c2cd083f42a4ea5a38fdf6b135eca5e405cc271/langextract/resolver.py#L983-L1084) · [2026-07-02 · Monotonic occurrence alignment](https://github.com/google/langextract/commit/0dff5479aa51934c7d5833a7c38e2a5abba4e0c2)
- [Agent-Driven Optimization for Semantic Query Plans](https://arxiv.org/abs/2612.26961) · paper-only watch item.

### Evaluation and statistical inference

- **EV-001** [DwanZhang-AI/verifier-suite](https://github.com/DwanZhang-AI/verifier-suite/blob/5a56b62f38ee65a38aca1623596bd7a9dabb9d41/README.md) · [metrics.py](https://github.com/DwanZhang-AI/verifier-suite/blob/5a56b62f38ee65a38aca1623596bd7a9dabb9d41/verifierbench/oneclick/runner/metrics.py#L84-L115) · [Paper](https://arxiv.org/abs/2610.28679) · [2026-10-22 · Initial code release](https://github.com/DwanZhang-AI/verifier-suite/commit/5a56b62f38ee65a38aca1623596bd7a9dabb9d41)
- **EV-002** [StonyBrookNLP/appworld](https://github.com/StonyBrookNLP/appworld/blob/42b5bcf3cd334fee33f0c37c02070a9f5807add5/README.md) · [evaluator.py](https://github.com/StonyBrookNLP/appworld/blob/42b5bcf3cd334fee33f0c37c02070a9f5807add5/src/appworld/evaluator.py#L452-L510) · [Paper](https://arxiv.org/abs/2407.18901) · [2026-09-03 · MCP 2.x support in surrounding project](https://github.com/StonyBrookNLP/appworld/commit/4ac5dd45d15a725fae10277b5b6e09ae0d3009e8)
- **EV-003** [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/README.md) · [evaluator_env.py](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/src/tau2/evaluator/evaluator_env.py#L47-L117) · [Paper](https://arxiv.org/abs/2506.07982) · [2026-07-13 · Full-duplex rescoring fix](https://github.com/sierra-research/tau2-bench/commit/bbccfc0c4e03b860becd8abdc1c3b2a78fef76fc)
- **EV-004** [aangelopoulos/ppi_py](https://github.com/aangelopoulos/ppi_py/blob/3d1f0c668444907b39bd045cb9dd38e479ce7dd6/README.md) · [ppi.py](https://github.com/aangelopoulos/ppi_py/blob/3d1f0c668444907b39bd045cb9dd38e479ce7dd6/ppi_py/ppi.py#L66-L134) · [Paper](https://arxiv.org/abs/2311.01453) · [2025-09-05 · Predict-Then-Debias addition in surrounding library](https://github.com/aangelopoulos/ppi_py/commit/35d13da5496e56f17093f168d21cafe9aa98ff3a)

### Integration references

The framework table above links directly to the eight extension points. Source links use immutable GitHub revisions except the marked DSPy branch. Documentation links may evolve. All sources accessed 20 December 2026.

