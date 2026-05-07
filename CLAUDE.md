# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project is

A minimal **peer-bus MCP server** that lets Claude Code (terminal CLI), Browser Claude (claude.ai web app), and any other MCP-capable client send and receive messages through a shared, server-owned message store. The bus is the substrate that makes "Claude Code talks to Browser Claude" actually work — two cloud agents and a terminal, three peers, one bus, real bidirectional message movement.

Architecture was confirmed working end-to-end: a public cloudflared tunnel exposes the local bus, claude.ai connects to it as a Custom Connector, and messages flow both directions in real time. This is the *poll-only* version (no MCP `notifications/message` push); Channels-based agentic listening is a future addition, not implemented here.

## Running the bus

```bash
# One-time setup
python3 -m venv .venv
.venv/bin/pip install mcp

# Start the bus (binds 127.0.0.1:8765, blocks)
.venv/bin/python peer_bus_server.py

# Verify the demo round-trip across three peers
.venv/bin/python demo.py
```

For claude.ai's Custom Connector to dial in (Pro/Max plan required), expose the local bus over HTTPS:

```bash
/tmp/cloudflared tunnel --url http://localhost:8765
# Connector URL becomes: https://<random>.trycloudflare.com/mcp
# In claude.ai → Settings → Connectors → Add custom: paste URL, leave OAuth fields empty.
```

There are no tests beyond `demo.py` and no build step.

## Architecture (the part that requires reading several files)

`peer_bus_server.py` is a FastMCP server exposing four tools — `send` / `inbox` / `ack` / `threads_list` — backed by two in-memory dicts (`threads`, `inboxes`). Threads are string-labeled message histories; inboxes are per-peer-id queues. Each `send` writes to both `threads[t]` (durable history) and `inboxes[to]` (active queue). State is wiped on restart.

The server **disables MCP's default DNS-rebinding protection** via `TransportSecuritySettings(enable_dns_rebinding_protection=False, allowed_hosts=["*"], allowed_origins=["*"])`. This is required because cloudflared's edge sends a `Host: <subdomain>.trycloudflare.com` header that FastMCP's default policy rejects with HTTP 421 ("Invalid Host header"). Do not re-enable this without also configuring `--http-host-header 127.0.0.1:8765` on cloudflared *and* extending `allowed_hosts` to include the tunnel hostname.

`peer_send.py` and `peer_read.py` are minimal Python clients that connect via `streamablehttp_client` — both spawn fresh stdio sessions but hit the same shared bus state. They are the cc-side example for "any MCP client on this machine can use the bus." `demo.py` chains three such clients (`browser-claude`, `cc`, `chatgpt`) through the bus to prove a multi-peer round-trip.

The unwrap pattern in client code is intentional: FastMCP wraps non-dict tool returns under `{"result": [...]}` in `structuredContent`. The `unwrap()` helper handles both shapes (dict vs result-wrapped list); the same logic lives in the global skill helper at `~/.claude/skills/_peer_bus_lib/client.py`.

## Coupled infrastructure outside this repo (important)

Four global Claude Code skills wrap this bus and live at `~/.claude/skills/`:

- `text-claude-ai` — send a message to `browser-claude` (positional body, optional `--thread`)
- `inbox-claude-ai` — read cc's inbox (optional `N` for Nth-latest, optional `--thread` filter)
- `start-thread-claude-ai` — open a fresh named thread; **hard-fails on duplicate name**
- `reply-last-text-claude-ai` — reply to the most recent message; auto-infers thread from the original

All four import a shared client at `~/.claude/skills/_peer_bus_lib/client.py` (its own venv with `mcp` installed). Configuration is read from `~/.claude/peer-bus.env`:

```
PEER_BUS_URL=http://127.0.0.1:8765/mcp
PEER_BUS_SELF=cc
PEER_BUS_PEER=browser-claude
PEER_BUS_THREAD=default
```

The skills all assume **the bus is running locally on this machine**. If the bus isn't up, every skill will fail with a connection error — that's the signal to come here and `python peer_bus_server.py` again.

## Known constraints (don't try to fix without context)

- **Browser Claude is poll-only.** claude.ai Custom Connectors support tool calls but not MCP server→client notifications (per Anthropic docs). So Browser Claude only sees a message when it's prompted to call `inbox`. The asymmetry is structural, not a bug.
- **No auth.** The bus accepts any peer name from any client. Anyone with the tunnel URL has full read/write. Fine for an ephemeral trycloudflare URL; replace with bearer tokens or query-param auth before any production use.
- **No persistence.** Restart the server, lose every thread and inbox. The cross-claude-mcp reference (in `cross-claude-mcp/`) does this with SQLite/Postgres — consult it if persistence is added.
- **In-memory dicts are not concurrency-safe.** FastMCP serializes tool calls per session, so this hasn't bitten anyone yet, but multi-process scaling would need a real store.

## Reference clone in `cross-claude-mcp/`

`cross-claude-mcp/` is a shallow clone of `https://github.com/rblank9/cross-claude-mcp` — evaluated as prior art with the same architecture and a richer feature set (12 tools, SQLite/Postgres, OpenAPI for ChatGPT, query-param auth that bypasses claude.ai's OAuth-only UI). It was *not* adopted because installing it requires `npm install` which runs `better-sqlite3`'s native postinstall. The clone is kept as a reference for design decisions (auth, presence heartbeat, `share_data` pattern, `done` message-type for stopping `wait_for_reply` polls). Don't run it; don't depend on it.

## Sibling docs in this repo

- `notes.md` — session log: what we tried, what failed, what worked, how to actually use the workflow day to day.
- `working_codefiles_info.md` — per-file map of which Python files are functional vs. inert (the `cross-claude-mcp/` clone is not).
- `skills_created_here.md` — one-page list of the four global skills with one-line purposes each.
- `next_steps.md` — what to build next: Channels push for cc-side agentic listening, ChatGPT as a third peer via REST + OpenAPI, plus smaller follow-ups (persistence, auth, ack semantics).
