"""Run with python -m unittest discover -s tests -v from the repository root."""

import math
import unittest
from pathlib import Path
from unittest.mock import patch

from agent.bm25_search import BM25Index, tokenize
from agent.faiss_store import load_faiss_index, load_faiss_metadata
from agent.hybrid_search import hybrid_search, reciprocal_rank_fusion
from evaluate_retrieval import (
    evaluate_retrieval,
    load_dataset,
    metrics,
    validate_dataset,
)
from evaluation.replay import load_replay


def chunk(text, number=1, source="a.md"):
    return {"source": source, "chunk_id": number, "content": text}


class BM25Tests(unittest.TestCase):
    def test_tokens_and_identifiers(self):
        self.assertEqual(
            tokenize("How do I use create_before_destroy? OOMKilled!"),
            ["use", "create", "before", "destroy", "oomkilled"],
        )

    def test_document_frequency_counts_documents_and_not_occurrences(self):
        rows = [chunk("gpu gpu cpu"), chunk("cpu", 2)]
        index = BM25Index(rows)
        first, second = index.search("GPU gpu cpu")
        # N=2, average length=2. Check TF saturation and length penalty by hand.
        penalty = 1.5 * (0.25 + 0.75 * 3 / 2)
        expected = math.log(2) * 5 / (2 + penalty) + math.log(1.2) * 2.5 / (1 + penalty)
        self.assertAlmostEqual(first["score"], expected)
        self.assertEqual(first["matched_terms"], ["gpu", "cpu"])
        self.assertEqual(second["matched_terms"], ["cpu"])
        self.assertEqual(index.search("gpu"), index.search("gpu gpu"))
        self.assertNotIn("score", rows[0])

    def test_empty_terms_and_unknown_queries_have_no_hits(self):
        index = BM25Index([chunk("---"), chunk("and the", 2)])
        for query in ("", "??", "the", "absent"):
            self.assertEqual(index.search(query), [])
        self.assertEqual(BM25Index([chunk("gpu")]).search("cpu"), [])

    def test_ties_use_metadata_order_and_zero_is_a_valid_chunk_id(self):
        index = BM25Index([chunk("gpu", 5), chunk("gpu", 0)])
        self.assertEqual([row["chunk_id"] for row in index.search("GPU")], [5, 0])
        self.assertEqual(len(index.search("GPU", 1)), 1)

    def test_invalid_parameters(self):
        with self.assertRaises(ValueError):
            BM25Index([])
        for kwargs in ({"k1": 0}, {"b": 1.1}):
            with self.assertRaises(ValueError):
                BM25Index([chunk("x")], **kwargs)
        with self.assertRaises(ValueError):
            BM25Index([chunk("x")]).search("x", 0)


class FusionTests(unittest.TestCase):
    def test_fusion_uses_ranks_and_both_parts_of_chunk_identity(self):
        a = dict(chunk("first"), score=5000)
        shared = dict(chunk("shared", 2), score=-1)
        b = dict(chunk("different source", source="b.md"), score=99)
        fused = reciprocal_rank_fusion([a, shared], [b, shared])
        self.assertEqual(
            [hit["content"] for hit in fused], ["shared", "first", "different source"]
        )
        self.assertAlmostEqual(fused[0]["score"], 2 / 62)
        self.assertEqual((fused[0]["faiss_rank"], fused[0]["bm25_rank"]), (2, 2))
        self.assertIsNone(fused[1]["bm25_rank"])
        self.assertEqual(shared["score"], -1)

    def test_duplicate_does_not_vote_twice_and_single_list_works(self):
        a, b = chunk("a"), chunk("b", 2)
        fused = reciprocal_rank_fusion([a, a], [b], rrf_k=0)
        self.assertEqual([row["score"] for row in fused], [1, 1])
        self.assertEqual(reciprocal_rank_fusion([], [b, a], top_k=1)[0]["content"], "b")
        self.assertEqual(reciprocal_rank_fusion([], []), [])

    def test_invalid_depth_and_constant(self):
        with self.assertRaises(ValueError):
            reciprocal_rank_fusion([], [], rrf_k=-1)
        with self.assertRaises(ValueError):
            hybrid_search("gpu", candidate_k=2)


