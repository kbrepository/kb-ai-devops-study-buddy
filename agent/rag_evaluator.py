"""Deterministic diagnostics for RAG generation evaluation."""

import re


def normalize_text(text):
    return " ".join(
        re.findall(r"[^\W_]+", text.casefold())
    )


def format_context(results):
    return "\n---\n".join(
        f"Source: {hit['source']}\n"
        f"Chunk ID: {hit['chunk_id']}\n\n"
        f"{hit['content'].rstrip()}"
        for hit in results
    )


def evaluate_evidence(expected_evidence, retrieved_chunks):
    expected = {
        (item["source"], item["chunk_id"])
        for item in expected_evidence
    }

    retrieved = {
        (item["source"], item["chunk_id"])
        for item in retrieved_chunks
    }

    matched = expected & retrieved
    missing = expected - retrieved

    coverage = (
        len(matched) / len(expected)
        if expected else None
    )

    return {
        "expected_count": len(expected),
        "matched_count": len(matched),
        "evidence_coverage": coverage,
        "matched_evidence": sorted(matched),
        "missing_evidence": sorted(missing),
    }


def evaluate_concepts(answer, expected_concepts):
    normalized_answer = normalize_text(answer)

    matched = []
    missing = []

    for concept in expected_concepts:
        normalized_concept = normalize_text(concept)

        if (
            normalized_concept
            and f" {normalized_concept} "
            in f" {normalized_answer} "
        ):
            matched.append(concept)
        else:
            missing.append(concept)

    coverage = (
        len(matched) / len(expected_concepts)
        if expected_concepts else None
    )

    return {
        "expected_concepts": expected_concepts,
        "matched_concepts": matched,
        "missing_concepts": missing,
        "concept_coverage": coverage,
    }


def evaluate_answer(item, answer, retrieved_chunks):
    evidence = evaluate_evidence(
        item["expected_evidence"],
        retrieved_chunks,
    )

    # Exact phrase matching is not suitable for
    # evaluating partial answers or abstention.
    concepts = (
        evaluate_concepts(
            answer, item["expected_concepts"]
        )
        if item["category"] == "answerable"
        and answer is not None
        else None
    )

    return {
        "evidence": evidence,
        "concepts": concepts,
    }