# Project Milestones

## Project Goal

Build an AI-powered DevOps learning and interview preparation assistant using:

* Python
* Streamlit
* Amazon Bedrock
* Retrieval Augmented Generation (RAG)
* JSON-based memory and tracking

The objective is to learn AI Engineering concepts through a practical project aligned with Cloud and DevOps skills.

---

# Phase 1 – Rule-Based Agent Foundation

## Milestone 1

Basic Study Plan Generator

### Concepts Learned

* Functions
* Modular Design
* User Input Processing

### Features Added

* Generate study plans
* Topic-based learning plans

---

## Milestone 2

Interview Question Mode

### Concepts Learned

* Knowledge Representation
* Static Question Banks

### Features Added

* Generate interview questions
* Topic-specific preparation

---

## Milestone 3

Progress Memory using JSON

### Concepts Learned

* Persistent Storage
* State Management

### Features Added

* progress.json
* Study session tracking
* Weak topic storage

---

## Milestone 4

Weak Topic Recommendation Engine

### Concepts Learned

* Recommendation Logic
* Learning Feedback Loops

### Features Added

* Weak topic tracking
* Recommended next topic

---

## Milestone 5

Daily Study Plan Generator

### Concepts Learned

* Planning Systems
* Personalized Learning Paths

### Features Added

* Daily learning recommendations

---

## Milestone 6

Rule-Based Interview Evaluation Engine

### Concepts Learned

* Evaluation Logic
* Keyword-Based Assessment

### Features Added

* Answer scoring
* Missing concept detection
* Weak topic updates

---

## Milestone 7

Latest Session Summary

### Concepts Learned

* Session Analytics
* Learning Review

### Features Added

* Study session summary
* Weak topic overview

---

## Milestone 8

Learning Path Generator

### Concepts Learned

* Planning
* Goal Decomposition

### Features Added

* Personalized learning roadmap

---

# Phase 2 – User Interface

## Milestone 9

Streamlit User Interface

### Concepts Learned

* Frontend Development
* State-Aware UI Design

### Features Added

* Streamlit application
* Navigation menu
* Interactive learning dashboard

---

## Milestone 10

UI Improvements and Documentation

### Concepts Learned

* User Experience
* Documentation Practices

### Features Added

* Homepage improvements
* Project documentation structure

---

# Phase 3 – Amazon Bedrock Integration

## Milestone 11

Amazon Bedrock Integration

### Concepts Learned

* Foundation Models
* Prompt Engineering
* Converse API

### Features Added

* AI Interview Question Generator

---

## Milestone 12

Bedrock Usage Dashboard

### Concepts Learned

* AI Observability
* Cost Awareness
* Usage Tracking

### Features Added

* usage.json
* Request tracking
* Token estimation
* Usage dashboard

---

## Milestone 13

AI Answer Evaluation

### Concepts Learned

* LLM-Based Assessment
* Structured Prompt Design

### Features Added

* AI scoring
* AI feedback
* Improved answer generation
* Weak topic recommendations

---

## Milestone 14

Evaluation History

### Concepts Learned

* Historical Analysis
* Learning Progress Tracking

### Features Added

* evaluations.json
* Evaluation history dashboard

---

## Milestone 15

AI Study Plan Generator

### Concepts Learned

* Personalized Learning Systems
* Context-Aware Prompting

### Features Added

* AI-generated study plans
* Weak-topic-aware recommendations

---

# Phase 4 – Documentation and Architecture

## Milestone 16

Project Documentation

### Concepts Learned

* Technical Writing
* Project Documentation

### Features Added

* architecture.md
* milestones.md
* bedrock-setup.md
* cost-and-usage.md

---

## Milestone 17

Architecture and GitHub Improvements

### Concepts Learned

* System Design Communication

### Features Added

* README improvements
* Screenshots
* Architecture documentation

---

# Phase 5 – Retrieval Augmented Generation (RAG)

## Milestone 18

RAG V0 – Knowledge Base Assistant

### Concepts Learned

* Retrieval Augmented Generation
* Context Injection

### Features Added

* knowledge_base/
* Notes Assistant
* Markdown-based retrieval

### Key Learning

Retrieval is NOT the same as the LLM.

The retriever decides what information reaches the model.

---

## Milestone 19

RAG V1 – Retrieval Improvements

### Concepts Learned

* Text Normalization
* Chunking
* Retrieval Debugging

### Features Added

* Query normalization
* Markdown section chunking
* Source tracking
* Retrieved context visibility

### Important Discovery

A single character such as:

?
.
,
!

can affect retrieval quality.

This highlighted why production RAG systems are difficult.

---

## Milestone 20

RAG V1.1 – Keyword Scoring Retrieval

### Concepts Learned

* Lexical Search
* Search Ranking
* Relevance Scoring

### Features Added

* Keyword extraction
* Overlap scoring
* Ranked retrieval
* Top-K search

### Key Learning

Lexical Search:

Query
↓
Keyword Matching
↓
Ranked Results

Vector Search:

Query
↓
Embedding
↓
Semantic Similarity
↓
Ranked Results

---

# Completed RAG Retrieval Milestones

## Milestone 21
RAG V2 – Semantic Search using Titan Embeddings

### Concepts Learned
- Embeddings
- Vector Representation
- Cosine Similarity
- Semantic Retrieval
- JSON-backed Vector Store

### Features Added
- Titan Embeddings integration
- vector_store.json
- Vector store builder
- Semantic search engine
- Similarity score display

### Key Learning
Embeddings convert text into numerical meaning coordinates. Semantic search retrieves relevant chunks based on meaning, not exact keyword matches.
---

## Milestone 22
Streamlit Semantic RAG Integration

