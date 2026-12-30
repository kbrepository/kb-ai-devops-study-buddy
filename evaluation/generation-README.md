# RAG Generation Evaluation — v0.8

## Objective

Measure what happens after retrieval: whether the answer addresses the question,
matches its reference, is supported by the context and handles missing knowledge
honestly. This milestone establishes a **diagnostic baseline**, not a production
quality certification.

The existing corpus, indexed chunks, embedding model and answer-generation prompt
were intentionally left unchanged from v0.7. Future knowledge-base and chunking
improvements can be compared against this baseline.

## Experiment configuration

| Parameter | Setting |
|---|---|
| Live benchmark date | 30 December 2026 |
| Corpus | 125 indexed AWS, Kubernetes and Terraform chunks |
| Embedding model | Amazon Titan Text Embeddings V2, 1024 dimensions |
| Generator | `amazon.nova-lite-v1:0` |
| Experimental judge | `amazon.nova-lite-v1:0` |
| Retriever | FAISS FlatIP, BM25, hybrid (RRF) |
| Final context | Top 3 chunks |
| Candidate depth / RRF constant | 10 / 60 |
| Dataset | [generation_dataset.json](generation_dataset.json) |
| Cases | 6 answerable, 1 partially answerable, 2 unanswerable; 9 questions × 3 methods = 27 cases |

The dataset contains reference answers, expected concepts, labeled evidence and
known gaps. Some questions were reused from retrieval diagnostics, so it is not
an independent held-out test of generalization.

## Implementation

| File | Purpose |
|---|---|
| [agent/rag_evaluator.py](../agent/rag_evaluator.py) | Evidence coverage, phrase matching, context formatting |
| [evaluate_generation.py](../evaluate_generation.py) | Run retrieval and generation, capture actual answer/context and stage timings |
| [judge_generation.py](../judge_generation.py) | Evaluate a saved trace; validate structured judge outputs |
| [summarize_generation.py](../summarize_generation.py) | Summarize scores and completion counts without calling AWS |
| [generation_dashboard.py](../generation_dashboard.py) | Offline Streamlit report viewer |

```text
Question -> FAISS / BM25 / Hybrid -> top 3 chunks -> Nova Lite -> saved answer
                                  |                            |
                                  +---- saved exact context ---+
                                                               |
                                              offline checks + LLM judge
                                                               |
                                              report + developer review
```

Retrieval and answer generation are separate from judging. A saved generation
report lets us evaluate identical answers and context again without re-embedding
the questions or regenerating answers.

### Metrics

- **Labeled evidence coverage:** matched expected chunks / expected chunks.
  Average over the 7 questions with evidence labels. The 2 unanswerable
  questions have no expected evidence, so their value is N/A, not zero.
  A recovered label does not establish that all required knowledge was retrieved.
- **Lexical concept coverage:** the fraction of expected phrases actually matched
  after case/punctuation normalization, averaged over 6 answerable questions.
  This is not semantic correctness: IAM role and IAM roles can mismatch.
- **Correctness, relevance and completeness:** experimental judge scores 0–2
  against the reference and question.
- **Faithfulness:** support of the generated answer in the supplied context.
  A plausible claim can be unsupported, and a supported claim can still be
  wrong if the source is inaccurate. v3 classifies numbered answer lines
  rather than atomic claims and derives a coarse 0–2 score from classified lines.
  Partially supported lines are not fully supported; the 50% score threshold
  is an experimental rubric.
- **Abstention:** whether insufficient context is explicitly acknowledged.
- **Judge completion:** completed/attempted generated answers. Failed judgments
  are not zero quality scores and are excluded from score averages; completion
  is not evidence of semantic correctness.
- **Latency:** retrieval includes embedding requests when required, generation
  includes the Bedrock call, and end-to-end is their sum. Initial index preparation
  and offline judging are excluded from end-to-end serving latency. Judge
  timing includes failed attempts.

## Live benchmark results

