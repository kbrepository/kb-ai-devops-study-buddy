"""Offline regression tests; synthetic embeddings verify wiring, not relevance."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from agent import corpus
from agent.faiss_store import load_faiss_index, load_faiss_metadata
from agent.markdown_chunker import split_markdown
from agent.rag_evaluator import evaluate_evidence
from build_corpus import embed, prepare, resolve_anchor
from evaluate_retrieval import evaluate_retrieval, validate_dataset


class ChunkerTests(unittest.TestCase):
    def test_sections_keep_ancestors_and_fenced_code(self):
        content = """# Guide
## Topic
A paragraph.

```bash
# not a heading

echo hello
```

Another paragraph.

## Different
Text here.
"""
        chunks = split_markdown(content, target_words=8)
        self.assertEqual([c.heading_path for c in chunks],
                         [("Guide", "Topic")] * 3 + [("Guide", "Different")])
        self.assertTrue(all(c.content.startswith("# Guide\n## ") for c in chunks))
        self.assertIn("```bash\n# not a heading\n\necho hello\n```", chunks[1].content)

    def test_no_heading_still_preserves_paragraphs(self):
        chunks = split_markdown("alpha beta\n\ngamma delta", target_words=2)
        self.assertEqual([c.content for c in chunks], ["alpha beta", "gamma delta"])

    def test_empty_sections_and_unclosed_fences(self):
        self.assertEqual(split_markdown("# Heading\n\n---\n"), [])
        with self.assertRaisesRegex(ValueError, "Unclosed"):
            split_markdown("## Section\n```yaml\nfoo: bar")
        with self.assertRaises(ValueError):
            split_markdown("hi", target_words=0)

    def test_lists_tables_and_alternative_fences_keep_formatting(self):
        content = "## Topic\n- one\n- two\n\n| a | b |\n|---|---|\n| x | y |\n\n~~~\n# literal\n~~~"
        chunks = split_markdown(content, target_words=4)
        self.assertIn("- one\n- two", chunks[0].content)
        self.assertIn("| a | b |\n|---|---|\n| x | y |", chunks[1].content)
        self.assertIn("~~~\n# literal\n~~~", chunks[2].content)


class CorpusTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(temp) / "corpora"
        self.enterContext(patch.object(corpus, "CORPUS_DIR", self.root))
        self.enterContext(patch("boto3.client", side_effect=AssertionError("Unexpected AWS call")))
        self.enterContext(patch.dict(os.environ, {"RAG_CORPUS": "v0.9-expanded"}))

    def test_versioned_datasets_and_eks_category(self):
        first = prepare("v0.9-markdown")
        second = prepare("v0.9-expanded")
        self.assertNotIn("kubernetes/eks-deployment.md", first["sources"])
        self.assertEqual({k: v for k, v in second["sources"].items()
                          if k != "kubernetes/eks-deployment.md"}, first["sources"])
        for version, category in (("v0.9-markdown", "partially_answerable"), ("v0.9-expanded", "answerable")):
            with patch.dict(os.environ, {"RAG_CORPUS": version}):
                rows = load_faiss_metadata()
                for name in ("retrieval_dataset.json", "retrieval_holdout.json"):
                    dataset = json.loads(corpus.resolve_dataset(name).read_text())
                    validate_dataset(dataset, rows)
                    # Original question IDs and text are unchanged.
                    old = json.loads((Path("evaluation") / name).read_text())
                    self.assertEqual([(r["id"], r["question"]) for r in dataset],
                                     [(r["id"], r["question"]) for r in old])
                cases = json.loads(corpus.resolve_dataset("generation_dataset.json").read_text())
                self.assertEqual(next(c for c in cases if c["id"] == "gen_partial_001")["category"], category)
                for case in cases:
                    coverage = evaluate_evidence(case["expected_evidence"], rows)["evidence_coverage"]
                    self.assertEqual(coverage, 1.0 if case["expected_evidence"] else None)
                report = evaluate_retrieval("bm25")
                self.assertEqual(report["corpus"], version)
                self.assertEqual(report["questions"], 12)
        self.assertEqual(evaluate_retrieval("bm25", Path("evaluation/retrieval_eks.json"))["questions"], 4)

    def test_stale_artifacts_and_replay_fail_closed(self):
        prepare("v0.9-expanded")
        with self.assertRaises(FileExistsError):
            prepare("v0.9-expanded")
        with self.assertRaisesRegex(ValueError, "Historical replay"):
            evaluate_retrieval("all", replay=True)
        with self.assertRaises(ValueError):
            corpus.resolve_dataset("retrieval_dataset.json", Path("/tmp/retrieval_dataset.json"))
        path = self.root / "v0.9-expanded" / corpus.METADATA
        path.write_text(path.read_text() + " ")
        with self.assertRaisesRegex(ValueError, "does not match"):
            load_faiss_metadata()

    def test_missing_and_ambiguous_anchors_fail(self):
        matches = [{"source": "x", "chunk_id": i, "content": "a b"} for i in range(2)]
        with self.assertRaisesRegex(ValueError, "found 2"):
            resolve_anchor(matches, "x", "a b")
        with self.assertRaisesRegex(ValueError, "found 0"):
            resolve_anchor(matches, "x", "a c")

    def test_index_build_validation_and_search_wiring(self):
        from agent.faiss_search import faiss_search
        manifest = prepare("v0.9-expanded")
        with self.assertRaises(FileNotFoundError):
            load_faiss_index()
        with self.assertRaisesRegex(ValueError, "Invalid embedding"):
            embed("v0.9-expanded", lambda _: [0.0] * corpus.DIMENSION)
        self.assertNotIn(corpus.INDEX, corpus.load_manifest("v0.9-expanded")["artifacts"])

        i = 0
        def stub(_):
            nonlocal i
            x = np.zeros(corpus.DIMENSION, dtype=np.float32)
            x[i] = 1.0
            i += 1
            return x

        self.assertEqual(embed("v0.9-expanded", stub), manifest["chunks"])
        index = load_faiss_index()
        self.assertEqual(index.ntotal, len(load_faiss_metadata()))
        with patch("agent.faiss_search.get_embedding", return_value=index.reconstruct(0)):
            self.assertAlmostEqual(faiss_search("synthetic query")[0]["score"], 1.0)
            self.assertEqual(len(evaluate_retrieval("all", ids=["aws_001"])["summary"]), 3)
        with self.assertRaises(FileExistsError):
            embed("v0.9-expanded", stub)

    def test_generation_uses_updated_evidence_without_changing_prompt(self):
        from evaluate_generation import evaluate_generation

        prepare("v0.9-expanded")
        with patch("evaluate_generation.generate_notes_answer", return_value="Synthetic answer") as generate:
            report = evaluate_generation("bm25", ids=["gen_partial_001"])
        self.assertEqual(report["corpus"], "v0.9-expanded")
        record = report["results"][0]
        self.assertEqual(record["category"], "answerable")
        self.assertIn("kubernetes/eks-deployment.md", record["context"])
        self.assertEqual(record["evaluation"]["evidence"]["evidence_coverage"], 1)
        generate.assert_called_once_with(record["question"], record["context"], "bm25")

    def test_streamlit_candidate_bm25_is_offline(self):
        from streamlit.testing.v1 import AppTest

        prepare("v0.9-expanded")
        app = AppTest.from_file(str(Path("streamlit_app.py").resolve()), default_timeout=15).run()
        app.sidebar.radio[0].set_value("AI Notes Assistant (RAG)").run()
        app.radio[0].set_value("BM25").run()
        app.text_input[0].set_value("How do I configure kubectl to connect to a specific EKS cluster?")
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertIn("eks-deployment.md", app.code[0].value)
        self.assertTrue(any("v0.9-expanded" in c.value for c in app.caption))

    def test_original_metadata_is_not_replaced(self):
        original = Path("data/faiss_metadata.json").read_bytes()
        prepare("v0.9-expanded")
        self.assertEqual(Path("data/faiss_metadata.json").read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
