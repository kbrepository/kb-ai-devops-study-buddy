# AI & Cloud Engineering — Interview Preparation Handbook

A static, mobile-responsive learning handbook maintained alongside the AI DevOps Study Buddy implementation. The first chapter covers vector-search engineering, including the recorded Flat IP / HNSW / IVF comparison from December 19, 2026.

## Open the handbook

Open `index.html` in a browser. It is self-contained; no AWS account, Bedrock calls, Python server, build step, CDN, or third-party JavaScript is needed. On a phone, opening a downloaded HTML file depends on the file manager/browser; GitHub Pages is the easiest way to get a permanent browser URL.

To publish after merging into the repository's default branch, configure GitHub Pages in repository Settings > Pages. If publishing from the main branch's root, the handbook will be served under `/kb-ai-devops-study-buddy/interview-handbook/` on the repository owner's GitHub Pages site. If the repository already uses a different Pages configuration, preserve it and deploy this folder using that configuration instead. Do not assume that the Pages URL is live until configuration and deployment succeed.

For local serving (optional), run from the repository root:

```sh
python -m http.server 8000
```

Open http://localhost:8000/interview-handbook/.

## What's included

- Vector-search concepts and architecture; embeddings, cosine similarity, exact and approximate retrieval
- Reproducible real benchmark rows, an interactive parameter explorer and limitations
- Python examples tied to existing project modules
- Architecture decisions, troubleshooting, flashcards, scored quizzes and revision checklist
- Search, responsive navigation, dark mode and browser-local progress

Progress and theme use localStorage when available, so they are specific to a browser and origin; they do not sync across devices or to GitHub. No personal learning data is sent to a backend.

## Extending the handbook

The first edition intentionally uses one dependency-free HTML file so a downloaded copy works offline. Keep the first chapter stable. As practical milestones land:

1. Add a complete chapter section or introduce a separate self-contained HTML file in `chapters/` if it becomes too long.
2. Link it from navigation and update the milestone roadmap. For a new in-page section, add a unique ID, `data-search` keywords, and a mobile navigation option.
3. Record what was really implemented, link the exact code and evidence, and separate measured values from teaching-only examples.
4. Include architecture/data flow, reproducible code, trade-offs, troubleshooting, interview questions, a short quiz with explanations and a revision checklist.
5. Preserve existing stable quiz/checklist IDs so existing browser progress is not lost. Namespace new IDs by chapter if needed.
6. Validate HTML, JavaScript and both desktop/mobile layouts before submitting a PR.

Upcoming topics: RAG fundamentals, embeddings, RAG evaluation, AI agents, MCP, and cloud deployment/operations. The first handbook chapter is Vector Search Engineering. The application repository remains the source of truth for implementation status.
