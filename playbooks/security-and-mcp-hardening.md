# Security and MCP Hardening Playbook

Operational security patterns for self-hosted AI infrastructure, remote MCP servers, and multi-company isolation.

## Container and network isolation

- **Zero exposed application ports:** Bind all internal web apps, databases, and inference APIs to `127.0.0.1` or private LAN/WireGuard interfaces only. Terminate public HTTPS through an outbound tunnel and reverse proxy.
- **Strict tenant boundaries:** Isolate distinct organizations or client environments in separate Linux containers with read-only cross-inspection only where explicitly required; never cross-copy tenant data.
- **Fail-closed auth gates:** Gate private web routes via `forward_auth` before file serving, set `Cache-Control: private, no-store` on all authenticated paths so edge CDNs never cache private responses, and block `*.md`, `*.env`, and `*.log` at the proxy layer.

## Remote MCP server hardening

When exposing VM or enterprise tools to remote AI clients over Streamable HTTP:
- Require **OAuth 2.1 with PKCE** and explicit human Approve/Deny consent bound to the primary identity session.
- Enforce a hardcoded **credential and secret path denylist** evaluated *after* `realpath` resolution so symlinks cannot escape read/write boundaries.
- Log every tool invocation with timestamp, caller identity, and arguments to a restricted audit log (`0600`).
- Separate read-only inspection scopes from write/exec scopes.

## Pre-deployment hygiene

- Keep secrets out of git history and docs (`.env` files `0600` in dedicated secret directories, never logged or printed in agent transcripts).
- Run automated drift checks comparing live sockets, container configs, and API endpoints against infrastructure documentation weekly.
- Verify every backup write path and mount guard before bulk writes so unmounted volumes never shadow root disks.
