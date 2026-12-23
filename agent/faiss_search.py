import faiss
import numpy as np

from agent.embeddings import get_embedding
from agent.faiss_store import (
    load_faiss_index,
    load_faiss_metadata,
)


def faiss_search(query, top_k=3, *, metadata=None, index=None):
    # An evaluation run can reuse the same index and metadata for all queries.
    if top_k < 1:
        raise ValueError("top_k must be positive.")
    if metadata is None:
        metadata = load_faiss_metadata()
    if index is None:
        index = load_faiss_index()
    if not metadata or index.ntotal != len(metadata):
        raise ValueError("FAISS index and metadata are empty or out of sync.")

    query_embedding = get_embedding(query)
    if len(query_embedding) != index.d:
        raise ValueError("Query embedding dimension does not match the FAISS index.")

    # Convert to a NumPy matrix and normalize for cosine similarity.
    query_vector = np.array([query_embedding], dtype="float32")

    faiss.normalize_L2(query_vector)

    scores, indices = index.search(query_vector, min(top_k, index.ntotal))

    results = []

    for score, index_id in zip(scores[0], indices[0]):
        if index_id == -1:
            continue

        item = metadata[index_id]

        results.append(
            {
                "source": item["source"],
                "chunk_id": item["chunk_id"],
                "score": float(score),
                "content": item["content"],
            }
        )

    return results


def format_faiss_results(results):
    if not results:
        return "No relevant notes found."

    formatted = ""

    for result in results:
        formatted += f"\nSource: {result['source']}\n"
        formatted += f"Chunk ID: {result['chunk_id']}\n"
        formatted += f"Similarity Score: {result['score']:.4f}\n\n"
        formatted += result["content"]
        formatted += "\n---\n"

    return formatted
