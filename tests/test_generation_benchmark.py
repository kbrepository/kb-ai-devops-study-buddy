"""Offline integrity checks for the frozen v0.8 diagnostic benchmark.

These tests check the recorded evidence, not the correctness of new model
answers. They require neither AWS credentials nor generated indexes.
"""
import json
from collections import Counter
from pathlib import Path
from statistics import mean
import unittest


class GenerationBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = (
            Path(__file__).resolve().parents[1]
            / "evaluation"
            / "generation_benchmark_v0_8.json"
        )
        cls.benchmark = json.loads(path.read_text(encoding="utf-8"))
        cls.cases = cls.benchmark["cases"]

    def test_case_counts_and_unique_identifiers(self):
        self.assertEqual(len(self.cases), 27)
        self.assertEqual(
            len({(c["retriever"], c["id"]) for c in self.cases}), 27
        )
        for retriever in ("faiss", "bm25", "hybrid"):
            cases = [c for c in self.cases if c["retriever"] == retriever]
            self.assertEqual(
                Counter(c["category"] for c in cases),
                {"answerable": 6, "partially_answerable": 1, "unanswerable": 2},
            )
            self.assertTrue(all(c["status"] == "generated" for c in cases))

    def test_recorded_coverage_and_latency(self):
        expected = {
            "faiss": (5 / 7, 0.6389, 3.3605),
            "bm25": (1.0, 0.8056, 1.7288),
            "hybrid": (6 / 7, 0.6389, 3.3686),
        }
        for retriever, (coverage, concepts, latency) in expected.items():
            with self.subTest(retriever=retriever):
                cases = [c for c in self.cases if c["retriever"] == retriever]
                evidence = [
                    c["evidence_coverage"]
                    for c in cases
                    if c["evidence_coverage"] is not None
                ]
                lexical = [
                    c["concept_coverage"]
                    for c in cases
                    if c["concept_coverage"] is not None
                ]
                self.assertEqual(len(evidence), 7)
                self.assertEqual(len(lexical), 6)
                self.assertAlmostEqual(mean(evidence), coverage, places=6)
                self.assertAlmostEqual(mean(lexical), concepts, places=4)
                self.assertAlmostEqual(
                    mean(c["end_to_end_seconds"] for c in cases),
                    latency,
                    places=4,
                )
                for c in cases:
                    self.assertAlmostEqual(
                        c["retrieval_seconds"] + c["generation_seconds"],
                        c["end_to_end_seconds"],
                        places=6,
                    )

    def test_judge_completion_and_failure_counts(self):
        self.assertEqual(
            Counter(
                c["retriever"]
                for c in self.cases
                if c["judge_status"] == "completed"
            ),
            {"faiss": 2, "bm25": 6, "hybrid": 7},
        )
        self.assertEqual(
            Counter(c["judge_error_type"] for c in self.cases),
            {None: 15, "validation": 10, "connection": 2},
        )
        for c in self.cases:
            if c["judge_status"] != "completed":
                self.assertIsNone(c["judge_scores"])

    def test_known_abstention_disagreement_is_preserved(self):
        """Retain the known judge error rather than normalizing it away."""
        unknown = [c for c in self.cases if c["category"] == "unanswerable"]
        self.assertEqual(len(unknown), 6)
        for c in unknown:
            self.assertIsNone(c["evidence_coverage"])
            self.assertIsNone(c["concept_coverage"])
            self.assertEqual(c["review"], "appropriate_abstention")
            self.assertEqual(c["judge_status"], "completed")
            self.assertEqual(c["judge_abstention"], "missing")


if __name__ == "__main__":
    unittest.main()
