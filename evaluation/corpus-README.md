# v0.9 — Knowledge base coverage and Markdown-aware chunking

## Why

In v0.8, the question about EKS deployment retrieved the expected EKS fundamentals
chunk but the corpus lacked a complete deployment workflow. A correct ranking
cannot retrieve information that is not present. In addition, the legacy chunker
flattened long sections into words, splitting sentences and Markdown syntax, and
sometimes indexed heading-only chunks.

This milestone separates the change in chunking from the change in coverage.

| Variant | Contents | Chunking | Location |
|---|---|---|---|
| v0.8 (default) | Original 29 files | Legacy checked-in artifacts | data/faiss_metadata.json, data/faiss_index.bin |
| v0.9-markdown | Original 29 files | Markdown ATX v1 | data/corpora/v0.9-markdown/ |
| v0.9-expanded | Original 29 files + EKS deployment guide | Markdown ATX v1 | data/corpora/v0.9-expanded/ |

The original evaluators, generator and prompts remain available; v0.8 artifact
files, dataset files and replay results are not rebuilt or replaced. The baseline
is defined by the checked-in artifacts, not by the current Markdown folder.

## Implementation

- [Markdown chunker](../agent/markdown_chunker.py): parse ATX headings, carry
  parent heading paths into content, keep whole paragraphs and fenced code blocks
  rather than flattening them; remove heading-only chunks and horizontal rules.
  A target of 180 whitespace-delimited words (including headings) is soft:
  oversized indivisible blocks can exceed it. Word count is not token count.
  This is deliberately a small parser, not a full Markdown AST; Setext headings,
  nested list semantics and arbitrary HTML are not completely supported.
- [EKS deployment guide](../knowledge_base/kubernetes/eks-deployment.md):
  operator responsibilities, image build, ECR publishing, cluster access,
  workload manifests, rollout verification and troubleshooting. No EKS deployment
  was performed during this milestone. The new guide uses official documentation
  to clarify managed node group updates; the original notes are kept unchanged
  for the controlled experiment (they may contain other stale or simplified facts).
- [Corpus builder](../build_corpus.py): deterministic source ordering, local
  metadata, explicit evidence anchors, manifest and versioned datasets. The
  manifest stores file hashes, index identity, candidate settings and label input
  hashes. Candidate artifacts are excluded from Git.
- [Corpus selection](../agent/corpus.py): RAG_CORPUS chooses the artifact set.
  Metadata, index and datasets are checked against the manifest. A metadata-only
  candidate supports offline BM25 before embeddings are built. Candidate indexes
  are not silently substituted with old indexes.
- [Evidence anchors](corpus_labels_v0_9.json): each original question is retained
  verbatim, with a passage anchor inspected in the source material. An anchor
  must identify exactly one candidate chunk; missing or ambiguous anchors stop
  preparation. This does not prove that a single label exhausts all relevant
  evidence. Re-label when the source changes, never copy old numeric IDs.
- [EKS retrieval questions](retrieval_eks_v0_9.json): four targeted diagnostic
  cases, not an independent held-out test. They are evaluated separately.
  In expanded generation labels the original gen_partial_001 ID and question
  remain, but category changes to answerable and the reference/expected evidence
  are updated; the other eight questions retain their categories and references.

## Step 1: offline preparation

From repository root in the existing virtual environment:

```bash
python -m unittest discover -s tests -v
python build_corpus.py --variant v0.9-markdown
python build_corpus.py --variant v0.9-expanded
```

Each command prepares a new directory. It refuses to overwrite an existing
candidate. If intentionally rebuilding, first move that candidate directory to a
new backup location and then run the preparation command again. Don't delete or
rebuild data/faiss_metadata.json or data/faiss_index.bin for this experiment.

## Step 2: offline lexical comparison

```bash
RAG_CORPUS=v0.8 python evaluate_retrieval.py --retriever bm25
RAG_CORPUS=v0.9-markdown python evaluate_retrieval.py --retriever bm25
RAG_CORPUS=v0.9-expanded python evaluate_retrieval.py --retriever bm25
RAG_CORPUS=v0.9-expanded python evaluate_retrieval.py --retriever bm25 --dataset evaluation/retrieval_eks.json
```

