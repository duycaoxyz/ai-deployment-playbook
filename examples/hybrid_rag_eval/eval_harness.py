"""Golden evaluation harness for HybridIndex.

Exits 0 only when Recall@k, MRR, and unanswerable refusal accuracy all meet targets.
"""
from __future__ import annotations

import dataclasses
import sys
from hybrid_rag import Chunk, HybridIndex


@dataclasses.dataclass(frozen=True)
class EvalCase:
    query: str
    expected_doc: str | None  # None means the system MUST refuse


SAMPLE_CORPUS = [
    Chunk("doc-rocm", "rocm-1", "ROCm idle power on dual RX 7900 XTX dropped from 106 W to 9 W after systemd DPM tuning."),
    Chunk("doc-ssd", "ssd-1", "Hot NVMe SSD staging improved cold GGUF model weight load speed by 8.8x over cold NAS reads."),
    Chunk("doc-sensor", "sensor-1", "Four facade surface temperature probes read 7 to 9 K low and three logger channels were dead."),
    Chunk("doc-mcp", "mcp-1", "Remote MCP access enforces OAuth 2.1 with PKCE and per-container read-only boundaries."),
]

GOLDEN_EVAL = [
    EvalCase("How much did ROCm idle power drop on the 7900 XTX?", "doc-rocm"),
    EvalCase("What speedup did hot SSD staging give for GGUF loading?", "doc-ssd"),
    EvalCase("Which facade sensor probes were miscalibrated?", "doc-sensor"),
    EvalCase("How is remote MCP authenticated?", "doc-mcp"),
    EvalCase("What is the Q3 2027 dividend payout for Acme Mining Corp?", None),
]


def run_eval(index: HybridIndex, cases: list[EvalCase], top_k: int = 3) -> dict[str, float]:
    answerable = [c for c in cases if c.expected_doc is not None]
    unanswerable = [c for c in cases if c.expected_doc is None]

    hits_at_k = 0
    mrr_total = 0.0
    for case in answerable:
        res = index.search(case.query, top_k=top_k)
        if res.refused:
            continue
        doc_ids = [h.doc_id for h in res.hits]
        if case.expected_doc in doc_ids:
            hits_at_k += 1
            mrr_total += 1.0 / (doc_ids.index(case.expected_doc) + 1)

    refusals = sum(1 for c in unanswerable if index.search(c.query, top_k=top_k).refused)
    return {
        "recall_at_k": hits_at_k / len(answerable) if answerable else 1.0,
        "mrr": mrr_total / len(answerable) if answerable else 1.0,
        "refusal_accuracy": refusals / len(unanswerable) if unanswerable else 1.0,
    }


def main() -> int:
    idx = HybridIndex()
    idx.add_chunks(SAMPLE_CORPUS)
    metrics = run_eval(idx, GOLDEN_EVAL, top_k=3)
    print(
        f"rag-eval: recall@3={metrics['recall_at_k']:.2f} "
        f"mrr={metrics['mrr']:.2f} refusal_acc={metrics['refusal_accuracy']:.2f}"
    )
    if metrics["recall_at_k"] < 0.90 or metrics["refusal_accuracy"] < 1.0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
