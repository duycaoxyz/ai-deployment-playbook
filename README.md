# AI Deployment Playbook

Production standards, architecture playbooks, and runnable QA linters distilled from operating multi-server AI infrastructure, bare-metal local GPU inference, hybrid RAG, and autonomous agent workflows.

Every document here reflects rules earned from real production failures and measured benchmarks, sanitized for public reuse.

## Playbooks

| Playbook | Focus | Summary |
|---|---|---|
| [Local GPU Inference](playbooks/local-gpu-inference.md) | Bare-metal AMD & Tenstorrent serving | VRAM-only policy, ROCm 106 W to 9 W idle fix, T7 NVMe staging (8.8x load), drafter sweeps, 250 W thermal caps |
| [Hybrid RAG and Retrieval](playbooks/hybrid-rag-and-retrieval.md) | Eval-gated document search | Golden eval sets with negatives, heading-aware chunking, FTS5 + vector RRF, source/staleness weighting, loud degradation |
| [Multi-Agent Workflows](playbooks/multi-agent-workflows.md) | Orchestration and verification | Pipeline over barrier, typed schemas, 3-skeptic adversarial verification, loop-until-dry discovery, downward model tiering |
| [Design and QA Standards](playbooks/design-and-qa-standards.md) | Visual-first UI and mobile QA | Show-don't-tell word budgets, dyslexia-friendly type, 390 px mobile failure prevention, non-destructive restyle protocol |
| [Anti-Slop Writing](playbooks/anti-slop-writing.md) | Enterprise prose quality | Removing contrast tics, puffery, announcement lines, and over-corrected restrained-voice templates |
| [Security and MCP Hardening](playbooks/security-and-mcp-hardening.md) | Production agent boundaries | OAuth 2.1 PKCE remote MCP, realpath secret denylists, isolated container topology, fail-closed checks |

## Runnable tools

Zero-dependency Python 3 CLIs used in automated pre-ship checks:

```bash
# Flag AI writing tells, contrast tics, and announcement lines in docs or HTML
python3 tools/prose_lint.py path/to/doc.md

# Flag generated-UI anti-patterns and launch traps in web source
python3 tools/site_lint.py path/to/site/
```

## Live companion

- Hardware specs, AU/USD pricing, and 33-model verified benchmarks: [ai.duycao.xyz](https://ai.duycao.xyz)
- Profile overview: [github.com/duycaoxyz](https://github.com/duycaoxyz)