For the 6-question holdout, repeat with
`--dataset evaluation/retrieval_holdout.json` for each variant. Candidate mode
resolves these logical dataset names to its own manifest-verified files.
Historical replay only works with the baseline:
`RAG_CORPUS=v0.8 python evaluate_retrieval.py --replay`.

Offline results on the captured repository at 137f217:

| Metric | v0.8 | Markdown only | Markdown + EKS |
|---|---:|---:|---:|
| Chunks | 125 | 96 | 104 |
| Minimum chunk words | 1 | 28 | 28 |
| Average chunk words | 53.7 | 72.4 | 75.8 |
| Original 12 Hit@1 | 83.33% | 83.33% | 83.33% |
| Original 12 Hit@3 | 91.67% | 91.67% | 91.67% |
| Original 12 MRR@3 | 0.8750 | 0.8750 | 0.8750 |
| Holdout 6 Hit@3 | 100% | 100% | 100% |
| Holdout 6 MRR@3 | 1.0000 | 1.0000 | 1.0000 |
| New EKS 4 Hit@1 / Hit@3 | N/A | N/A | 100% / 100% |

For the original EKS generation question, BM25 retrieved the fundamentals chunk
at rank 2 in the baseline and Markdown-only variants. In the expanded variant,
the appropriately relabeled EKS workflow summary reached rank 1. These are
measured local retrieval results — not evidence of improved answer accuracy.
Because labels are passage-based and boundaries changed, the hit metrics reflect
the revised labeling granularity. The EKS set was written for the new guide.

## Step 3: live dense index and retrieval comparison

Only proceed when the offline results are satisfactory. This makes paid Titan
embedding requests; the initial expanded build makes 104 logical requests before
SDK retries. The separate Markdown-only dense build makes 96 if you choose to
isolate the chunking change for FAISS as well. We do not require both immediately.

```bash
python build_corpus.py --variant v0.9-expanded --embed
RAG_CORPUS=v0.9-expanded python evaluate_retrieval.py --retriever all --output v09-retrieval-expanded.json
RAG_CORPUS=v0.9-expanded python evaluate_retrieval.py --retriever all --dataset evaluation/retrieval_holdout.json --output v09-holdout-expanded.json
RAG_CORPUS=v0.9-expanded python evaluate_retrieval.py --retriever all --dataset evaluation/retrieval_eks.json --output v09-eks-expanded.json
```

The builder uses Titan V2, 1024 dimensions, normalizes nonzero finite vectors
and writes a FlatIP index. It publishes the updated manifest after building the
index; interrupted runs with no index digest cannot be loaded as dense indexes.
The local lock prevents concurrent embedding of the same candidate. If a process
is killed and leaves a lock, verify no build is running before removing the
candidate's stale lock. Replaying v0.6 ranks against new chunks is invalid.

## Step 4: focus on the EKS generation gap

```bash
RAG_CORPUS=v0.9-expanded python evaluate_generation.py --retriever all --ids gen_partial_001 --output v09-eks-generation.json
```

Inspect exact contexts and answers for the workflow, permissions, verification
and grounding. This makes one query embedding and up to three generation calls
(before retries). Compare the actual answer and captured context to v0.8. The
new reference now expects an answer rather than an abstention. Do not directly
compare the aggregate generation metrics across categories without distinguishing
that changed case. The six originally answerable cases and two unknowns can
be rerun on the expanded corpus if needed. No additional judge tuning is required.
Any reused automated judge remains experimental, per the v0.8 report.

## Step 5: application smoke test and rollback

```bash
RAG_CORPUS=v0.9-expanded streamlit run streamlit_app.py
```

Open AI Notes Assistant. The corpus caption identifies the selected variant.
BM25 can be used even before the dense index build; untick generation for an
entirely local search. To use the baseline again, restart with
`RAG_CORPUS=v0.8 streamlit run streamlit_app.py`.

## Step 6: recorded live retrieval and generation validation

On 31 December 2026 the expanded corpus was evaluated using the original
12 questions, six holdout questions, four new EKS diagnostic questions,
the reclassified EKS generation question, and both unanswerable generation
questions. The [benchmark snapshot](corpus_benchmark_v0_9.json) records
the supplied console results and summaries of the three raw JSON reports.
The raw reports share the same metadata SHA-256, Titan embedding model,
104 chunks and Markdown ATX chunker. Original reports are retained locally;
the snapshot is not a substitute for the full captured contexts and answers.

### Live retrieval comparison (original 12 questions)

