# AI Deployment Playbook

Production standards, architecture playbooks, and runnable QA linters distilled from operating multi-server AI infrastructure, bare-metal local GPU inference, hybrid RAG, and autonomous agent workflows.

Every document here reflects rules earned from real production failures and measured benchmarks, sanitized for public reuse.

## Playbooks

| Playbook | Focus | Summary |
|---|---|---|
| [Local GPU Inference](playbooks/local-gpu-inference.md) | Bare-metal AMD and Tenstorrent serving | VRAM-only policy, `Strata-rdna3` + DFlash2 (244 tok/s), ROCm 106 W to 9 W idle fix, NVMe staging (8.8x load), EPYC + Blackhole `p150a` rig |
| [Hybrid RAG and Retrieval](playbooks/hybrid-rag-and-retrieval.md) | Eval-gated document search | Golden eval sets with negatives, heading-aware chunking, FTS5 + vector RRF, source/staleness weighting, loud degradation |
| [Multi-Agent Workflows](playbooks/multi-agent-workflows.md) | Orchestration and verification | Pipeline over barrier, typed schemas, 3-skeptic adversarial verification, loop-until-dry discovery, downward model tiering |
| [Design and QA Standards](playbooks/design-and-qa-standards.md) | Visual-first UI and mobile QA | Show-don't-tell word budgets, dyslexia-friendly type, 390 px mobile failure prevention, non-destructive restyle protocol |
| [Anti-Slop Writing](playbooks/anti-slop-writing.md) | Enterprise prose quality | Removing contrast tics, puffery, announcement lines, and over-corrected restrained-voice templates |
| [Security and MCP Hardening](playbooks/security-and-mcp-hardening.md) | Production agent boundaries | OAuth 2.1 PKCE remote MCP, realpath secret denylists, isolated container topology, fail-closed checks |

## Runnable Reference Implementations

Production-pattern Python examples with zero-dependency `unittest` suites:

- **[`examples/hybrid_rag_eval/`](examples/hybrid_rag_eval/):** SQLite FTS5 + 1024-dim cosine vector search with Reciprocal Rank Fusion, degraded FTS-only fallback, explicit refusal gate, and a golden evaluation runner (`eval_harness.py`).
- **[`examples/ask_the_data_fastapi/`](examples/ask_the_data_fastapi/):** FastAPI tool-calling telemetry analyst (works with Mistral API, `llama.cpp`, or vLLM via `LLM_BASE_URL`), deterministic Python query tools, anomaly/drift flagging, prompt-injection-tagged external snippets, and per-IP sliding-window rate limiting.
- **[`examples/data_assurance_pipeline/`](examples/data_assurance_pipeline/):** Audit-ready Bronze -> Silver -> Gold SQLite/SQL medallion pipeline with automated data-readiness gates (null ratio, dead channels, range bounds), PII redaction before LLM calls, and append-only JSONL audit logging.

```bash
# Run golden RAG eval gate and unit tests
cd examples/hybrid_rag_eval && python3 eval_harness.py && python3 -m unittest -v test_hybrid_rag.py

# Run deterministic telemetry tool and rate-limiter tests
cd examples/ask_the_data_fastapi && python3 -m unittest -v test_ask_the_data.py

# Run medallion SQL data-readiness, PII redaction, and audit-trail tests
cd examples/data_assurance_pipeline && python3 -m unittest -v test_pipeline.py
```

## Fleet Eval and HITL Quality Gates

Beyond the standalone Python examples above, the production fleet enforces quality and consistency across four automated layers:

- **Evaluation gates (`rag-eval`, `hermes-eval`):** Golden retrieval sets (answerable plus unanswerable refusal accuracy) and end-to-end agent tool-use regression checks.
- **Automated web QA (`site-qa`):** Headless Playwright audit at 390, 768, and 1440 px checking axe-core WCAG 2.2 AA, horizontal overflow, CLS, LCP, console errors, and third-party host leaks.
- **Human-in-the-loop review (`notes-panel`):** Split-screen highlight-and-comment feedback UI attached to generated pages, decks, and artifacts so reviewers pin timestamped edits directly to source sections.
- **GitOps drift detection (`fleet-standard-sync`):** Centralised read-only mirror and diff checks keeping skills, standards, and configs synchronized across isolated Proxmox containers.

## Runnable Tools

Sanitized production CLIs used in automated pre-ship checks, evals, and HITL review:

- [`tools/site-qa`](tools/site-qa): Playwright + axe-core WCAG 2.2 AA, CLS/LCP, mobile horizontal overflow, and 390/768/1440 px full-page screenshot QA.
- [`tools/rag-eval`](tools/rag-eval): Golden-set retrieval evaluation runner.
- [`tools/hermes-eval`](tools/hermes-eval): End-to-end LLM agent evaluation runner.
- [`tools/notes-panel`](tools/notes-panel): Split-screen HITL review and highlight-to-comment panel generator.
- [`tools/fleet-standard-sync`](tools/fleet-standard-sync): GitOps drift checker and standard sync CLI.
- [`tools/prose_lint.py`](tools/prose_lint.py) and [`tools/site_lint.py`](tools/site_lint.py): Zero-dependency Python 3 prose and UI anti-pattern linters.

```bash
# Flag AI writing tells, contrast tics, and announcement lines in docs or HTML
python3 tools/prose_lint.py path/to/doc.md

# Flag generated-UI anti-patterns and launch traps in web source
python3 tools/site_lint.py path/to/site/
```

## Live Companions

- Hardware specs, AU/USD pricing, 50-model Artificial Analysis v2 benchmarks, and 12 optimization levers: [ai.duycao.xyz](https://ai.duycao.xyz)
- Daily-refreshed 191-model Tenstorrent Blackhole `p150a` catalog: [ai.duycao.xyz/tenstorrent/](https://ai.duycao.xyz/tenstorrent/)
- Standalone single-device Blackhole TTNN port + custom L1 kernels: [muse-glimmer-1.5-p150a](https://github.com/duycaoxyz/muse-glimmer-1.5-p150a)
- Profile overview: [github.com/duycaoxyz](https://github.com/duycaoxyz)
