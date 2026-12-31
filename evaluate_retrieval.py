"""Evaluate FAISS, BM25 and hybrid retrieval against the same chunk labels."""

import argparse
import json
import time
from pathlib import Path
from statistics import mean

from agent import corpus
from agent.bm25_search import BM25Index
from agent.faiss_store import load_faiss_index, load_faiss_metadata
from agent.hybrid_search import CANDIDATE_K, RRF_K, reciprocal_rank_fusion
from evaluation.replay import load_replay

DATASET_PATH = Path("evaluation/retrieval_dataset.json")
TOP_K = 3
METHODS = ("faiss", "bm25", "hybrid")


def load_dataset(path=DATASET_PATH):
    dataset = json.loads(path.read_text(encoding="utf-8"))
    if not dataset:
        raise ValueError("Evaluation dataset is empty.")
    return dataset


def validate_dataset(dataset, metadata):
    indexed = {(row["source"], row["chunk_id"]) for row in metadata}
    if len(indexed) != len(metadata):
        raise ValueError("Duplicate (source, chunk_id) in metadata.")

    ids = set()
    for item in dataset:
        if item["id"] in ids or not item["question"].strip():
            raise ValueError(f"Duplicate ID or empty question: {item['id']}")
        ids.add(item["id"])
        expected = (item["expected_source"], item["expected_chunk_id"])
        if expected not in indexed:
            raise ValueError(f"Expected chunk not found: {expected}")


def matching_rank(item, results):
    for rank, result in enumerate(results, start=1):
        if (
            result["source"] == item["expected_source"]
            and result["chunk_id"] == item["expected_chunk_id"]
        ):
            return rank
    return None


def metrics(ranks):
    """Ranks beyond the final answer context count as misses."""
    ranks = [rank if rank and rank <= TOP_K else None for rank in ranks]
    return {
        "hit_at_1": mean(rank == 1 for rank in ranks),
        "hit_at_3": mean(rank is not None for rank in ranks),
        "mrr_at_3": mean(1 / rank if rank else 0 for rank in ranks),
    }


def evaluate_retrieval(
    retriever="faiss",
    dataset_path=None,
    *,
    replay=False,
    candidates=None,
    rrf_k=RRF_K,
    ids=None,
):
    if retriever not in (*METHODS, "all"):
        raise ValueError(f"Unknown retriever: {retriever}")
    methods = METHODS if retriever == "all" else (retriever,)
    if candidates is None:
        candidates = CANDIDATE_K if "hybrid" in methods and not replay else TOP_K
    if candidates < TOP_K or rrf_k < 0:
        raise ValueError("Use at least 3 candidates and a nonnegative RRF constant.")
    if replay and retriever == "bm25":
        raise ValueError("BM25 is already offline. Omit --replay.")

    if replay and corpus.active_corpus() != corpus.BASELINE:
        raise ValueError("Historical replay is only valid for the v0.8 baseline metadata.")
    dataset_path = corpus.resolve_dataset("retrieval_dataset.json", dataset_path)
    dataset = load_dataset(dataset_path)
    metadata = load_faiss_metadata()
    validate_dataset(dataset, metadata)
    saved = load_replay(dataset, metadata) if replay else None
    if ids:
        unknown = set(ids) - {row["id"] for row in dataset}
        if unknown:
            raise ValueError(f"Unknown question IDs: {sorted(unknown)}")
        dataset = [row for row in dataset if row["id"] in ids]

    # Build/load once. A comparison shares both candidate lists with hybrid.
    if replay:
        for row in dataset:
            available = len(saved[row["id"]])
            if candidates > available:
                raise ValueError(f"{row['id']} has only {available} recorded candidates.")
    elif retriever != "bm25":
        from agent.faiss_search import faiss_search

        index = load_faiss_index()

    if retriever != "faiss":
        lexical = BM25Index(metadata)

    rows = []
    for item in dataset:
        query = item["question"]
        results = {}
        seconds = {}
        if replay:
            results["faiss"] = saved[item["id"]][:candidates]
        elif retriever != "bm25":
            start = time.perf_counter()
            results["faiss"] = faiss_search(
                query, top_k=candidates, metadata=metadata, index=index
            )
            seconds["faiss"] = time.perf_counter() - start

        if retriever != "faiss":
            start = time.perf_counter()
            results["bm25"] = lexical.search(query, top_k=candidates)
            seconds["bm25"] = time.perf_counter() - start

        if "hybrid" in methods:
            start = time.perf_counter()
            # Keep the whole union for diagnostics. Only the first 3 are scored.
            results["hybrid"] = reciprocal_rank_fusion(
                results["faiss"], results["bm25"], top_k=2 * candidates, rrf_k=rrf_k
            )
            fusion_seconds = time.perf_counter() - start
            if not replay:
                seconds["hybrid"] = seconds["faiss"] + seconds["bm25"] + fusion_seconds

        row = {**item, "results": {}}
        for method in methods:
            hits = results[method][:TOP_K]
            row["results"][method] = {
                "matching_rank": matching_rank(item, results[method]),
                "seconds": None if replay else seconds[method],
                "top_3": [{k: v for k, v in hit.items() if k != "content"} for hit in hits],
            }
        rows.append(row)

    summary = {}
    for method in methods:
        observations = [row["results"][method] for row in rows]
        summary[method] = metrics([r["matching_rank"] for r in observations])
        summary[method]["mean_seconds"] = (
            None if replay else mean(r["seconds"] for r in observations)
        )
    return {
        **corpus.corpus_info(),
        "dataset": str(dataset_path),
        "questions": len(rows),
        "chunks": len(metadata),
        "replay": replay,
        "candidates": candidates,
        "rrf_k": rrf_k,
        "summary": summary,
        "queries": rows,
    }