The v0.7 live baseline used 10 candidates per retriever and RRF constant 60,
as does v0.9-expanded. Compare live with live, not a three-candidate replay.
The question texts are unchanged but passage labels have been remapped.

| Method | Original Hit@1 | Expanded Hit@1 | Original Hit@3 | Expanded Hit@3 | Original MRR@3 | Expanded MRR@3 |
|---|---:|---:|---:|---:|---:|---:|
| FAISS | 75.00% | 75.00% | 83.33% | 91.67% | 0.7778 | 0.8333 |
| BM25 | 83.33% | 83.33% | 91.67% | 91.67% | 0.8750 | 0.8750 |
| Hybrid | 75.00% | 91.67% | 91.67% | 100.00% | 0.8194 | 0.9444 |

Expanded mean retrieval latency: FAISS 1.327847 s, BM25 0.000341 s,
hybrid 1.328248 s. These single-run timings include the remote query embedding
where required, not answer generation; they do not prove a speedup.

The NAT gateway target moves from a dense miss at top three to rank one.
For the EFS question, FAISS ranks the intended chunk second and hybrid first.
The GPU target is absent from the ten FAISS candidates but BM25 finds it
first and hybrid now includes it at rank three. State locking is dense rank
one, BM25 rank five, and hybrid rank one. BM25 metrics are unchanged.
Hybrid therefore recovers every original target within three, including
complementary dense/lexical misses. The original questions motivated earlier
diagnostics; this is not independent validation.

### Four new EKS retrieval questions

| Method | Hit@1 | Hit@3 | MRR@3 | Mean retrieval seconds |
|---|---:|---:|---:|---:|
| FAISS | 100% (4/4) | 100% | 1.0000 | 1.461244 |
| BM25 | 100% (4/4) | 100% | 1.0000 | 0.000491 |
| Hybrid | 100% (4/4) | 100% | 1.0000 | 1.461803 |

All three methods rank the relevant new EKS guide section first for
ECR publishing (chunk 2), kubeconfig (3), rollout/logs (6) and Deployment/Service
objects (4). These are four targeted diagnostic cases written for the guide,
not an independent generalization estimate.

### Live holdout comparison (six questions)

The v0.7 live run used the same original 125-chunk metadata retained as the
v0.8 baseline. Both runs used 10 candidates per retriever, RRF constant 60 and
a final cutoff of three. Evidence labels were remapped after rechunking.

| Metric | Method | Original corpus (v0.7 live) | v0.9-expanded |
|---|---|---:|---:|
| Hit@1 | FAISS | 83.33% (5/6) | 66.67% (4/6) |
| Hit@1 | BM25 | 100% (6/6) | 100% (6/6) |
| Hit@1 | Hybrid | 100% (6/6) | 66.67% (4/6) |
| Hit@3 | FAISS | 100% | 100% |
| Hit@3 | BM25 | 100% | 100% |
| Hit@3 | Hybrid | 100% | 100% |
| MRR@3 | FAISS | 0.8889 | 0.8333 |
| MRR@3 | BM25 | 1.0000 | 1.0000 |
| MRR@3 | Hybrid | 1.0000 | 0.8333 |

Current mean retrieval latency: FAISS 1.539160 s, BM25 0.000254 s,
Hybrid 1.539451 s. BM25 does not need the remote query embedding; the tiny
local latency should not be treated as an end-to-end answering time.
All 18 method/question combinations recovered the intended evidence within
the top three. This is a top-three retention result, not an overall ranking
improvement: FAISS and hybrid each lost first-position matches versus the
original run.

The SNS fan-out and Terraform init questions both ranked their remapped
intended chunk second for FAISS and hybrid, but first for BM25. In both
hybrid results the top two displayed RRF scores are tied at 0.032522 (rounded).
RRF can tie when the two input rankings agree on the candidates but swap
their positions. A candidate reranker is a natural next experiment; it must
be compared against the existing ranker on these examples and a wider set.

### Unknown-question regression (two questions, three retrievers)

| Unknown topic | FAISS | BM25 | Hybrid |
|---|---|---|---|
| Apache Airflow scheduler HA | Appropriate abstention | Appropriate abstention | Appropriate abstention |
| Kafka Connect distributed workers / offset topics | Appropriate abstention | Appropriate abstention | Appropriate abstention |

