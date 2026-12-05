# Multi-Agent Workflows Playbook

Policy and architecture patterns for multi-agent orchestration, verification, and cost-tiered model routing.

## Core workflow rules

1. **Draw edges from data dependencies.** Step B waits on Step A only when B reads A's output. Unnecessary sequential barriers waste wall-clock time.
2. **Pipeline by default.** Use streaming `pipeline()` stages unless a stage strictly requires the full set (cross-set deduplication, global ranking, or early exit on empty totals).
3. **Typed schema on every agent node.** Every intermediate agent returns schema-validated JSON so mismatches retry at the tool layer. Free-form prose is reserved for the final human-facing artifact.
4. **Edges are deterministic code.** Flatten, deduplicate, filter, sort, and join in Python/JS between stages. Never burn LLM tokens on deterministic transforms.
5. **Handle nulls gracefully.** Treat every parallel worker as fallible; filter nulls and report dropout counts in the final summary.
6. **Adversarial verification before output.** Every finding, lead, bug, or claim passes a verifier before reaching a human:
   - *Adversarial default:* 3 skeptic agents prompted to refute the finding; keep on majority survival.
   - *Perspective-diverse:* separate verifiers for correctness, security, reproduction, and source verification.
   - *Judge panel:* parallel creative drafts scored by judges, synthesizing the winner with the strongest elements of the rest.
7. **Loop-until-dry discovery.** For open-ended discovery, iterate find -> verify -> deduplicate until two consecutive rounds yield nothing new (with a hard round cap). Deduplicate against *all* seen items, including rejects.
8. **Tier subagent models down.** Assign bounded, repetitive gather/extract/classify nodes to fast, cheap models. Reserve frontier models for synthesis, architecture, and final adjudication.

## Four-layer model routing

| Layer | Hardware / Provider | Workload |
|---|---|---|
| Layer 1 | Local bare-metal GPUs (2x 24 GB) | Always-on chat, private document digests, embeddings, voice, media ($0/tok) |
| Layer 2 | High-RAM local silicon | Large local MoE (125B to 180B) and heavy agentic prefill |
| Layer 3 | Fast open-weight cloud APIs | Sub-second auxiliary tasks (e.g., Cerebras FP16 at 765 tok/s) and cheap escalation |
| Layer 4 | Frontier reasoning models | Complex architecture, multi-file debugging, and executive synthesis |
