from pathlib import Path

from agent.corpus import BASELINE, active_corpus

if active_corpus() != BASELINE or Path("knowledge_base/kubernetes/eks-deployment.md").exists():
    raise SystemExit("v0.9 preserves baseline artifacts. Use build_corpus.py, or use a separate v0.8 checkout to rebuild legacy artifacts.")

from agent.faiss_store import build_faiss_index

count = build_faiss_index()

print("FAISS index built successfully.")
print(f"Total vectors indexed: {count}")