def print_report(report):
    if report["replay"]:
        print("OFFLINE REPLAY | v0.6 FAISS rankings | latency unavailable")
    print(f"Corpus: {report['corpus']}")
    print(f"Chunks: {report['chunks']} | Candidates per method: {report['candidates']}")
    if "hybrid" in report["summary"]:
        print(f"RRF constant: {report['rrf_k']} | Final context: {TOP_K}")

    for row in report["queries"]:
        print("\n" + "=" * 70)
        print(f"{row['id']} | Question: {row['question']}")
        print(f"Expected: {row['expected_source']} | Chunk {row['expected_chunk_id']}")
        for name, result in row["results"].items():
            label = result["matching_rank"] or "outside candidate list"
            print(f"{name.upper()} | Matching rank: {label}")
            for rank, hit in enumerate(result["top_3"], start=1):
                match = "MATCH" if rank == result["matching_rank"] else "NO MATCH"
                print(
                    f"Rank {rank}: {hit['source']} | Chunk {hit['chunk_id']} "
                    f"| Score {hit['score']:.6f} | {match}"
                )
            if result["seconds"] is not None:
                print(f"Retrieval time: {result['seconds']:.6f}s")

    print("\nRAG RETRIEVAL EVALUATION SUMMARY")
    print(f"Total questions: {report['questions']}")
    print("Method       Hit@1    Hit@3    MRR@3     Mean retrieval time")
    for name, stats in report["summary"].items():
        seconds = stats["mean_seconds"]
        latency = "n/a" if seconds is None else f"{seconds:.6f}s"
        print(
            f"{name.upper():<10} {stats['hit_at_1']:>7.2%}  {stats['hit_at_3']:>7.2%}  "
            f"{stats['mrr_at_3']:>7.4f}     {latency}"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--retriever", choices=(*METHODS, "all"), help="Default: faiss, or all when using --replay"
    )
    parser.add_argument("--dataset", type=Path, help="Logical dataset name; candidate mode resolves its versioned labels.")
    parser.add_argument(
        "--replay", action="store_true", help="Use recorded v0.6 FAISS rankings without AWS calls"
    )
    parser.add_argument(
        "--candidates", type=int, help="Per list, before fusion (live hybrid: 10, replay: 3)"
    )
    parser.add_argument("--rrf-k", type=int, default=RRF_K)
    parser.add_argument("--ids", nargs="+", help="Limit to selected question IDs")
    parser.add_argument("--output", type=Path, help="Write a new JSON report")
    args = parser.parse_args()
    if args.output and args.output.exists():
        parser.error(f"Output already exists: {args.output}. Choose a new filename.")
    try:
        report = evaluate_retrieval(
            args.retriever or ("all" if args.replay else "faiss"),
            args.dataset,
            replay=args.replay,
            candidates=args.candidates,
            rrf_k=args.rrf_k,
            ids=args.ids,
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print_report(report)
    if args.output:
        with args.output.open("x", encoding="utf-8") as file:
            json.dump(report, file, indent=2)
            file.write("\n")


if __name__ == "__main__":
    main()
