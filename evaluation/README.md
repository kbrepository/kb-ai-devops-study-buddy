# Comparing retrieval for the Study Buddy

Run from the repository root. The three methods share the 125 chunks in
[`data/faiss_metadata.json`](../data/faiss_metadata.json). Each question has one
expected `(source, chunk_id)`. A different chunk can also be useful. These
metrics measure recovery of the labeled evidence, not answer correctness.

## Try it without AWS

Python's standard library is enough for these commands. Use the checked-in
metadata and leave the original [12 questions](retrieval_dataset.json) unchanged.

```sh
python evaluate_retrieval.py --retriever bm25
python evaluate_retrieval.py --replay
python evaluate_retrieval.py --replay --candidates 10 --ids aws_003 aws_004 k8s_003
python evaluate_retrieval.py --retriever bm25 --dataset evaluation/retrieval_holdout.json
```

Replay uses the [ordered FAISS results](faiss_v0_6.json) recorded by the project
maintainer for [v0.6](https://github.com/kbrepository/kb-ai-devops-study-buddy/tree/v0.6-rag-retrieval-baseline).
All 12 questions have three results each. The failure analysis provided ten
results each for the three selected cases. Replay recalculates BM25 and
fusion, suppresses latency, and rejects missing ranks or a changed dataset
or corpus. It never substitutes a live request. Rounded cosine scores are
for display only.

### Results at three candidates per method

| Method | Hit@1 | Hit@3 | MRR@3 |
| --- | ---: | ---: | ---: |
| FAISS, recorded | 9/12 (75.00%) | 10/12 (83.33%) | 0.7778 |
| BM25, local | 10/12 (83.33%) | 11/12 (91.67%) | 0.8750 |
| Hybrid, replay | 9/12 (75.00%) | 12/12 (100.00%) | 0.8611 |

Hit@K counts the share of questions with the labeled chunk in the first K
results. MRR@3 averages 1, 1/2, 1/3 or 0 for ranks 1, 2, 3 or a miss.
BM25 had the highest first-hit rate and MRR here. Hybrid recovered both
FAISS misses but moved the state locking target from first to second.

### Why candidate depth matters

The final context always holds at most three chunks. The table shows the
target's position before that cutoff. Only the three cases with deeper
recorded rankings are included. They were selected for failure analysis.

| Scenario | FAISS rank | BM25 rank | Hybrid with 3 each | Hybrid with 10 each |
| --- | ---: | ---: | ---: | ---: |
| Private subnet egress | 4 | 1 | 3 | 2 |
| Shared filesystem | 3 | 1 | 1 | 1 |
| Dedicated GPU nodes | 36 | 1 | 2 | 4 |

Rank 36 comes from the original full-index diagnostic. The fixture stores
only the first ten candidates for that question. With ten per method,
three competing chunks appear in both lists. Each gets two contributions
and outranks the GPU target, which appears only in BM25. Inspect the
[handbook explorer](https://kbrepository.github.io/kb-ai-devops-study-buddy/interview-handbook/#fusion) to step
through this effect.

The [six additional questions](retrieval_holdout.json) cover two new targets
each in AWS, Kubernetes and Terraform. BM25 ranked all six first locally.
The live vector and hybrid holdout runs are pending. These are small,
handwritten sets, so keep a fresh set for future tuning decisions.

## Run a live comparison

Install the project's dependencies and configure the same AWS profile,
region and Titan access you used for v0.6. Use the matching FAISS binary
and metadata in `data/`. Rebuilding the index is unnecessary for this test.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python evaluate_retrieval.py --retriever all --output baseline-live.json
python evaluate_retrieval.py --retriever all --dataset evaluation/retrieval_holdout.json --output holdout-live.json
```

The last two commands use **one Titan query embedding per question**, shared
by FAISS and hybrid (12 + 6 for these datasets). They can incur Bedrock
charges. Evaluation never calls the answer model. Each JSON report includes
the run settings, summary, per-question ranks, scores, top three results and
timings. Choose new filenames for subsequent runs.

- The original `python evaluate_retrieval.py` runs live FAISS alone with three results.
- Live hybrid and `--retriever all` default to **10** candidates per method.
  Add `--candidates 3` to match the full replay's depth. Use `--rrf-k` to
  experiment with the rank constant, independently of candidate depth.
- Live timings exclude initial index loading and BM25 construction. FAISS time
  includes embedding. Hybrid time sums the two measured searches and fusion.
  The v0.6 script reloaded the index per query, so its 1.5145 s average is
  historical context, not a timing baseline for speedup claims.
- `matching_rank` can exceed three. `null` means the target was absent from
  the available pool. Neither contributes to Hit@3 or MRR@3.
- Run `python analyze_retrieval_failures.py` for the original full-index
  FAISS diagnostic on the three selected questions. This makes live calls.

## How the two new paths work

[`BM25Index`](../agent/bm25_search.py) case-folds text, splits punctuation
and underscores, removes a short list of common words and counts terms per
chunk. It indexes chunk content only. A rare term such as `GPU` contributes
more than a common one. Repeated terms have diminishing returns, and longer
chunks incur a length adjustment. With `k1=1.5` and `b=0.75`, each distinct
query term contributes

```text
idf = ln(1 + (N - df + 0.5) / (df + 0.5))
weight = idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / average_length))
```

Here `N` is the number of chunks, `df` counts chunks containing the term,
and `tf` counts occurrences in this chunk. Ties use metadata order.
No matching terms means no lexical candidates.

[Reciprocal rank fusion](../agent/hybrid_search.py) sums `1 / (60 + rank)`
for each list containing the chunk. Ranks start at one. A missing list
contributes zero. FAISS cosine and BM25 scores have different scales and
are never added together. Ties preserve FAISS order, then BM25-only order.

In `streamlit run streamlit_app.py`, choose **AI Notes Assistant (RAG)**.
FAISS remains the default. BM25 starts with answer generation off for a
local search. Hybrid shows each component rank and lets you change candidate
depth. Only enable answer generation when you want a Bedrock response.