All 27 answers were generated. The compact [benchmark record](generation_benchmark_v0_8.json)
contains per-case diagnostic results, stage timings, failure types, provisional
answer-review notes and hashes identifying the original local JSON reports.

| Metric | FAISS | BM25 | Hybrid |
|---|---:|---:|---:|
| Labeled evidence coverage (n=7 per method) | 5/7 (71.43%) | 7/7 (100.00%) | 6/7 (85.71%) |
| Mean lexical concept coverage (n=6 per method) | 63.89% | 80.56% | 63.89% |
| Generated answers | 9/9 | 9/9 | 9/9 |
| Judge completed | 2/9 (22.22%) | 6/9 (66.67%) | 7/9 (77.78%) |
| Mean retrieval latency | 1.2678 s | 0.0004 s | 1.2683 s |
| Mean generation latency | 2.0927 s | 1.7284 s | 2.1003 s |
| Mean end-to-end latency | 3.3605 s | 1.7288 s | 3.3686 s |
| Mean judge latency (all attempts) | 2.1326 s | 1.9919 s | 2.2312 s |

BM25 recovered all labeled evidence and avoided remote query embeddings.
In this run its mean end-to-end latency was about 48.6% lower than FAISS.
These are small-sample application measurements, not production throughput,
cost or universal algorithm rankings.

### Experimental judge scores — not comparable quality measurements

| Metric | FAISS (n=2) | BM25 (n=6) | Hybrid (n=7) |
|---|---:|---:|---:|
| Correctness / 2 | 2.0000 | 2.0000 | 2.0000 |
| Faithfulness / 2 | 0.0000 | 1.3333 | 1.4286 |
| Relevance / 2 | 2.0000 | 2.0000 | 2.0000 |
| Completeness / 2 | 2.0000 | 2.0000 | 2.0000 |
| Completed answers flagged for grounding issues | 0/2 | 0/6 | 0/7 |

Of 27 evaluations, 15 completed (55.56%), 10 failed structured-response
validation and 2 failed to connect to the Bedrock endpoint. The three EKS
evaluations failed validation. The only two completed FAISS judgments were
unanswerable questions that the model incorrectly labeled as missing abstention.
All six valid abstentions across the three retrievers were misclassified in
the structured result, even though the explanations recognized the missing
knowledge. Thus zero flagged claims is **not** evidence that no unsupported
claims were generated. Do not use these score means to rank methods.

## Contextual review of generated answers

The following is a qualitative, assistant-assisted inspection of the saved
answers against the captured context and reference. It is not an independently
calibrated human scorecard or verification against current official documentation.

| Question | FAISS | BM25 | Hybrid |
|---|---|---|---|
| EC2 securely accesses S3 | Core answer grounded | Core answer grounded | Core answer grounded |
| Private subnet outbound internet | Wrong service (endpoint) | NAT Gateway grounded | NAT Gateway grounded |
| Shared EFS filesystem | Correct service; omits autoscaling | Core answer grounded | Core answer grounded |
| Liveness vs readiness probes | Core answer grounded | Core answer grounded | Core answer grounded |
| Dedicated GPU nodes | Correct mechanism; unsupported commands | Taints/tolerations grounded | Incorrect affinity-based recommendation |
| Terraform replacement lifecycle | Core answer grounded | Core answer grounded | Core answer grounded |
| EKS management and deployment | Unsupported workflow; no gap acknowledgment | Unsupported workflow; conflates ECS task definitions with EKS | Some deployment evidence; unsupported steps and no gap acknowledgment |
| Airflow scheduler HA | Appropriate abstention | Appropriate abstention | Appropriate abstention |
| Kafka Connect distributed workers | Appropriate abstention | Appropriate abstention | Appropriate abstention |

Core-answer labels do not imply every claim or all source material is correct.
No overall human-scored accuracy percentage is claimed.

### Failure analysis

1. **NAT Gateway:** FAISS missed the expected chunk and recommended a VPC endpoint;
   BM25 and hybrid recovered the NAT Gateway context and gave the intended answer.
