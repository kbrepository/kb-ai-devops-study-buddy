from pathlib import Path

from agent.corpus import BASELINE, active_corpus

if active_corpus() != BASELINE or Path("knowledge_base/kubernetes/eks-deployment.md").exists():
    raise SystemExit("v0.9 preserves baseline artifacts. Use build_corpus.py, or use a separate v0.8 checkout to rebuild legacy artifacts.")

# This is a temporary runner
from agent.vector_store_builder import build_vector_store

count = build_vector_store()

print(f"Vector store built successfully.")
print(f"Total chunks embedded: {count}")