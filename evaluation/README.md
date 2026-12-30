# RAG Retrieval Evaluation

## Objective

Evaluate and compare three retrieval strategies implemented in the
KB AI DevOps Study Buddy project:

- FAISS — Semantic vector retrieval
- BM25 — Lexical retrieval
- Hybrid Retrieval — FAISS + BM25 using Reciprocal Rank Fusion (RRF)

The objective is to understand retrieval quality, ranking behavior,
latency and the trade-offs involved in selecting a retrieval strategy
for a RAG application.

---

## 1. Experiment Configuration

| Parameter | Value |
|---|---|
| Knowledge base | AWS, Kubernetes and Terraform |
| Total indexed chunks | 125 |
| Embedding model | Amazon Titan Text Embeddings V2 |
| Embedding dimensions | 1024 |
| Vector index | FAISS IndexFlatIP |
| Similarity metric | Cosine similarity |
| Lexical retrieval | Custom Python BM25 |
| BM25 k1 | 1.5 |
| BM25 b | 0.75 |
| Hybrid fusion algorithm | Reciprocal Rank Fusion |
| RRF constant | 60 |
| Candidates per retriever (live) | 10 |
| Final retrieved context | Top 3 chunks |
| Original evaluation questions | 12 |
| Holdout evaluation questions | 6 |
| Total evaluation questions | 18 |

All three retrieval methods operate on the same chunks stored in
[`data/faiss_metadata.json`](../data/faiss_metadata.json).

---

## 2. Evaluation Dataset

Two datasets are maintained:

| Dataset | Questions | Purpose |
|---|---:|---|
| retrieval_dataset.json | 12 | Original retrieval evaluation |
| retrieval_holdout.json | 6 | Evaluate additional questions |
| **Total** | **18** | Combined retrieval analysis |

Each question has an expected source and chunk ID.

Example:

```json
{
    "id": "aws_001",
    "question": "How should EC2 securely access S3?",
    "expected_source": "aws/iam.md",
    "expected_chunk_id": 1
}
```

Dataset files:

- [Original evaluation dataset](retrieval_dataset.json)
- [Holdout evaluation dataset](retrieval_holdout.json)

A different retrieved chunk may also contain relevant information.
These metrics measure recovery of the labeled evidence rather than
every possible relevant chunk or generated answer correctness.

---

## 3. Evaluation Metrics

### Hit@1

Percentage of questions for which the expected chunk appears at rank 1.

### Hit@3

Percentage of questions for which the expected chunk appears within
the first three results.

### Mean Reciprocal Rank (MRR@3)

Measures how highly the expected chunk is ranked.

| Matching rank | Reciprocal rank |
|---:|---:|
| 1 | 1.0000 |
| 2 | 0.5000 |
| 3 | 0.3333 |
| Outside top 3 | 0.0000 |

MRR@3 is the average reciprocal rank across all evaluation questions.

### Retrieval Latency

Average time required to retrieve relevant chunks.

Live evaluation timings exclude initial index loading and BM25
index construction. They include query embedding generation for FAISS
and hybrid retrieval.

LLM answer generation is excluded from retrieval latency.

---

## 4. Retrieval Baseline — v0.6

The previous milestone established FAISS exact vector retrieval as the
evaluation baseline.