2. **GPU workloads:** FAISS missed the detailed taints/tolerations chunk but
   generated a plausible, partly ungrounded answer. Hybrid missed it and gave
   an incorrect configuration. BM25 retrieved that chunk and used it.
3. **EKS deployment:** all three recovered the expected EKS fundamentals chunk,
   yet none explicitly acknowledged the incomplete end-to-end deployment
   procedure. Hybrid also recovered a Deployment example, which grounded part
   of its answer; its Docker/ECR and other instructions still exceeded context.
   BM25 retrieved an ECS chunk and mixed ECS terminology into an EKS answer.
   This is a corpus coverage and grounding issue, not merely a ranking failure.
4. **Unanswerable questions:** all 6 outputs appropriately abstained (2/2 for
   each method), despite the judge returning `missing` for all 6.

## LLM-as-a-Judge experiments

Three calibration questions (EC2/S3, EKS deployment, Airflow) used the same
saved answers and context for all revisions.

| Version | Approach | Structurally completed | Mean judge latency | Finding |
|---|---|---:|---:|---|
| v1 | Holistic 0–2 scores | 3/3 | 1.85 s | Incorrectly approved EKS grounding and claimed a gap acknowledgment that was absent |
| v2 | Claim extraction + exact evidence quotation | 0/3 | 2.76 s | EKS raw output flagged 11/23 extracted claims as unsupported, but citation validation failed; unvalidated counts |
| v3 | Numbered answer/context lines + ID validation | 2/3 | 2.55 s | EKS invalid line ID; Airflow explanation recognized abstention but structured gap IDs were empty |

v3 validates existence and coverage of identifiers and calculates faithfulness
from classified lines. It does not prove that evidence entails the claim or
that the model classified all substantive content correctly. One model was
used as both generator and judge, which may introduce correlated errors.
Three calibration cases are insufficient to establish reliability.

**Decision:** freeze the v3 experimental judge for this milestone. Preserve the
failed outputs and the distinction between structural validity and semantic
quality. Do not report a successful automated evaluation as proof of grounding.
Later work can use an independently calibrated judge, human-labeled samples
and more robust claim-level evaluation.

## Reproduce

From the repository root in the configured virtual environment:

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v

# Three calibration cases (live; choose new filenames if they already exist).
python evaluate_generation.py --retriever faiss \
  --ids gen_aws_001 gen_partial_001 gen_unknown_001 \
  --output generation-baseline.json
python judge_generation.py generation-baseline.json \
  --output generation-baseline-judged-v3.json

# Full live comparison (up to 63 logical requests, before SDK retries).
python evaluate_generation.py --retriever all --output generation-comparison.json
python judge_generation.py generation-comparison.json \
  --output generation-comparison-judged.json

# Offline analysis; no Bedrock calls.
python summarize_generation.py generation-comparison-judged.json
streamlit run generation_dashboard.py
```

Upload the judged report to the dashboard and select a question to inspect the
answers, context, deterministic diagnostics and experimental judge status.
The 9-question all-method run shares 9 query embeddings, makes up to 27
generation calls, and up to 27 judge calls. Existing raw baseline/comparison
reports are local run artifacts, not required to start the main app. Keep them
securely for reproducibility; review source content before publishing raw
traces. The compact benchmark record is provided for versioned documentation.

## Decision and next milestone

Keep all three retrieval methods and the existing FAISS UI default. BM25 is a
strong lightweight option for this corpus, not universally superior.
Measure with representative queries, latency, grounding and operating costs
before choosing a default.

Proposed v0.9 work: close identified knowledge coverage gaps (including EKS
deployment), preserve Markdown headings and meaningful sections during chunking,
version/rebuild indexes and evidence labels, and rerun comparable baselines
without silently changing the test assumptions. Revisit reranking, managed
knowledge bases and AI agents after validating these improvements.

See the [retrieval evaluation](README.md) and
[interactive handbook chapter](https://kbrepository.github.io/kb-ai-devops-study-buddy/interview-handbook/#generation).
