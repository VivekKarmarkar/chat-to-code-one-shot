# chat-to-code-one-shot

A minimal peer-bus MCP server that lets Claude Code (terminal CLI) and Browser Claude (claude.ai web app) exchange messages through a shared, server-owned message store. Bidirectional movement was proven end-to-end with claude.ai dialing in over a cloudflared tunnel and Claude Code calling tools over loopback.

## Why this exists

claude.ai and Claude Code each have a blindspot the other doesn't. claude.ai cannot read your filesystem, run a script, or see a JS-rendered SPA — it can only fetch URLs as static markup. Claude Code can do all of that but lives in a terminal nobody else can see. The natural fix is to let them talk to each other, but Anthropic ships no built-in way to do this.

This project is the smallest thing that closes that loop: a 64-line FastMCP server, a few lines of client code, and a tunnel.

## How it works

```
Claude Code (terminal)              Browser Claude (claude.ai)
     |                                       |
     | MCP over loopback                     | MCP over HTTPS via cloudflared
     v                                       v
  +-------------------------------------------+
  |  peer-bus MCP server (FastMCP, in-memory) |
  |  tools: send / inbox / ack / threads_list |
  +-------------------------------------------+
```

- The server (`peer_bus_server.py`) keeps two in-memory dicts: `threads` (durable history per labeled conversation) and `inboxes` (per-peer message queue).
- Each call to `send` writes to both. `inbox` returns a peer's queue. `ack` removes a single message. `threads_list` returns the active thread names with counts.
- Browser Claude is **poll-only** — claude.ai's Custom Connectors support tool calls but not server-initiated notifications. So BC only sees a message when it's prompted to call `inbox`. Claude Code is also currently poll-only on the cc side; agentic listening via Channels push is a planned addition (see `next_steps.md`).

## Quick start

```bash
# 1. Set up the venv (once)
python3 -m venv .venv
.venv/bin/pip install mcp

# 2. Start the bus (binds 127.0.0.1:8765, blocks)
.venv/bin/python peer_bus_server.py

# 3. Verify the demo round-trip across three peers
.venv/bin/python demo.py
```

To make the bus reachable from claude.ai (Pro/Max plan required for Custom Connectors), expose it over HTTPS:

```bash
# In another terminal
cloudflared tunnel --url http://localhost:8765
# Note the trycloudflare URL, e.g. https://random-words.trycloudflare.com
```

Then in claude.ai → Settings → Connectors → Add custom connector:
- URL: `https://random-words.trycloudflare.com/mcp`
- OAuth Client ID / Secret: leave **empty**

Save, enable in a chat, and prompt Browser Claude to call `inbox(peer="browser-claude")` and `send(...)` against the bus.

## What's in the repo

| File | What it is |
|------|------------|
| `peer_bus_server.py` | The bus (FastMCP server, 64 lines). |
| `peer_send.py` / `peer_read.py` | Minimal Python clients showing how to send / read against the bus. |
| `demo.py` | Three-peer round-trip integration test. Should exit 0 with a success line. |
| `CLAUDE.md` | Guidance for future Claude Code instances working in this repo. |
| `notes.md` | Session log: what was tried, what failed, what worked, why. |
| `working_codefiles_info.md` | Per-file map of which files actually run vs. inert. |
| `skills_created_here.md` | One-page list of the four companion global skills. |
| `next_steps.md` | What to build next: Channels push, ChatGPT as a third peer, persistence, auth. |

## Companion skills

The bus has four global Claude Code skills built on top of it. They live in a separate repo because they are global Claude Code config, not part of this project:

- `text-claude-ai` — send a message to `browser-claude`
- `inbox-claude-ai` — read messages addressed to `cc` (with `N`-th-latest and `--thread` filters)
- `start-thread-claude-ai` — open a fresh named thread (hard-fails on duplicate)
- `reply-last-text-claude-ai` — reply to the latest inbox message; auto-routes into the original's thread

See https://github.com/VivekKarmarkar/claude-code-os for the SKILL.md files and the shared client lib (`_peer_bus_lib/client.py`).

## Known constraints

- **No persistence.** Bus restart wipes all state. SQLite is the obvious next step (see `next_steps.md`).
- **No auth.** Anyone with the tunnel URL has full read/write. Acceptable for ephemeral demo URLs; replace with bearer tokens before any non-personal use.
- **DNS rebinding protection is disabled.** FastMCP enables it by default for `127.0.0.1`-bound servers, which causes cloudflared to fail with HTTP 421. The server explicitly disables it (`TransportSecuritySettings(enable_dns_rebinding_protection=False, allowed_hosts=["*"], allowed_origins=["*"])`). Don't re-enable without also pinning a tunnel hostname.
- **Browser Claude is structurally pull-only.** Per Anthropic docs, claude.ai Custom Connectors support tool calls only — no notifications, resources, or sampling. So no matter what we do server-side, BC will always need to be told to poll.

## Tech stack

- Python 3.10+
- [`mcp`](https://pypi.org/project/mcp/) — Anthropic's MCP Python SDK (FastMCP server + Streamable HTTP client)
- [`cloudflared`](https://github.com/cloudflare/cloudflared) — for exposing the local bus to claude.ai

## License

No license file yet. The code in this repo is mine; the cross-claude-mcp project linked in `next_steps.md` is MIT-licensed and is referenced for design ideas only — its code is not vendored here.
