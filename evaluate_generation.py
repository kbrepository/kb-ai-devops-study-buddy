"""Evaluate generated RAG answers across retrieval methods."""

import argparse
import json
import os
import time
from pathlib import Path

from agent import corpus
from agent.bedrock_client import generate_notes_answer
from agent.bm25_search import BM25Index
from agent.faiss_search import faiss_search
from agent.faiss_store import (
    load_faiss_index,
    load_faiss_metadata,
)
from agent.hybrid_search import (
    CANDIDATE_K,
    RRF_K,
    reciprocal_rank_fusion,
)
from agent.rag_evaluator import (
    evaluate_answer,
    format_context,
)

DATASET_PATH = Path(
    "evaluation/generation_dataset.json"
)

METHODS = ("faiss", "bm25", "hybrid")
TOP_K = 3


def evaluate_generation(
    retriever="faiss",
    ids=None,
):
    dataset = json.loads(
        corpus.resolve_dataset(DATASET_PATH.name).read_text(encoding="utf-8")
    )

    if ids:
        unknown = set(ids) - {
            item["id"] for item in dataset
        }

        if unknown:
            raise ValueError(
                f"Unknown question IDs: {sorted(unknown)}"
            )

        dataset = [
            item for item in dataset
            if item["id"] in ids
        ]

    metadata = load_faiss_metadata()

    indexed = {(row["source"], row["chunk_id"]) for row in metadata}
    for item in dataset:
        for evidence in item["expected_evidence"]:
            if (evidence["source"], evidence["chunk_id"]) not in indexed:
                raise ValueError(f"Missing generation evidence for {item['id']}.")

    methods = (
        METHODS
        if retriever == "all"
        else (retriever,)
    )

    needs_faiss = (
        "faiss" in methods or "hybrid" in methods
    )

    needs_bm25 = (
        "bm25" in methods or "hybrid" in methods
    )

    index = (
        load_faiss_index()
        if needs_faiss else None
    )

    lexical = (
        BM25Index(metadata)
        if needs_bm25 else None
    )

    report = {
        **corpus.corpus_info(),
        "generation_model": os.getenv(
            "BEDROCK_MODEL_ID",
            "amazon.nova-lite-v1:0",
        ),
        "question_count": len(dataset),
        "indexed_chunks": len(metadata),
        "top_k": TOP_K,
        "candidate_k": CANDIDATE_K,
        "rrf_k": RRF_K,
        "results": [],
    }

    for item in dataset:
        question = item["question"]

        rankings = {}
        timings = {}

        if needs_faiss:
            start = time.perf_counter()

            rankings["faiss"] = faiss_search(
                question,
                top_k=CANDIDATE_K,
                metadata=metadata,
                index=index,
            )

            timings["faiss"] = (
                time.perf_counter() - start
            )

        if needs_bm25:
            start = time.perf_counter()

            rankings["bm25"] = lexical.search(
                question,
                top_k=CANDIDATE_K,
            )

            timings["bm25"] = (
                time.perf_counter() - start
            )

        if "hybrid" in methods:
            start = time.perf_counter()

            rankings["hybrid"] = (
                reciprocal_rank_fusion(
                    rankings["faiss"],
                    rankings["bm25"],
                    top_k=TOP_K,
                    rrf_k=RRF_K,
                )
            )

            fusion_time = (
                time.perf_counter() - start
            )

            timings["hybrid"] = (
                timings["faiss"]
                + timings["bm25"]
                + fusion_time
            )

        for method in methods:
            results = rankings[method][:TOP_K]
            context = format_context(results)

            answer = None
            generation_time = 0.0
            status = "no_context"

            if results:
                start = time.perf_counter()

                answer = generate_notes_answer(
                    question,
                    context,
                    method,
                )

                generation_time = (
                    time.perf_counter() - start
                )

                status = "generated"

            evaluation = evaluate_answer(
                item,
                answer,
                results,
            )

            record = {
                "id": item["id"],
                "category": item["category"],
                "question": question,
                "retriever": method,
                "status": status,
                "reference_answer": (
                    item["reference_answer"]
                ),
                "known_gaps": item["known_gaps"],
                "retrieved_chunks": results,
                "context": context,
                "generated_answer": answer,
                "evaluation": evaluation,
                "retrieval_seconds": timings[method],
                "generation_seconds": generation_time,
                "end_to_end_seconds": (
                    timings[method] + generation_time
                ),
            }

            report["results"].append(record)
            print_result(record)

    return report


def print_result(record):
    print("\n" + "=" * 70)

    print("ID:", record["id"])
    print("Category:", record["category"])
    print("Retriever:", record["retriever"].upper())
    print("Status:", record["status"])
    print("Question:", record["question"])

    print("\nReference answer:")
    print(record["reference_answer"])

    print("\nGenerated answer:")
    print(record["generated_answer"] or "Not generated")

    print("\nRetrieved evidence:")

    for rank, hit in enumerate(
        record["retrieved_chunks"], start=1
    ):
        print(
            f"Rank {rank}: {hit['source']} "
            f"| Chunk {hit['chunk_id']}"
        )

    evidence = record["evaluation"]["evidence"]
    coverage = evidence["evidence_coverage"]

    print(
        "\nEvidence coverage:",
        f"{coverage:.2%}"
        if coverage is not None else "N/A",
    )

    concepts = record["evaluation"]["concepts"]

    if concepts is not None:
        coverage = concepts["concept_coverage"]

        print(
            "Concept coverage:",
            f"{coverage:.2%}"
            if coverage is not None else "N/A",
        )
        print(
            "Matched concepts:",
            concepts["matched_concepts"],
        )
        print(
            "Missing concepts:",
            concepts["missing_concepts"],
        )
    else:
        print("Concept coverage: N/A")

    print(
        f"\nRetrieval time: "
        f"{record['retrieval_seconds']:.4f}s"
    )
    print(
        f"Generation time: "
        f"{record['generation_seconds']:.4f}s"
    )
    print(
        f"End-to-end time: "
        f"{record['end_to_end_seconds']:.4f}s"
    )


def main():
    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "--retriever",
        choices=(*METHODS, "all"),
        default="faiss",
    )

    parser.add_argument(
        "--ids",
        nargs="+",
        help="Evaluate selected question IDs",
    )

    parser.add_argument(
        "--output",
        type=Path,
        help="Save results to a new JSON file",
    )

    args = parser.parse_args()

    if args.output and args.output.exists():
        parser.error(
            "Output already exists. "
            "Choose a new filename."
        )

    report = evaluate_generation(
        retriever=args.retriever,
        ids=args.ids,
    )

    if args.output:
        with args.output.open(
            "x", encoding="utf-8"
        ) as file:
            json.dump(report, file, indent=2)

        print("\nSaved report:", args.output)


if __name__ == "__main__":
    main()