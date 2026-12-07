"""Eval-gated hybrid retrieval: SQLite FTS5 + cosine vector search with Reciprocal Rank Fusion.

Implements the core retrieval contract:
- Hybrid keyword (FTS5 BM25) + dense vector search fused via RRF.
- Degraded mode: falls back cleanly to FTS5-only if the vector embedder is offline.
- Explicit refusal gate: returns refused=True when evidence falls below threshold.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import re
import sqlite3
from typing import Callable, Iterable, Sequence

TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "for", "from",
    "how", "in", "is", "it", "of", "on", "or", "that", "the", "to", "was", "were",
    "what", "which", "who", "with",
})


def _terms(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS and len(t) > 1]


@dataclasses.dataclass(frozen=True)
class Chunk:
    doc_id: str
    chunk_id: str
    text: str
    source: str = "doc"
    weight: float = 1.0


@dataclasses.dataclass(frozen=True)
class Hit:
    chunk_id: str
    doc_id: str
    text: str
    score: float
    fts_rank: int | None
    vec_rank: int | None


@dataclasses.dataclass(frozen=True)
class SearchResult:
    query: str
    hits: list[Hit]
    refused: bool
    degraded_mode: bool
    reason: str


def hash_embed(text: str, dims: int = 1024) -> list[float]:
    """Deterministic unit-norm bag-of-terms embedding for offline tests/degraded runs."""
    vec = [0.0] * dims
    for tok in _terms(text):
        h = int(hashlib.blake2b(tok.encode("utf-8"), digest_size=8).hexdigest(), 16)
        vec[h % dims] += 1.0
    norm = math.sqrt(sum(x * x for x in vec))
    return [x / norm for x in vec] if norm > 0 else vec


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))


class HybridIndex:
    def __init__(
        self,
        db_path: str = ":memory:",
        embed_fn: Callable[[str], list[float]] | None = hash_embed,
        rrf_k: int = 60,
    ) -> None:
        self.conn = sqlite3.connect(db_path)
        self.embed_fn = embed_fn
        self.rrf_k = rrf_k
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS chunks (
                chunk_id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL,
                text TEXT NOT NULL,
                source TEXT NOT NULL,
                weight REAL NOT NULL DEFAULT 1.0,
                embedding TEXT
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                chunk_id UNINDEXED,
                text,
                tokenize='porter unicode61'
            );
            """
        )

    def add_chunks(self, chunks: Iterable[Chunk]) -> int:
        count = 0
        with self.conn:
            for c in chunks:
                emb = self.embed_fn(c.text) if self.embed_fn is not None else None
                self.conn.execute(
                    "INSERT OR REPLACE INTO chunks(chunk_id, doc_id, text, source, weight, embedding) VALUES (?, ?, ?, ?, ?, ?)",
                    (c.chunk_id, c.doc_id, c.text, c.source, c.weight, json.dumps(emb) if emb is not None else None),
                )
                self.conn.execute("DELETE FROM chunks_fts WHERE chunk_id = ?", (c.chunk_id,))
                self.conn.execute("INSERT INTO chunks_fts(chunk_id, text) VALUES (?, ?)", (c.chunk_id, c.text))
                count += 1
        return count

    def _fts_query(self, query: str, limit: int) -> list[str]:
        tokens = _terms(query)
        if not tokens:
            return []
        fts_expr = " OR ".join(f'"{t}"' for t in tokens)
        rows = self.conn.execute(
            "SELECT chunk_id FROM chunks_fts WHERE chunks_fts MATCH ? ORDER BY bm25(chunks_fts) LIMIT ?",
            (fts_expr, limit),
        ).fetchall()
        return [r[0] for r in rows]

    def _vec_query(self, query: str, limit: int) -> tuple[list[tuple[str, float]], bool]:
        if self.embed_fn is None:
            return [], True
        try:
            qvec = self.embed_fn(query)
        except Exception:
            return [], True
        scored: list[tuple[str, float]] = []
        for chunk_id, emb_json in self.conn.execute("SELECT chunk_id, embedding FROM chunks WHERE embedding IS NOT NULL"):
            sim = cosine(qvec, json.loads(emb_json))
            if sim > 0.0:
                scored.append((chunk_id, sim))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:limit], False

    def search(
        self,
        query: str,
        top_k: int = 5,
        min_rrf_score: float = 0.015,
        min_vec_sim: float = 0.20,
    ) -> SearchResult:
        fts_ids = self._fts_query(query, limit=top_k * 4)
        vec_hits, degraded = self._vec_query(query, limit=top_k * 4)

        fts_ranks = {cid: idx + 1 for idx, cid in enumerate(fts_ids)}
        vec_ranks = {cid: idx + 1 for idx, (cid, sim) in enumerate(vec_hits) if sim >= min_vec_sim}

        candidate_ids = set(fts_ranks) | set(vec_ranks)
        if not candidate_ids:
            return SearchResult(
                query=query,
                hits=[],
                refused=True,
                degraded_mode=degraded,
                reason="No lexical or vector match above threshold; refusing to answer.",
            )

        placeholders = ",".join("?" for _ in candidate_ids)
        meta = {
            row[0]: (row[1], row[2], row[3])
            for row in self.conn.execute(
                f"SELECT chunk_id, doc_id, text, weight FROM chunks WHERE chunk_id IN ({placeholders})",
                tuple(candidate_ids),
            )
        }

        hits: list[Hit] = []
        for cid in candidate_ids:
            doc_id, text, weight = meta[cid]
            score = 0.0
            if cid in fts_ranks:
                score += 1.0 / (self.rrf_k + fts_ranks[cid])
            if cid in vec_ranks:
                score += 1.0 / (self.rrf_k + vec_ranks[cid])
            score *= weight
            hits.append(
                Hit(
                    chunk_id=cid,
                    doc_id=doc_id,
                    text=text,
                    score=score,
                    fts_rank=fts_ranks.get(cid),
                    vec_rank=vec_ranks.get(cid),
                )
            )

        hits.sort(key=lambda h: h.score, reverse=True)
        hits = hits[:top_k]

        if not hits or hits[0].score < min_rrf_score:
            return SearchResult(
                query=query,
                hits=hits,
                refused=True,
                degraded_mode=degraded,
                reason=f"Top RRF score {hits[0].score:.4f} below gate {min_rrf_score:.4f}.",
            )

        return SearchResult(
            query=query,
            hits=hits,
            refused=False,
            degraded_mode=degraded,
            reason="ok",
        )
