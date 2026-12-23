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

## Try retrieval locally

Run these commands from the repository root with Python. Both use the checked-in data and make no AWS calls.

```sh
python evaluate_retrieval.py --retriever bm25
python evaluate_retrieval.py --replay
```

[Compare retrieval methods](evaluation/README.md) · [Interview handbook](https://kbrepository.github.io/kb-ai-devops-study-buddy/interview-handbook/#retrieval)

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

## Roadmap

Future Features:
- RAG answer evaluation
- PDF Upload
- Resume-based Question Generation
- EKS Troubleshooting Coach