class EvaluationTests(unittest.TestCase):
    def test_denominator_includes_misses_and_hits_beyond_cutoff_are_excluded(self):
        stats = metrics([1, 3, 4, None])
        self.assertEqual(stats["hit_at_1"], 0.25)
        self.assertEqual(stats["hit_at_3"], 0.5)
        self.assertAlmostEqual(stats["mrr_at_3"], (1 + 1 / 3) / 4)

    def test_holdout_is_separate_and_labels_exist(self):
        original = load_dataset()
        holdout = load_dataset(Path("evaluation/retrieval_holdout.json"))
        validate_dataset(holdout, load_faiss_metadata())
        for key in ("id", "question"):
            self.assertTrue({row[key] for row in original}.isdisjoint(row[key] for row in holdout))

    def test_stale_replay_and_unknown_labels_are_rejected(self):
        changed = load_dataset()
        changed[0]["expected_chunk_id"] = 999
        metadata = load_faiss_metadata()
        with self.assertRaises(ValueError):
            validate_dataset(changed, metadata)
        with self.assertRaises(ValueError):
            load_replay(changed, metadata)
        with self.assertRaises(ValueError):
            load_replay(load_dataset(), metadata[::-1])
        with self.assertRaises(ValueError):
            evaluate_retrieval("all", replay=True, candidates=10)

    @patch("evaluate_retrieval.load_faiss_index", side_effect=AssertionError)
    def test_offline_replay_reproduces_baseline_and_scores_all_methods(self, _):
        report = evaluate_retrieval("all", replay=True)
        self.assertEqual(report["questions"], 12)
        for name, first, top3, mrr in [
            ("faiss", 9, 10, (9 + 1 / 3) / 12),
            ("bm25", 10, 11, 10.5 / 12),
            ("hybrid", 9, 12, (9 + 1 / 3 + 1 / 2 + 1 / 2) / 12),
        ]:
            stats = report["summary"][name]
            self.assertEqual(stats["hit_at_1"], first / 12)
            self.assertEqual(stats["hit_at_3"], top3 / 12)
            self.assertAlmostEqual(stats["mrr_at_3"], mrr)
            self.assertIsNone(stats["mean_seconds"])

    def test_candidate_depth_is_distinct_from_the_three_scored_results(self):
        report = evaluate_retrieval("all", replay=True, candidates=10, ids=["k8s_003"])
        result = report["queries"][0]["results"]["hybrid"]
        self.assertEqual(result["matching_rank"], 4)
        self.assertEqual(len(result["top_3"]), 3)
        self.assertEqual(report["summary"]["hybrid"]["hit_at_3"], 0)


class IndexIntegrationTests(unittest.TestCase):
    @patch("agent.faiss_search.get_embedding")
    def test_real_index_and_single_embedding_per_query(self, embed):
        # A stored document vector checks wiring only, never query relevance.
        index = load_faiss_index()
        embed.return_value = index.reconstruct(0)
        result = evaluate_retrieval("all", ids=["aws_001", "aws_002"])
        self.assertEqual(embed.call_count, 2)
        for row in result["queries"]:
            dense = row["results"]["faiss"]["top_3"]
            self.assertEqual(dense[0]["source"], load_faiss_metadata()[0]["source"])
            self.assertAlmostEqual(dense[0]["score"], 1.0, places=5)
            self.assertEqual(len(row["results"]["hybrid"]["top_3"]), 3)
            self.assertGreaterEqual(
                row["results"]["hybrid"]["seconds"], row["results"]["faiss"]["seconds"]
            )

    @patch("agent.faiss_search.get_embedding")
    def test_incompatible_index_fails_before_bedrock(self, embed):
        from agent.faiss_search import faiss_search

        with self.assertRaisesRegex(ValueError, "out of sync"):
            faiss_search("query", metadata=[chunk("x")], index=load_faiss_index())
        embed.assert_not_called()
