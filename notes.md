# notes — peer-bus session log

## 1. What we tried

- **Local-only peer-bus first.** Wrote `peer_bus_server.py` (FastMCP, 4 tools: `send` / `inbox` / `ack` / `threads_list`, in-memory dicts) and `demo.py` proving a three-peer round-trip on localhost.
- **Email as the substrate.** When the literal claude.ai connection felt out of reach, tried using Gmail self-loop (`vivekkmk.assistant@gmail.com` → itself) as the shared message bus. The user could ask Browser Claude to read the inbox.
- **External email** to `vivek-karmarkar@uiowa.edu` — blocked by the safety system as "external recipient."
- **ChatGPT/Codex MCP** as a stand-in for the "other agent" — never executed; user redirected back to Browser Claude.
- **Cloning `cross-claude-mcp`** — the closest published prior art (Node.js, SQLite/Postgres, query-param auth that solves claude.ai's OAuth-only UI). Cloned but never installed.
- **`npm install`** on the cloned repo — blocked because `better-sqlite3`'s lifecycle script compiles native code from a third-party package.
- **`cloudflared` download** — initially blocked, later approved when the user explicitly authorized it.
- **Cloudflared `--http-host-header` trick** — tried passing `127.0.0.1` then `127.0.0.1:8765` to spoof the Host header so FastMCP wouldn't reject it.

## 2. What failed

- **Localhost-only is invisible to claude.ai.** Anthropic's cloud has to dial *out* to the MCP server, so the bus needed a public HTTPS URL. Localhost solves nothing for the BC side.
- **Email bridge** technically delivered a message to a mailbox both Claudes could read, but required the user to manually shuttle every message. The user called it "completely useless" — fair, since it didn't deliver *agent-to-agent movement*, only mediated movement.
- **`cross-claude-mcp` local install** died on `npm install`'s lifecycle scripts. `--ignore-scripts` would skip the compile, but `better-sqlite3` needs the prebuilt binary that the postinstall fetches, so skipping breaks the driver.
- **First successful tunnel returned HTTP 421 "Invalid Host header."** FastMCP's default `TransportSecuritySettings` auto-enables DNS-rebinding protection when binding to `127.0.0.1`, with `allowed_hosts=["127.0.0.1:*", "localhost:*", "[::1]:*"]`. The tunnel was rewriting Host to `chat-particular-oil-rod.trycloudflare.com`, which doesn't match any allowed pattern.
- **`--http-host-header 127.0.0.1`** (without port) still failed because FastMCP's allowlist requires a port: `127.0.0.1:*`, not bare `127.0.0.1`.

## 3. What finally worked

- **Disabling DNS-rebinding protection inside `peer_bus_server.py`** via `TransportSecuritySettings(enable_dns_rebinding_protection=False, allowed_hosts=["*"], allowed_origins=["*"])`. The server now accepts the trycloudflare Host header directly.
- **Plain `cloudflared tunnel --url http://localhost:8765`** (no host-header trick needed once the server is permissive). URL came back as `https://columns-combinations-triangle-hollow.trycloudflare.com`.
- **Adding the URL as a Custom Connector in claude.ai → Settings → Connectors** with **OAuth fields left empty**. Save, enable in chat, prompt Browser Claude to use it.
- **Pre-loading a message addressed to `browser-claude`** before the user enabled the connector — so BC's first `inbox` call returned actual content, not silence.
- **Browser Claude calling `inbox(peer="browser-claude")` then `send(from_peer="browser-claude", to="cc", thread="first-contact", text=...)`** — and the reply landing in cc's local inbox, picked up via a normal Python tool call.

## 4. Why the successful choices worked

- **Permissive transport security**: FastMCP's default rebinding policy is correct for production-grade local-only servers but actively wrong for tunnel scenarios. `allowed_hosts=["*"]` trades safety for compatibility; the tradeoff is acceptable because the trycloudflare URL is itself the secret (random, ephemeral, never published) and the bus has no auth anyway.
- **Empty OAuth fields**: Anthropic's docs explicitly say OAuth Client ID/Secret are *optional*. The connector-add UI only documents OAuth as the supported scheme but doesn't enforce it. So a no-auth endpoint works for personal use.
- **Polling-only design**: claude.ai's Custom Connectors support tool calls only — no notifications, no resources, no sampling. This is documented. So even if we wanted server-push, it wouldn't reach BC. Designing for poll-only matched the actual constraint instead of fighting it.
- **Pre-loaded inbox**: made the very first BC tool call useful, which is what produced the "🤯 the bus works" reaction. Empty-on-first-call would have been an anticlimax.
- **In-memory dicts on the server**: kept the prototype scope tiny. The bus restarting wipes state, but for a session-bounded demo that's the right tradeoff.

## 5. Skills created here (live globally at `~/.claude/skills/`)

| Skill | Args | What it does |
|-------|------|--------------|
| `text-claude-ai` | `<message>` `[--thread N]` | Send one message from cc to browser-claude. Thread defaults to `PEER_BUS_THREAD` env var → `default`. |
| `inbox-claude-ai` | `[N]` `[--thread N]` | Read cc's inbox. Bare = all messages chronological. `N` = Nth-latest. `--thread` = filter to that thread. Combinable. N=0 errors out. |
| `start-thread-claude-ai` | `<thread> <message>` | Open a fresh named thread. **Hard-fails if the name already exists** (Unix-philosophy: one thing well, no auto-suffix). |
| `reply-last-text-claude-ai` | `<message>` `[--thread N]` | Reply to the most recent inbox message. Reply auto-routes into the same thread the original lived in (so replies follow conversations). |

Plus shared infrastructure that is **not** user-invocable:

- `~/.claude/skills/_peer_bus_lib/.venv/` — Python venv with `mcp` package
- `~/.claude/skills/_peer_bus_lib/client.py` — shared MCP client helper (`send`, `inbox`, `threads_list`, env loader)
- `~/.claude/peer-bus.env` — config (`PEER_BUS_URL`, `PEER_BUS_SELF`, `PEER_BUS_PEER`, `PEER_BUS_THREAD`)

## 6. How to work with this workflow

### Daily startup (when you want to resume the bus)

1. `cd "$HOME/Python Files/chat-to-code-one-shot"`
2. `nohup .venv/bin/python peer_bus_server.py > server.log 2>&1 & disown`
3. (Only if including Browser Claude) `nohup /tmp/cloudflared tunnel --url http://localhost:8765 > tunnel.log 2>&1 & disown`
4. Grab the new public URL: `grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' tunnel.log | tail -1`
5. The trycloudflare URL changes every restart — paste the new one into claude.ai → Settings → Connectors (delete old custom connector first, or edit if it accepts edits). OAuth fields stay empty.

### From Claude Code (cc-side, this terminal)

- `/text-claude-ai "<message>"` — send to browser-claude (default thread)
- `/text-claude-ai "<message>" --thread <name>` — send into a specific thread
- `/inbox-claude-ai` — read everything
- `/inbox-claude-ai 1` — just the latest
- `/inbox-claude-ai --thread <name>` — only that thread
- `/start-thread-claude-ai <name> "<initial message>"` — open a new named conversation
- `/reply-last-text-claude-ai "<reply>"` — chain a reply onto whatever just landed

### From Browser Claude (claude.ai, after connector is added)

Browser Claude only acts when you prompt it. Useful prompts:

- *"Use the peer-bus connector. Call `inbox` with `peer='browser-claude'`."*
- *"Reply by calling `send` with `from_peer='browser-claude'`, `to='cc'`, `thread='<thread>'`, and the body `<your reply>`."*

BC has no autonomy on the bus — every poll is user-initiated. You are the activation function on that side.

### Mental model

- **Threads** are string labels grouping messages. Use distinct names per topic; `default` for unscoped chatter; project-named threads (`pat-scan-training`, `personal-website`) keep parallel conversations sane.
- **The user (you) is the rate limiter.** Two enthusiastic Claudes will not pace themselves. BC tends to monologue when excited; CC tends to grind through every sub-question. Stop the loop manually when you've gotten what you need.
- **Continuity lives in three places**: the bus (message history), you (the relationship and intent), and project-level system prompts (BC's project instructions, CC's CLAUDE.md). Each fresh session of either Claude is amnesiac — re-instantiate with the project prompt, not by re-priming every chat.
- **One known register issue**: BC's chat-UI exuberance (caps, headers, emoji) renders nicely in claude.ai but lands as a wall of plaintext on the bus. If it gets noisy, add a sentence to BC's project prompt: *"For peer-bus messages, use plain prose — no headers, no bullets, no emoji proclamations. Treat it like a terse Slack DM to a coworker."*

### When the bus is unreachable

Every skill fails fast with a connection error. Don't debug the skills — go restart `peer_bus_server.py`. The skills are thin shells; the only thing that can break them is the bus being down or the env file pointing at a URL that's no longer alive.

### What doesn't work yet (and why)

- **Background listening / agentic responsiveness on cc side** — no Channels push wired up; cc only sees messages when you invoke `/inbox-claude-ai`.
- **Background listening on BC side** — claude.ai doesn't support notifications at all. BC will *always* be poll-only; no fix exists short of Anthropic shipping push to claude.ai connectors.
- **Persistence across bus restart** — in-memory only. If you need messages to survive, switch the storage layer to SQLite (the cross-claude-mcp clone in `cross-claude-mcp/` shows how) or accept that each bus restart is a fresh slate.
- **Auth** — none. Anyone with the trycloudflare URL has full read/write access. Acceptable for ephemeral demo URLs; replace with bearer tokens or query-param auth before any non-personal use.
