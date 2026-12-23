"""Combine ranked lists by chunk identity, independent of score scales."""

from agent.bm25_search import BM25Index
from agent.faiss_store import load_faiss_metadata

## RRF Reciprocal Rank Fusion, a simple way to mix search results from different tools into one final list
CANDIDATE_K = 10
RRF_K = 60

def reciprocal_rank_fusion(faiss_results, bm25_results, top_k=3, rrf_k=RRF_K):
    """Sum one reciprocal rank per retriever for each (source, chunk_id)."""
    if top_k < 1 or rrf_k < 0:
        raise ValueError("Use a positive top_k and a nonnegative rrf_k.")

    fused = {}
    for method, results in (("faiss", faiss_results), ("bm25", bm25_results)):
        for rank, result in enumerate(results, start=1):
            key = (result["source"], result["chunk_id"])
            if key not in fused:
                fused[key] = {
                    "source": result["source"],
                    "chunk_id": result["chunk_id"],
                    "content": result["content"],
                    "score": 0.0,
                    "faiss_rank": None,
                    "bm25_rank": None,
                }

            item = fused[key]
            rank_field = f"{method}_rank"
            if item[rank_field] is not None:
                continue  # A duplicate in one list must not vote twice.
            item[rank_field] = rank
            item["score"] += 1 / (rrf_k + rank)
            if "matched_terms" in result:
                item["matched_terms"] = result["matched_terms"]

    # Stable sort preserves FAISS order on exact ties, then BM25 order.
    return sorted(fused.values(), key=lambda item: -item["score"])[:top_k]


def hybrid_search(query, top_k=3, candidate_k=CANDIDATE_K, rrf_k=RRF_K):
    """Retrieve a wider pool for fusion while limiting the answer context."""
    from agent.faiss_search import faiss_search

    if not 1 <= top_k <= candidate_k or rrf_k < 0:
        raise ValueError("Require 1 <= top_k <= candidate_k and rrf_k >= 0.")

    metadata = load_faiss_metadata()
    lexical = BM25Index(metadata).search(query, top_k=candidate_k)
    dense = faiss_search(query, top_k=candidate_k, metadata=metadata)
    return reciprocal_rank_fusion(dense, lexical, top_k, rrf_k)
