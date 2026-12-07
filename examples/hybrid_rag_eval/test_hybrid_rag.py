import unittest
from hybrid_rag import Chunk, HybridIndex
from eval_harness import GOLDEN_EVAL, SAMPLE_CORPUS, run_eval


class HybridRagTests(unittest.TestCase):
    def setUp(self) -> None:
        self.idx = HybridIndex()
        self.idx.add_chunks(SAMPLE_CORPUS)

    def test_golden_eval_passes_gate(self) -> None:
        m = run_eval(self.idx, GOLDEN_EVAL, top_k=3)
        self.assertGreaterEqual(m["recall_at_k"], 0.95)
        self.assertGreaterEqual(m["mrr"], 0.90)
        self.assertEqual(m["refusal_accuracy"], 1.0)

    def test_degraded_mode_when_embedder_fails(self) -> None:
        def broken(_: str) -> list[float]:
            raise RuntimeError("embedder offline")

        idx = HybridIndex(embed_fn=None)
        idx.add_chunks(SAMPLE_CORPUS)
        idx.embed_fn = broken
        res = idx.search("ROCm idle power 7900 XTX", top_k=2)
        self.assertTrue(res.degraded_mode)
        self.assertFalse(res.refused)
        self.assertEqual(res.hits[0].doc_id, "doc-rocm")

    def test_refuses_unknown_topic(self) -> None:
        res = self.idx.search("lunar regolith mining permits in Antarctica", top_k=3)
        self.assertTrue(res.refused)


if __name__ == "__main__":
    unittest.main()
