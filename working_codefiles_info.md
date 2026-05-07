# working_codefiles_info — what each file does and whether it actually runs

Quick map of every code file in this repo with honest status. "Functional" = runs cleanly today against the in-repo `.venv`. "Not functional" = present on disk but missing install/build steps or otherwise inert.

## Functional Python files (4)

### `peer_bus_server.py` — 64 lines

**The bus itself.** A FastMCP server exposing four MCP tools:
- `send(from_peer, to, thread, text)` — write a message into the recipient's inbox and into the thread history. Returns `{message_id, delivered_to, thread}`.
- `inbox(peer)` — return the list of all messages addressed to `peer` (no filter, no auto-ack).
- `ack(peer, message_id)` — remove a single message from `peer`'s inbox.
- `threads_list()` — return all known threads with their message counts.

State lives in two module-level `defaultdict(list)` instances (`threads`, `inboxes`). No persistence, no auth. Disables FastMCP's default DNS-rebinding protection via `TransportSecuritySettings(enable_dns_rebinding_protection=False, allowed_hosts=["*"], allowed_origins=["*"])` — required for cloudflared to forward requests through.

Run it: `.venv/bin/python peer_bus_server.py` — binds `127.0.0.1:8765`, blocks. Streamable HTTP at `/mcp`.

### `peer_send.py` — 30 lines

**Minimal sender example.** Connects via `streamablehttp_client`, calls `send` once with hardcoded peer identities (`from_peer="claude-code-here"`, `to="external-there"`, `thread="demo-uni"`). Takes the message body as `argv[1]`; defaults to `"Hello THERE -- from HERE"`. Prints the assigned `message_id`.

Useful as a copy-paste template for "how do I write a Python script that drops one message into the bus?" Not used by the global skills (those have their own client lib).

Run it: `.venv/bin/python peer_send.py "your message"` against a running bus.

### `peer_read.py` — 33 lines

**Minimal reader example.** Mirror of `peer_send.py`. Connects, calls `inbox(peer="external-there")`, prints each message with id/from/timestamp/body. Same role: a clean reference for "how do I write a Python script that polls the bus?"

Run it: `.venv/bin/python peer_read.py` against a running bus.

### `demo.py` — 87 lines

**Three-peer round-trip integration test.** Walks through seven steps:
1. `browser-claude` sends to `cc`
2. `cc` reads its inbox
3. `cc` replies to `browser-claude`
4. `cc` acks the original
5. `browser-claude` reads its inbox
6. Print `threads_list` server state
7. `chatgpt` joins, sends to `cc`, `cc` confirms it received the message

Includes assertions that fail loudly if any step doesn't deliver — so this is also the smoke test for the bus. Each step opens its own MCP client session against the same shared bus state; the persistence across sessions is what proves the architecture.

Run it: `.venv/bin/python demo.py` against a running bus. Should exit 0 with `End-to-end round-trip succeeded across three peers.` as the last line.

## Configured environment (1)

### `.venv/`

Python virtual environment created by `python3 -m venv .venv`. Contains the `mcp` package (`anthropic/mcp` Python SDK) — the only runtime dependency. Activate with `source .venv/bin/activate` or invoke binaries directly via `.venv/bin/python`.

## Not functional in this checkout (1)

### `cross-claude-mcp/`

A shallow `git clone --depth 1` of `https://github.com/rblank9/cross-claude-mcp`. **No `node_modules/`, never installed.** `npm install` was blocked because `better-sqlite3`'s lifecycle script compiles native code from a third-party repo. The Node source files are present (`server.mjs`, `tools.mjs`, `db.mjs`, `rest-api.mjs`, `auth.mjs`, etc.), and they're worth reading as design reference (especially `auth.mjs` for the query-param auth trick that lets claude.ai connect without OAuth, and `db.mjs` for the SQLite schema if persistence ever gets added). But nothing in this directory runs without `npm install`, and that's gated.

If you want it functional, decide first whether you actually need its features over what `peer_bus_server.py` already provides. The 12-tool surface and SQLite/Postgres backend are the additions; they're not free.

## Runtime artifacts (not code)

### `server.log`, `tunnel.log`

Output redirects from prior `nohup` launches of `peer_bus_server.py` and `cloudflared tunnel`. Useful for grepping the last public URL (`grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' tunnel.log | tail -1`) or for diagnosing rejected requests in the server log. Safe to delete; they get re-created on next launch.

## Sidebar — where the actual *users* of this code live

The four global skills under `~/.claude/skills/{text,inbox,start-thread,reply-last-text}-claude-ai/` import from `~/.claude/skills/_peer_bus_lib/client.py` and connect to the URL configured in `~/.claude/peer-bus.env`. **Those skills don't live in this repo, but they're the production callers.** The four scripts in this repo (`peer_send.py`, `peer_read.py`, `demo.py`, plus the bus itself) are reference implementations and the test harness; the global skills are what daily usage actually invokes.

If you change the bus's tool names, argument shapes, or response shapes in `peer_bus_server.py`, the skills will break. The MCP client logic in `~/.claude/skills/_peer_bus_lib/client.py` mirrors `demo.py`'s `unwrap()` pattern — keep both consistent.
