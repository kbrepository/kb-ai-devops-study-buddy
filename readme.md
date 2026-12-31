# KB AI DevOps Study Buddy

An AI-powered interview preparation and learning assistant built using:

- Python
- Streamlit
- Amazon Bedrock
- JSON Storage

---

## Features

- Study Plan Generator
- AI Study Plan Generator
- Interview Question Generator
- AI Interview Question Generator
- Answer Evaluation
- AI Answer Evaluation
- Progress Tracking
- Weak Topic Tracking
- Learning Path Generator
- Evaluation History
- Bedrock Usage Dashboard
- Notes assistant with FAISS, BM25 and hybrid retrieval
- Retrieval evaluation with offline replay and a separate holdout dataset
- RAG generation evaluation with saved answers, evidence, lexical diagnostics and latency
- Experimental structured LLM judge and offline generation evaluation dashboard
- Versioned knowledge corpora, Markdown-aware chunking and EKS deployment knowledge

## Try retrieval locally

Run these commands from the repository root with Python. Both use the checked-in data and make no AWS calls.

```sh
python evaluate_retrieval.py --retriever bm25
python evaluate_retrieval.py --replay
```

[Compare retrieval methods](evaluation/README.md) · [Interview handbook](https://kbrepository.github.io/kb-ai-devops-study-buddy/interview-handbook/#retrieval)

## Inspect generation evaluation

Use an existing judged JSON report in the offline viewer; this does not call Bedrock.

```sh
python summarize_generation.py generation-comparison-judged.json
streamlit run generation_dashboard.py
```

Upload your locally saved report in the dashboard. See the
[generation evaluation report](evaluation/generation-README.md) and
[recorded benchmark](evaluation/generation_benchmark_v0_8.json) for the measured
results and limitations. The compact benchmark record is a diagnostic snapshot,
not a substitute for the complete trace used by the dashboard.

---

## Architecture

[[Architecture Diagram](https://github.com/kbrepository/kb-ai-devops-study-buddy/blob/main/docs/images/architecture.png)]

---

## Screenshots

(Add screenshots here)

---

## Setup

From the repository root in your Python virtual environment, run

```sh
python -m pip install -r requirements.txt
streamlit run streamlit_app.py
```

Choose **AI Notes Assistant (RAG)** and select **BM25** for local search.
Configure AWS credentials and region for FAISS, hybrid retrieval or Bedrock answer generation.

---

## v0.9 — knowledge coverage and Markdown-aware chunking

The original v0.8 index is preserved. Prepare versioned candidates and use
BM25 locally before building an optional Bedrock-powered FAISS index:

```sh
python build_corpus.py --variant v0.9-expanded
RAG_CORPUS=v0.9-expanded python evaluate_retrieval.py --retriever bm25
```

See [the v0.9 experiment guide](evaluation/corpus-README.md) for the chunking-only
control, measured offline and live retrieval results, EKS generation review,
insufficient-knowledge regression and rollback.

## Roadmap

Future Features:
- RAG candidate reranking
- Managed knowledge-base comparison
- PDF Upload
- Resume-based Question Generation
- EKS Troubleshooting Coach