### Concepts Learned
- End-to-end RAG application flow
- Retrieved context debugging
- Context-aware answer generation

### Features Added
- AI Notes Assistant using Semantic RAG
- Retrieved chunks expander
- Similarity score visibility
- Full context sent to Bedrock

### Key Learning
A good RAG system must expose retrieved context for debugging. When answers are poor, first inspect retrieval before blaming the LLM.

## Milestone 23

RAG V3 – Vector search and retrieval evaluation

- FAISS Flat IP is the exact search baseline. HNSW and IVF are separate scaling experiments.
- v0.6 established a 12-question evaluation and inspected three ranking failures.
- The hybrid retrieval experiment adds BM25, reciprocal rank fusion, a Streamlit method selector and six additional questions.

The [evaluation guide](https://github.com/kbrepository/kb-ai-devops-study-buddy/blob/main/evaluation/README.md) separates offline replay results
from live runs and shows how the candidate pool affects the final top three.
See the [interactive handbook](interview-handbook/index.html#retrieval) for a worked example.

---

## Milestone 23A

RAG generation evaluation (v0.8)

### Features
- Nine labeled questions spanning answerable, partially answerable and unanswerable cases.
- FAISS, BM25 and hybrid comparison using saved answers and exact context.
- Deterministic evidence/phrase coverage and stage latency.
- Experimental structured LLM-as-a-Judge, offline summary and Streamlit dashboard.

### Results and key learning
- All 27 generation cases completed; only 15/27 judge attempts completed.
- On this small corpus, BM25 recovered 100% of labeled evidence, versus
  71.43% for FAISS and 85.71% for hybrid.
- EKS deployment exposed incomplete knowledge even when the expected EKS
  fundamentals chunk was retrieved.
- All six unanswerable outputs appropriately abstained during answer review,
  but the structured judge marked all six as missing abstention.
- A syntactically valid evaluation does not establish semantic reliability.
  Freeze the experimental judge and retain the captured baseline.

See the [generation evaluation report](../evaluation/generation-README.md) and
[handbook chapter](interview-handbook/index.html#generation).

---

## Milestone 23B
Knowledge base coverage and Markdown-aware chunking (v0.9)

### Features
- Preserve original 125-chunk baseline; build separate Markdown-only (96) and
  Markdown-plus-EKS (104) corpora.
- Add EKS deployment workflow, preserve header paths and fenced code,
  remap evidence labels, and validate versioned artifacts with manifest hashes.
- Opt in to a corpus in the Streamlit assistant and evaluation commands.

### Results and key learning
- Offline BM25 metrics remained unchanged on the original 12 and six holdout
  questions; all four new EKS diagnostic questions ranked their target first.
- On the expanded six-question live holdout, all three retrievers reached
  100% Hit@3; FAISS and hybrid reached 66.67% Hit@1 (both below the original
  live holdout), BM25 retained 100% Hit@1.
- All six reviewed unknown-topic answers appropriately abstained.
- The visible troubleshooting UI comparison showed grounded commands from
  the new EKS guide instead of the previous generic guidance.
- Original 12-question live Hit@3 rose from 91.67% to 100% for hybrid
  (Hit@1 75% to 91.67%); FAISS Hit@3 rose from 83.33% to 91.67%.
  BM25 retained its original metrics. All three got 4/4 new EKS targets first.
- The EKS workflow answer is now supported at overview level, but all three
  generated a malformed Docker build command. BM25/hybrid omitted explicit
  AWS control-plane responsibility and added details beyond the top-three
  context. A single evidence label is not complete workflow coverage.

See [v0.9 experiment and results](../evaluation/corpus-README.md) and
[handbook](interview-handbook/index.html#corpus).

---

# Upcoming Milestones

Proposed next milestone (v0.10): RAG candidate reranking. Compare the existing
ranker with a reranker on the versioned corpus and report top-one/top-three
recovery, added latency, and grounded answer examples.

## Milestone 24

PDF Knowledge Base

Features:

* PDF Upload
* PDF Chunking
* PDF Retrieval

---

## Milestone 25

Resume-Based Interview Assistant

Features:

* Resume Analysis
* Personalized Interview Questions
* Gap Analysis

---

## Milestone 26

Deployment

Options:

* Streamlit Cloud
* EC2
* ECS Fargate
* App Runner

---

## Milestone 27

Medium Blog Series

Planned Topics:

* Building an AI DevOps Study Buddy
* What I Learned About AI Agents
* Why RAG Is Hard in Production
* Retrieval Is Not Equal To The LLM
* Lexical Search vs Vector Search
* Chunking and Context Windows
* Observability in AI Applications
* Building RAG Using Amazon Bedrock

---

# Current Project Status

Current Stage:

Phase 5 – Versioned knowledge base and Markdown-aware chunking (v0.9 implementation and recorded live validation)

Current Capabilities:

✓ Study Planning

✓ AI Study Planning

✓ Interview Question Generation

✓ AI Interview Question Generation

✓ Rule-Based Evaluation

✓ AI Evaluation

✓ Evaluation History

✓ Learning Paths

✓ Usage Dashboard

✓ Amazon Bedrock Integration

✓ RAG Knowledge Base

✓ Chunking

✓ Keyword Scoring Retrieval

✓ FAISS, BM25 and hybrid retrieval

✓ Retrieval evaluation and offline replay

✓ Generation evaluation, report summarization and offline dashboard

✓ Experimental LLM judge with documented reliability limitations

✓ Versioned knowledge corpora, passage-label remapping and Markdown-aware chunking

✓ EKS deployment context, live retrieval comparisons and reviewed generation regression

Next Major Learning Objective:

Compare candidate reranking against existing FAISS, BM25 and RRF results;
evaluate quality and latency without tuning on just two failure examples.
