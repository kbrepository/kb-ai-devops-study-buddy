"""Summarize comparative RAG generation results."""

import argparse
import json
from pathlib import Path
from statistics import mean


METRICS = (
    "correctness",
    "faithfulness",
    "relevance",
    "completeness",
)


def average(values, percentage=False):
    values = [v for v in values if v is not None]

    if not values:
        return "N/A"

    result = mean(values)

    if percentage:
        return f"{result:.2%}"

    return f"{result:.4f}"


def summarize(report):
    for method in ("faiss", "bm25", "hybrid"):
        rows = [
            row for row in report["results"]
            if row["retriever"] == method
        ]

        if not rows:
            continue

        generated = [
            row for row in rows
            if row["status"] == "generated"
        ]

        judged = [
            row for row in generated
            if row.get("judge_status") == "completed"
            and isinstance(row.get("judge"), dict)
        ]

        print("\n" + "=" * 70)
        print("RETRIEVER:", method.upper())
        print("=" * 70)

        print("Total cases:", len(rows))
        print("Generated answers:", len(generated))
        print("No generated answer:", len(rows) - len(generated))
        print("Completed judgments:", len(judged))

        if generated:
            print(
                "Judge completion rate:",
                f"{len(judged) / len(generated):.2%}",
            )

        evidence = [
            row["evaluation"]["evidence"]["evidence_coverage"]
            for row in rows
        ]

        concepts = [
            row["evaluation"]["concepts"]["concept_coverage"]
            for row in rows
            if row["evaluation"]["concepts"] is not None
        ]

        print(
            "\nMean evidence coverage:",
            average(evidence, percentage=True),
        )

        print(
            "Mean lexical concept coverage:",
            average(concepts, percentage=True),
        )

        print("\n--- Experimental judge scores ---")

        for metric in METRICS:
            values = [
                row["judge"][metric]
                for row in judged
            ]

            print(
                f"{metric.capitalize()}:",
                average(values),
                f"(n={len(values)}, scale 0-2)",
            )

        flagged = sum(
            bool(
                row["judge"].get("unsupported_claims")
                or row["judge"].get(
                    "partially_supported_claims"
                )
            )
            for row in judged
        )

        print(
            "Answers flagged for grounding issues:",
            f"{flagged}/{len(judged)}",
        )

        print("\n--- Performance metrics ---")

        print(
            "Average retrieval latency:",
            average([
                row["retrieval_seconds"]
                for row in rows
            ]),
            "seconds",
        )

        print(
            "Average generation latency:",
            average([
                row["generation_seconds"]
                for row in generated
            ]),
            "seconds",
        )

        print(
            "Average end-to-end latency:",
            average([
                row["end_to_end_seconds"]
                for row in generated
            ]),
            "seconds",
        )

        print(
            "Average judge latency:",
            average([
                row.get("judge_seconds")
                for row in generated
            ]),
            "seconds",
        )

        print("\n--- Insufficient knowledge cases ---")

        for row in rows:
            if row["category"] == "answerable":
                continue

            judgment = row.get("judge") or {}

            print(
                row["id"],
                "|", row["category"],
                "|", row["status"],
                "| Judge:", row.get("judge_status", "N/A"),
                "| Abstention:",
                judgment.get("abstention", "N/A"),
            )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    args = parser.parse_args()

    report = json.loads(
        args.report.read_text(encoding="utf-8")
    )

    summarize(report)


if __name__ == "__main__":
    main()