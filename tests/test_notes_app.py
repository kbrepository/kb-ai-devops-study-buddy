"""Streamlit smoke tests with real local retrieval and no Bedrock requests."""

import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from agent.faiss_store import load_faiss_index


class NotesAssistantTests(unittest.TestCase):
    def setUp(self):
        self.aws = self.enterContext(patch("boto3.client", side_effect=AssertionError))
        self.app = AppTest.from_file(str(Path("streamlit_app.py").resolve()), default_timeout=15)
        self.app.run()
        self.app.sidebar.radio[0].set_value("AI Notes Assistant (RAG)").run()

    def search(self, method, question):
        self.app.radio[0].set_value(method).run()
        self.app.text_input[0].set_value(question)
        self.app.button[0].click().run()
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error)

    def test_local_bm25_and_empty_results(self):
        self.search("BM25", "How can I dedicate nodes to GPU workloads?")
        self.assertIn("Taints and Tolerations", self.app.code[0].value)
        self.assertTrue(any("BM25 score" in m.value for m in self.app.markdown))
        self.search("BM25", "nomatchingterm123")
        self.assertIn("No matching chunks", self.app.info[0].value)
        self.assertFalse(self.app.code)
        self.aws.assert_not_called()

    @patch("agent.bedrock_client.generate_notes_answer", return_value="Example answer")
    @patch("agent.faiss_search.get_embedding")
    def test_both_vector_modes_show_the_exact_context_passed_to_generation(self, embed, generate):
        embed.return_value = load_faiss_index().reconstruct(0)
        for mode, label in (("FAISS", "Cosine similarity"), ("Hybrid", "RRF score")):
            self.search(mode, "Terraform troubleshooting")
            self.assertTrue(any(label in m.value for m in self.app.markdown))
            self.assertEqual(self.app.code[0].value.count("Chunk ID: "), 3)
            generate.assert_called_with("Terraform troubleshooting", self.app.code[0].value, mode)
        self.assertTrue(any("FAISS rank" in c.value for c in self.app.caption))
        self.assertEqual(embed.call_count, 2)
        self.aws.assert_not_called()
