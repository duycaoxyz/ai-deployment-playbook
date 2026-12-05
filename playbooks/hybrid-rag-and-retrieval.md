# Hybrid RAG and Retrieval Playbook

Production checklist for document search and RAG systems built for internal agents or enterprise clients.

## 1. Score every change on an eval set

No retrieval change ships without a before-and-after score on a golden eval set (`eval/golden.jsonl`).

- Mine real user queries rather than copying document headings.
- Include explicit negative queries (`{"q": "...", "negative": true}`) that the corpus cannot answer. A RAG system that marks every query "confident" injects noise into every turn.
- Score retrieval independently of generation: `hit@1`, `hit@4`, `MRR@10`, and `confident` rate on positives vs negatives.
- Run evals against an index snapshot before deploying.

## 2. Structure-aware chunking

- Split on Markdown/document headings and carry the full heading path (`File > Section > Subsection`) inside each chunk.
- Split only long sections (~1,600 chars with ~200-char overlap on line breaks).
- Embed the file path and heading path alongside the body text.
- For logs and CSVs, index tail slices so recency queries hit the latest entries.

## 3. Hybrid search with Reciprocal Rank Fusion

Run keyword search (SQLite FTS5 with BM25, weighting paths and headings above body) side by side with dense vector search (1024-dim local GPU embeddings), and merge via RRF (`1 / (60 + rank)`).

- Exact names, SKUs, and IDs require keywords; paraphrased conceptual queries require vectors.
- Avoid requiring all keywords (`AND`-first) or blind pseudo-relevance feedback when embeddings are offline; both degraded `hit@4` in measured evals.

## 4. Source priors and staleness markers

- **Source weighting:** Boost authoritative notes (`1.5x`) and demote high-volume bulk exports (`0.6x`: chat dumps, scan shards, TSV tables). In production evals on a 127k-chunk index, this single change raised keyword-only `hit@4` from `0.59` to `0.78`.
- **Staleness markers:** Flag files or sections opening with `SUPERSEDED`, `DEPRECATED`, or `Status: retired`. Demote them (`0.6x`) and return `"stale": true` so downstream agents seek the live document.

## 5. Citations, refusal, and loud degradation

- Every returned passage carries its path, heading, and modification date.
- Separate "found passages" from "found the answer": automatic context prefetch injects only when cosine similarity `>= 0.5` (or >= 2/3 keyword coverage in keyword mode).
- When the embedding service is offline, degrade loudly (`"degraded": true, "basis": "keywords"`) with a 60-second circuit breaker instead of timing out or failing silently.
- For multi-user enterprise deployments, enforce document ACL/permission metadata at search-index query time, never inside the LLM prompt.
