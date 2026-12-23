
import json

from agent.faiss_search import faiss_search
from agent.faiss_store import load_faiss_metadata


FAILED_CASE_IDS = {
    "aws_003",
    "aws_004",
    "k8s_003",
}


def main():
    with open(
        "evaluation/retrieval_dataset.json",
        encoding="utf-8",
    ) as file:
        dataset = json.load(file)

    metadata = load_faiss_metadata()
    total_vectors = len(metadata)

    print(f"Total indexed vectors: {total_vectors}")

    for item in dataset:
        if item["id"] not in FAILED_CASE_IDS:
            continue

        results = faiss_search(
            item["question"],
            top_k=total_vectors,
        )

        print("\n" + "=" * 70)
        print(f"Question: {item['question']}")

        expected_rank = None

        for rank, result in enumerate(results, start=1):
            is_match = (
                result["source"] == item["expected_source"]
                and result["chunk_id"] == item["expected_chunk_id"]
            )

            if rank <= 10 or is_match:
                print(
                    f"Rank {rank}: {result['source']} "
                    f"| Chunk {result['chunk_id']} "
                    f"| Score {result['score']:.4f} "
                    f"| {'MATCH' if is_match else ''}"
                )

            if is_match:
                expected_rank = rank

        print(f"\nExpected chunk rank: {expected_rank}")


if __name__ == "__main__":
    main()