Release: [v0.6-rag-retrieval-baseline](https://github.com/kbrepository/kb-ai-devops-study-buddy/tree/v0.6-rag-retrieval-baseline)

| Metric | FAISS |
|---|---:|
| Evaluation questions | 12 |
| Hit@1 | 75.00% |
| Hit@3 | 83.33% |
| MRR@3 | 0.7778 |
| Average retrieval latency | 1.5145s |

Three interesting retrieval failures were identified:

| Question | Expected chunk rank |
|---|---:|
| Outbound internet access from private subnet | 4 |
| Shared filesystem across availability zones | 3 |
| Dedicated Kubernetes nodes for GPU workloads | 36 |

These results motivated the implementation of BM25 and hybrid retrieval.

The historical latency should not be directly compared with the updated
evaluation script because the earlier implementation loaded the FAISS
index for each question.

---

## 5. Offline Replay Experiment

Before running live comparisons, recorded FAISS rankings from v0.6
were reused to evaluate BM25 and Reciprocal Rank Fusion.

The replay fixture is available in:

[faiss_v0_6.json](faiss_v0_6.json)

All 12 questions have three recorded FAISS results.
Three selected failure cases have ten recorded results each.

### Results — Three Candidates per Retriever

| Method | Hit@1 | Hit@3 | MRR@3 |
|---|---:|---:|---:|
| FAISS (recorded) | 75.00% | 83.33% | 0.7778 |
| BM25 | 83.33% | 91.67% | 0.8750 |
| Hybrid | 75.00% | 100.00% | 0.8611 |

The offline replay demonstrated that hybrid retrieval could recover
both FAISS top-three misses under this configuration.

Replay results do not represent a fresh Bedrock benchmark and
do not include live FAISS latency measurements.

---

## 6. Live Retrieval Evaluation — v0.7

Evaluation date: 23 December 2026

The live experiment uses Amazon Titan query embeddings and the
existing FAISS index, together with locally computed BM25 rankings.

Configuration:

- Candidates per retriever: 10
- Final context size: 3
- RRF constant: 60

### Experiment A — Original 12 Questions

Command:

```bash
python evaluate_retrieval.py --retriever all
```

Results:

| Method | Hit@1 | Hit@3 | MRR@3 | Average retrieval time |
|---|---:|---:|---:|---:|
| FAISS | 75.00% | 83.33% | 0.7778 | 1.458350s |
| BM25 | 83.33% | 91.67% | 0.8750 | 0.000257s |
| Hybrid | 75.00% | 91.67% | 0.8194 | 1.458665s |

Observations:

- FAISS retrieved the expected chunk within the top three for
  10 out of 12 questions.
- BM25 and hybrid retrieved the expected chunk within the top three
  for 11 out of 12 questions.
- BM25 achieved the highest Hit@1 and MRR@3.
- Hybrid improved upon the original FAISS retrieval baseline.
- Hybrid did not outperform BM25 on this dataset.
- BM25 avoided the remote embedding request during retrieval.

### Experiment B — Holdout Dataset (6 Questions)

Command:

```bash
python evaluate_retrieval.py \
  --retriever all \
  --dataset evaluation/retrieval_holdout.json
```

Results:

| Method | Hit@1 | Hit@3 | MRR@3 | Average retrieval time |
|---|---:|---:|---:|---:|
| FAISS | 83.33% | 100.00% | 0.8889 | 1.539494s |
| BM25 | 100.00% | 100.00% | 1.0000 | 0.000397s |
| Hybrid | 100.00% | 100.00% | 1.0000 | 1.539972s |

Observations:

- All three methods successfully retrieved the expected chunks
  within the top three.
- BM25 and hybrid ranked every expected chunk first.
- FAISS ranked the Kubernetes DaemonSet chunk third, while
  BM25 and hybrid ranked it first.

### Combined Evaluation — All 18 Questions

| Method | Hit@1 | Hit@3 | MRR@3 |
|---|---:|---:|---:|
| FAISS | 14/18 (77.78%) | 16/18 (88.89%) | 0.8148 |
| BM25 | 16/18 (88.89%) | 17/18 (94.44%) | 0.9167 |
| Hybrid | 15/18 (83.33%) | 17/18 (94.44%) | 0.8796 |

Combined metrics are weighted by the number of questions in each
dataset.

BM25 achieved the highest Hit@1 and MRR@3 in the combined experiment.

BM25 and hybrid achieved the same Hit@3.

These results describe the current small, technical knowledge base.
They should not be generalized to larger or differently structured
document collections without additional evaluation.

---

## 7. Retrieval Failure Analysis

| Scenario | FAISS rank | BM25 rank | Hybrid rank |
|---|---:|---:|---:|
| NAT Gateway | 4 | 1 | 2 |
| EFS shared filesystem | 3 | 1 | 1 |
| Dedicated GPU workloads | 36* | 1 | 4 |
| Terraform state | 1 | 2 | 1 |
| Terraform state locking | 1 | 6 | 3 |
| Kubernetes DaemonSet | 3 | 1 | 1 |

*GPU rank 36 was established in the earlier full-index FAISS diagnostic.
The live comparison searches ten candidates per retriever, so the
FAISS target was outside its candidate list.

### Case 1 — NAT Gateway

FAISS retrieved related AWS networking information, but the expected
NAT Gateway chunk was ranked fourth.

BM25 ranked the expected chunk first due to strong lexical matches.

Hybrid improved the expected chunk's position from fourth to second.

### Case 2 — Terraform State Locking

FAISS ranked the correct state locking chunk first.

BM25 ranked it sixth because the query used terminology that differed
from the relevant knowledge base content.

Hybrid recovered the expected chunk within the top three, but moved
it below its original FAISS position.

### Case 3 — GPU Workloads

FAISS ranked the taints and tolerations chunk 36th in the earlier
full-index search.

BM25 ranked the expected chunk first because terms such as GPU,
nodes and workloads appeared in the relevant content.

However, hybrid ranked the target fourth when using ten candidates
per retriever.

Several competing chunks appeared in both ranked lists and received
two RRF contributions, while the expected chunk appeared only in BM25.

This demonstrates that rank fusion can improve overall retrieval while
reducing the ranking of individual relevant documents.

---

## 8. Candidate Depth Experiment

The final context size remains fixed at three chunks.

However, the number of candidates supplied by each retrieval method
can influence the final hybrid ranking.

| Scenario | FAISS | BM25 | Hybrid (3 candidates) | Hybrid (10 candidates) |
|---|---:|---:|---:|---:|
| NAT Gateway | 4 | 1 | 3 | 2 |
| EFS | 3 | 1 | 1 | 1 |
| GPU workloads | 36 | 1 | 2 | 4 |

The three-candidate hybrid results come from offline replay.
The ten-candidate results were confirmed in live evaluation.

Increasing the candidate pool does not guarantee better final ranking.

Candidate depth, final context size and fusion parameters should be
evaluated independently.

Explore the experiment in the interactive handbook:

[Hybrid Ranking Lab](https://kbrepository.github.io/kb-ai-devops-study-buddy/interview-handbook/#fusion)

---

## 9. How BM25 Works

Implementation:

[agent/bm25_search.py](../agent/bm25_search.py)

BM25 is a lexical ranking algorithm that considers:

- Term frequency
- Inverse document frequency
- Document length normalization
- Term frequency saturation

The implementation:

1. Normalizes and tokenizes document content.
2. Removes selected common words.
3. Calculates term frequencies.
4. Builds a document term index.
5. Scores matching chunks.
6. Returns ranked results.

The scoring formula used in this project:

```text
IDF = ln(1 + (N - df + 0.5) / (df + 0.5))

BM25 term score =
IDF * tf * (k1 + 1) /
(tf + k1 * (1 - b + b * document_length / average_length))
```

Where:

- N = Total number of chunks
- df = Number of chunks containing the term
- tf = Frequency of the term within the chunk
- k1 = Term frequency saturation parameter
- b = Document length normalization parameter

BM25 is particularly useful for technical knowledge bases containing
distinctive identifiers and terminology.

Examples:

- OOMKilled
- GPU
- IAM
- RoleBinding
- create_before_destroy

Unlike vector retrieval, BM25 does not require an embedding model.

---

## 10. How Hybrid Retrieval Works

Implementation:

[agent/hybrid_search.py](../agent/hybrid_search.py)

```text
                    User Question
                          |
              +-----------+-----------+
              |                       |
         FAISS Search            BM25 Search
              |                       |
       Ranked Candidates       Ranked Candidates
              |                       |
              +-----------+-----------+
                          |
              Reciprocal Rank Fusion
                          |
                   Top 3 Chunks
                          |
                     RAG Context
```

### Reciprocal Rank Fusion

RRF combines ranked results without directly combining their
original similarity scores.

```text
RRF Score = SUM(1 / (k + rank))
```

In this project:

```text
k = 60
```

Example:

A chunk ranked first by FAISS and first by BM25 receives:

```text
1 / (60 + 1) + 1 / (60 + 1)

= 0.032787
```

A chunk ranked eighth by FAISS and fifth by BM25 receives:

```text
1 / (60 + 8) + 1 / (60 + 5)

= 0.030090
```

A chunk absent from a candidate list receives zero contribution
from that retriever.

FAISS cosine similarity scores and BM25 scores have different scales
and must not be directly compared or added together.

RRF scores are ranking scores rather than probabilities of relevance
or answer correctness.

---

## 11. End-to-End Application Experiment

All three retrieval strategies were manually tested through the
Streamlit AI Notes Assistant.

The same question was submitted to each retrieval method:

> Explain what is managing an EKS cluster as a DevOps engineer
> and deploying an application on an AWS EKS cluster.

### Retrieved Context Comparison

| Rank | FAISS | BM25 | Hybrid |
|---:|---|---|---|
| 1 | EKS fundamentals | EKS fundamentals | EKS fundamentals |
| 2 | Control plane components | AWS load balancing | Control plane components |
| 3 | Kubernetes controllers | Kubernetes RBAC | Cluster Autoscaler |

Although the question and configured LLM were the same, each retrieval
method supplied different supporting information.

Consequently, the generated answers emphasized different topics.

### FAISS

- EKS architecture
- Control plane
- Worker nodes
- Managed node groups

### BM25

- EKS fundamentals
- Networking and load balancing
- RBAC and access management

### Hybrid

- EKS fundamentals
- Cluster management
- Infrastructure scaling considerations

The Cluster Autoscaler chunk was ranked eighth by FAISS and fifth
by BM25. Hybrid promoted it to third place.

### Important Discovery — Knowledge Coverage

The existing knowledge base does not contain detailed instructions
for deploying applications to AWS EKS.

Therefore, the incomplete coverage of application deployment cannot
automatically be classified as a retrieval failure.

A RAG system may fail because:

1. The required knowledge is missing.
2. Relevant knowledge exists but is not retrieved.
3. Relevant knowledge is retrieved but ranked too low.
4. The LLM does not effectively use the retrieved information.
5. The LLM generates information beyond the supplied context.
6. The source knowledge itself is inaccurate or outdated.

The experiment also exposed a chunking issue where splitting long
Markdown sections removed line breaks and produced incomplete
sentences across adjacent chunks.

These observations motivate future improvements in knowledge base
coverage, chunking and generation evaluation.

---

## 12. Reproducing the Experiments

Run all commands from the repository root.

### Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### Run Automated Tests

```bash
python -m unittest discover -s tests -v
```

### BM25 Retrieval Only

```bash
python evaluate_retrieval.py --retriever bm25
```

### Offline Replay

```bash
python evaluate_retrieval.py --replay
```

### Candidate Depth Replay

```bash
python evaluate_retrieval.py \
  --replay \
  --candidates 10 \
  --ids aws_003 aws_004 k8s_003
```

These BM25 and replay commands do not require AWS API calls.

The replay uses the original v0.6 dataset and chunk metadata.
It rejects incompatible dataset or metadata changes.

### Live Comparison

Configure AWS authentication and Amazon Bedrock access before
executing the following commands.

```bash
python evaluate_retrieval.py --retriever all
```

### Holdout Evaluation

```bash
python evaluate_retrieval.py \
  --retriever all \
  --dataset evaluation/retrieval_holdout.json
```

### Compare Three Candidates per Retriever

```bash
python evaluate_retrieval.py \
  --retriever all \
  --candidates 3
```

### Export Results

```bash
python evaluate_retrieval.py \
  --retriever all \
  --output baseline-live.json
```

```bash
python evaluate_retrieval.py \
  --retriever all \
  --dataset evaluation/retrieval_holdout.json \
  --output holdout-live.json
```

Choose new output filenames for subsequent runs.

Live comparisons share a single query embedding between FAISS
and hybrid retrieval for each question.

Evaluating both datasets requires 18 embedding requests.
Retrieval evaluation does not invoke the answer generation model.

### Analyze Original FAISS Failures

```bash
python analyze_retrieval_failures.py
```

### Streamlit Application

```bash
streamlit run streamlit_app.py
```

Select AI Notes Assistant (RAG) and experiment with:

- FAISS
- BM25
- Hybrid

Answer generation can be enabled or disabled independently.

BM25 with answer generation disabled operates locally.

---

## 13. Key Learnings

1. Exact vector search does not guarantee semantic relevance
   or complete context.

2. Lexical retrieval is particularly effective for domain-specific
   technical terminology.

3. Semantic retrieval can recover relevant information when the
   question and source use different terminology.

4. Hybrid retrieval can improve retrieval coverage by combining
   complementary ranking methods.

5. Reciprocal Rank Fusion can also demote a highly relevant chunk
   when competing chunks receive contributions from both retrievers.

6. Increasing the candidate pool does not necessarily improve
   the quality of the final context.

7. Retrieval effectiveness depends on the dataset, query patterns,
   chunking strategy and knowledge base coverage.

8. Different retrieved contexts can produce different answers
   from the same generation model.

9. Retrieval latency and end-to-end response latency must be
   evaluated separately.

10. Successful retrieval does not guarantee factual, complete
    or grounded answer generation.

---

## 14. Limitations

- The knowledge base contains only 125 indexed chunks.
- The evaluation datasets contain only 18 questions.
- Questions are manually created against the same knowledge base.
- Each question has one expected chunk label.
- Other relevant chunks may be incorrectly classified as non-matches.
- The holdout dataset is small and does not establish generalization
  to unknown document collections.
- Retrieval timings exclude initial index preparation.
- Answer correctness and faithfulness have not yet been
  systematically evaluated.
- Knowledge base coverage and accuracy require further improvement.
- No production-scale lexical or hybrid retrieval benchmark
  has been performed.

---

## 15. Architecture Decision

Retain all three retrieval strategies in the application.

| Method | Decision |
|---|---|
| FAISS | Retain as the default semantic retrieval baseline |
| BM25 | Retain as a local, low-latency lexical retrieval option |
| Hybrid | Retain as a configurable experimental retrieval strategy |

Although BM25 achieved the strongest results on the current dataset,
additional evaluation is required before making it the default.

Retrieval strategy selection should consider:

- Query characteristics
- Knowledge base size and structure
- Retrieval quality
- Answer quality
- Latency requirements
- Infrastructure and embedding costs
- Operational complexity

---

## 16. Conclusion

The v0.7 milestone successfully implemented and evaluated lexical,
semantic and hybrid retrieval.

The combined live evaluation resulted in:

- FAISS Hit@3: 88.89%
- BM25 Hit@3: 94.44%
- Hybrid Hit@3: 94.44%

BM25 achieved the highest MRR@3 of 0.9167.

Hybrid retrieval improved upon the original FAISS baseline but
did not consistently outperform BM25.

The most important outcome of this experiment is understanding that
retrieval strategies must be selected through systematic evaluation
rather than assumptions about algorithm complexity.

---

## 17. RAG Generation Evaluation (v0.8)

The next stage has been implemented and evaluated on the unchanged 125-chunk
knowledge base. The benchmark generated 27 answers across 9 questions and
three retrieval methods. It includes evidence coverage, lexical concept
coverage, latency, insufficient-knowledge cases and an experimental LLM judge.

Only 15/27 judge attempts completed, and the structured judge misclassified
all six observed appropriate abstentions. These results are useful for
debugging, not for certifying answer correctness or ranking retrievers.

See the [generation evaluation report](generation-README.md) for the measured
results, reproducible commands, dashboard and limitations. The next proposed
milestone improves corpus coverage and chunk boundaries, with v0.8 retained
as the baseline.

---

## References

- [BM25 implementation](../agent/bm25_search.py)
- [FAISS implementation](../agent/faiss_search.py)
- [Hybrid retrieval implementation](../agent/hybrid_search.py)
- [Retrieval evaluation script](../evaluate_retrieval.py)
- [Retrieval evaluation dataset](retrieval_dataset.json)
- [Holdout dataset](retrieval_holdout.json)
- [Historical FAISS rankings](faiss_v0_6.json)
- [Interview Preparation Handbook](https://kbrepository.github.io/kb-ai-devops-study-buddy/interview-handbook/)
