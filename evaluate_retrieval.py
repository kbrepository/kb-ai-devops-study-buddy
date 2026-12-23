
import json
import time
from pathlib import Path

from agent.faiss_search import faiss_search
from agent.faiss_store import load_faiss_metadata


DATASET_PATH = Path("evaluation/retrieval_dataset.json")
TOP_K = 3


def load_dataset():
    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    if not dataset:
        raise ValueError("Evaluation dataset is empty.")

    return dataset


def validate_dataset(dataset):
    metadata = load_faiss_metadata()

    indexed_chunks = {
        (item["source"], item["chunk_id"])
        for item in metadata
    }

    for item in dataset:
        expected = (
            item["expected_source"],
            item["expected_chunk_id"],
        )

        if expected not in indexed_chunks:
            raise ValueError(
                f"Expected chunk not found: {expected}"
            )


def evaluate_retrieval():
    dataset = load_dataset()
    validate_dataset(dataset)

    total_questions = len(dataset)

    hit_at_1 = 0
    hit_at_3 = 0
    reciprocal_ranks = []
    retrieval_times = []

    for item in dataset:
        question = item["question"]

        expected_source = item["expected_source"]
        expected_chunk_id = item["expected_chunk_id"]

        start = time.perf_counter()

        results = faiss_search(
            question,
            top_k=TOP_K,
        )

        elapsed = time.perf_counter() - start
        retrieval_times.append(elapsed)

        matching_rank = None

        print("\n" + "=" * 70)
        print(f"Question: {question}")
        print(
            f"Expected: {expected_source} "
            f"| Chunk {expected_chunk_id}"
        )

        for rank, result in enumerate(results, start=1):
            is_match = (
                result["source"] == expected_source
                and result["chunk_id"] == expected_chunk_id
            )

            if is_match and matching_rank is None:
                matching_rank = rank

            print(
                f"Rank {rank}: {result['source']} "
                f"| Chunk {result['chunk_id']} "
                f"| Score {result['score']:.4f} "
                f"| {'MATCH' if is_match else 'NO MATCH'}"
            )

        if matching_rank == 1:
            hit_at_1 += 1

        if matching_rank is not None:
            hit_at_3 += 1
            reciprocal_ranks.append(1 / matching_rank)
        else:
            reciprocal_ranks.append(0)

        print(f"Matching rank: {matching_rank}")
        print(f"Retrieval time: {elapsed:.4f}s")

    print("\n" + "=" * 70)
    print("RAG RETRIEVAL EVALUATION SUMMARY")
    print("=" * 70)

    print(f"Total questions: {total_questions}")

    print(
        f"Hit@1: "
        f"{hit_at_1 / total_questions:.2%}"
    )

    print(
        f"Hit@3: "
        f"{hit_at_3 / total_questions:.2%}"
    )

    print(
        f"MRR@3: "
        f"{sum(reciprocal_ranks) / total_questions:.4f}"
    )

    print(
        f"Average retrieval time: "
        f"{sum(retrieval_times) / total_questions:.4f}s"
    )


if __name__ == "__main__":
    evaluate_retrieval()