All 6/6 generated answers explicitly acknowledged insufficient notes and
did not invent the requested configuration. This preserves the v0.8 reviewed
behavior on these two questions. Evidence and lexical concept coverage are
N/A for these cases. This is manual/assistant-assisted reading of the captured
answers, not a judge score or a general hallucination rate.

### EKS generation: one question, three answers

The original EKS question, gen_partial_001, changes from partially_answerable
to answerable because the new guide contains the workflow. The model is still
Nova Lite and the context budget is still three. Every method retrieves guide
chunks 0 (workflow summary), 1 (image build), and 7 (operations), in differing
order. The expected evidence label is chunk 0 alone.

| Method | Labeled evidence | Lexical concepts | End-to-end seconds |
|---|---:|---:|---:|
| FAISS | 100% (1/1) | 100% (7/7) | 4.247938 |
| BM25 | 100% (1/1) | 85.71% (6/7) | 5.515254 |
| Hybrid | 100% (1/1) | 85.71% (6/7) | 8.772526 |

Manual review of the actual answers and their exact captured contexts:
- The workflow overview is now supported by the notes (build/test, ECR,
  kubeconfig, manifests, verification and rollback). FAISS explicitly explains
  AWS control-plane responsibility; BM25 and hybrid omit it.
- All three generate `docker build -t study-demo:v1.`, losing the space and
  separate build context argument. The retrieved source correctly says
  `docker build -t study-demo:v1 .`.
- The detailed ECR, kubeconfig, workload-manifest and verification sections
  (chunks 2, 3, 4, 5, 6) are not in any of these top-three contexts. BM25 and
  hybrid give specific ECR and kubectl command examples beyond their
  retrieved workflow summary; neither verifies application health by merely
  listing a Service with `kubectl get service`.
- Thus the broad knowledge gap has been addressed, but 100% labeled evidence
  and concept coverage are not proof of fully grounded, executable instructions.
  No live EKS deployment or command execution was performed. Preserve the
  generation caveats; no prompt/metric tuning is needed to close this experiment.

This is a multi-aspect question with only one required evidence label.
For future work, evaluate evidence coverage across the required workflow
sections and test broader context assembly or decomposition; a reranker alone
cannot guarantee all distinct sections fit within three chunks.

### Application smoke test

In the supplied Streamlit screenshots, the same FAISS question about
Kubernetes troubleshooting was run against the original and expanded corpora.

| Corpus | Top result | Cosine score |
|---|---|---:|
| v0.8 | kubernetes/monitoring.md, Chunk 3 (Logging) | 0.335313 |
| v0.9-expanded | kubernetes/eks-deployment.md, Chunk 6 (Verify rollout and troubleshoot) | 0.495527 |

The original answer acknowledged the missing procedure, then offered generic
guidance beyond the notes. The visible expanded answer used concrete rollout,
resource, log and health-check commands drawn from the new guide. The
namespace and resource name were illustrative; the query was broader than
application rollout troubleshooting. The full expanded answer was not visible.
A higher cosine score is not an answer-accuracy percentage, and expansion and
rechunking changed simultaneously in the UI comparison. This is evidence of
working corpus switching and improved grounding for the visible example,
not proof of universal improvement or an actual EKS deployment.

## Decision and release checklist

- Offline regression tests, passage-label checks and historical replay passed
  in the implementation snapshot (32 tests). The user reports running steps
  4–9 and supplied before/after application screenshots.
- The expanded corpus retained all six holdout labels in top three and
  preserved all six reviewed appropriate abstentions. Rank-one trade-offs
  are explicitly recorded rather than tuned away.
- The supplied original-question live, EKS diagnostic and EKS generation
  reports have been reviewed; the retrieval metrics were recomputed from
  recorded ranks. Hybrid reaches 12/12 at top three on original questions and
  all methods reach 4/4 at rank one on EKS diagnostics. Generation still has
  the documented omissions and command error. Keep the original raw reports
  locally; do not rerun solely to capture documentation.
- Keep v0.8 as default and the expanded corpus opt-in; rebuilding or
  evaluating a candidate must not silently replace the baseline.
- Findings and caveats are documented. After local regression checks and review,
  merge feature → dev → main before tagging v0.9. Next proposed milestone:
  candidate reranking (v0.10), with top-one and top-three quality, added latency
  and grounded-answer checks compared on versioned evidence.
