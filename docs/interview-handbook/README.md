# AI & Cloud Engineering — Interview Preparation Handbook

A static, mobile-responsive learning handbook maintained alongside the AI DevOps Study Buddy implementation. The first chapter covers vector-search engineering, including the recorded Flat IP / HNSW / IVF comparison from December 19, 2026. The second chapter covers retrieval evaluation, BM25 and reciprocal rank fusion. The third chapter explains v0.8 generation evaluation, grounding, abstention and the observed limitations of LLM-as-a-Judge. The fourth chapter explains v0.9 heading-aware chunking, corpus versioning, live retrieval results, EKS generation limitations and the reviewed abstention regression.

## Open the handbook

Open `index.html` in a browser. It is self-contained; no AWS account, Bedrock calls, Python server, build step, CDN, or third-party JavaScript is needed. On a phone, opening a downloaded HTML file depends on the file manager/browser; GitHub Pages is the easiest way to get a permanent browser URL.

To publish after merging, open [repository Settings > Pages](https://github.com/kbrepository/kb-ai-devops-study-buddy/settings/pages). Under Build and deployment select **Deploy from a branch**, branch `main`, folder `/docs`, and save. The handbook lives at `docs/interview-handbook/index.html` and will be published at [the handbook URL](https://kbrepository.github.io/kb-ai-devops-study-buddy/interview-handbook/) once the Pages deployment succeeds.

Keep `/docs` as the publishing source rather than `/(root)`: root-based publishing attempts to process Markdown files in the RAG knowledge base with Jekyll, and a failed build was caused by invalid YAML front matter in `knowledge_base/kubernetes/monitoring.md`. The handbook is static HTML and does not require changes to application code or the knowledge base. Check the **pages build and deployment** workflow in Actions after saving the setting.

For local serving (optional), run from the repository root:

```sh
python -m http.server 8000
```

Open http://localhost:8000/docs/interview-handbook/.

## What's included

- Vector-search concepts and architecture; embeddings, cosine similarity, exact and approximate retrieval
- Reproducible real benchmark rows, an interactive parameter explorer and limitations
- Python examples tied to existing project modules
- Architecture decisions, troubleshooting, flashcards, scored quizzes and revision checklist
- Search, responsive navigation, warm saffron light mode, optional slate dark mode and browser-local progress
- A hybrid ranking lab with the three investigated cases and candidate depths from 3 to 10
- A generation evaluation chapter with recorded three-method results, diagnostic case studies, judge calibration, flashcards and quiz questions

The ranking lab embeds the ordered top ten from [the recorded FAISS output](https://github.com/kbrepository/kb-ai-devops-study-buddy/blob/main/evaluation/faiss_v0_6.json) and [BM25](https://github.com/kbrepository/kb-ai-devops-study-buddy/blob/main/agent/bm25_search.py) on the same metadata. It recomputes reciprocal rank fusion in the browser with a constant of 60 and keeps three results. See the [evaluation guide](https://github.com/kbrepository/kb-ai-devops-study-buddy/blob/main/evaluation/README.md) for commands and limitations. If you change the ranking implementation, check that the lab still reproduces the documented experiment.

The warm ivory and saffron light theme is the default for new visitors; the header toggle keeps the optional dark theme, and existing explicit theme preferences are preserved. Progress and theme use localStorage when available, so they are specific to a browser and origin; they do not sync across devices or to GitHub. No personal learning data is sent to a backend.

## Extending the handbook

The first edition intentionally uses one dependency-free HTML file so a downloaded copy works offline. Keep the first chapter stable. As practical milestones land:

1. Add a complete chapter section or introduce a separate self-contained HTML file in `chapters/` if it becomes too long.
2. Link it from navigation and update the milestone roadmap. For a new in-page section, add a unique ID, `data-search` keywords, and a mobile navigation option.
3. Record what was really implemented, link the exact code and evidence, and separate measured values from teaching-only examples.
4. Include architecture/data flow, reproducible code, trade-offs, troubleshooting, interview questions, a short quiz with explanations and a revision checklist.
5. Preserve existing stable quiz/checklist IDs so existing browser progress is not lost. Namespace new IDs by chapter if needed.
6. Validate HTML, JavaScript and both desktop/mobile layouts before submitting a PR.

Upcoming topics include RAG reranking, RAG fundamentals, embeddings, AI agents, MCP and cloud deployment. See the [v0.9 corpus experiment](../../evaluation/corpus-README.md) for the latest measured retrieval and generation results. See the [v0.8 evaluation report](../../evaluation/generation-README.md) for evidence and limitations. The first handbook chapter is Vector Search Engineering. The application repository remains the source of truth for implementation status.
