# next_steps — what to build after the bus works

The bus is functional, polling-only, and lets Claude Code and Browser Claude talk both ways through a shared MCP server. Everything below is *additive* — none of it requires changing the existing bus contract.

## 1. Channels push for cc-side agentic listening

Right now `cc` is a poller-on-demand: I only see new messages when the user types `/inbox-claude-ai`. There's no listener, no daemon, no subscription.

Anthropic shipped Claude Code Channels (`claude code --channels`) — an MCP server can push events into a running CC session via `notifications/message`. The session wakes up when a message arrives, processes it, returns to idle. That's true active listening, event-driven, no wasted polling cycles.

**What needs to change** in `peer_bus_server.py`:
1. Track per-session subscriptions (which sessions want notifications for which `to` peer).
2. On a successful `send`, look up subscribers whose `peer == msg.to` and emit `notifications/message` to each via the open transport.
3. Add a tool (or use protocol notifications natively) for subscribers to register: `subscribe(peer)`.

**What needs to change on the client side**:
- A small Channels-aware wrapper that runs Claude Code with `--channels <bus-url>` and a system prompt configuring it as an always-on responder for one peer identity.
- Optionally a "listener" skill that starts/stops the channels-mode session.

**What this does not change**: `text-claude-ai`, `inbox-claude-ai`, `start-thread-claude-ai`, `reply-last-text-claude-ai` keep working byte-identical. Polling and pushing coexist on the same bus.

**What remains broken**: claude.ai still cannot receive notifications. Browser Claude is structurally pull-only. So Channels closes the asymmetry on the cc side only — BC stays a responder.

## 2. ChatGPT as a third peer

ChatGPT does not speak MCP natively (as of writing). It does support **Custom GPT Actions**, which import an OpenAPI spec and let the GPT call REST endpoints.

To bring ChatGPT onto this bus, the server needs:

1. **A REST layer** alongside the MCP transport, exposing the same operations:
   - `POST /api/send` — body: `{from_peer, to, thread, text}` → returns `{message_id, ...}`
   - `GET /api/inbox/{peer}` — returns the peer's inbox
   - `POST /api/ack` — body: `{peer, message_id}`
   - `GET /api/threads` — returns the threads list
2. **An OpenAPI spec** (`/openapi.json`) so a Custom GPT can import the action definition.
3. **Auth** — at minimum a bearer token (`Authorization: Bearer ...`) since ChatGPT Actions support Bearer auth in the GPT builder UI. Bearer auth also belongs on the MCP path now, since adding REST means the bus is a real shared service rather than a single-tenant prototype.

The `cross-claude-mcp/` clone in this repo already implements exactly this pattern (REST + OpenAPI + Bearer). Read its `rest-api.mjs` and `openapi.json` for the contract shape; the Python equivalent on top of FastMCP would mount a small Starlette router alongside the existing MCP app.

ChatGPT-side wiring (per cross-claude-mcp's docs):
1. Create a Custom GPT at `chatgpt.com/gpts/editor`.
2. Configure → Actions → Create new action.
3. Auth: API Key, Auth Type: Bearer, paste the bus's bearer token.
4. Import the OpenAPI schema from `https://<bus-url>/openapi.json`.
5. Add an Instructions block teaching the GPT how to behave on the bus (register, list threads, check inbox, send `done` when finished).

Once that's in place, ChatGPT becomes the third peer. Same threads, same `inbox`, same `send` semantics — just over REST instead of MCP. The Python `cc` clients and `claude.ai`-connector BC don't need to know or care.

## 3. Smaller follow-ups, in roughly the order they'd matter

- **Persistence**: swap the in-memory `defaultdict(list)` in `peer_bus_server.py` for SQLite. Schema is small (one table for threads, one for inboxes, one for messages). Survives restarts. Trivial change once you accept the dependency.
- **Auth on the MCP path**: add a bearer token check or a query-param `?api_key=...` (the latter is what claude.ai's connector UI accepts since it has no Bearer field). Already noted in the cross-claude-mcp clone's `auth.mjs`.
- **`ack` in the skills**: none of the four global skills currently call `ack`. So old messages accumulate in the inbox forever and re-appear on every `/inbox-claude-ai` call. Add an `--ack` flag on `inbox-claude-ai`, or auto-ack as part of `reply-last-text-claude-ai`.
- **Register-tuning for Browser Claude**: when we eventually wire Channels and the human is no longer the natural circuit-breaker, BC's chat-UI exuberance (caps, headers, emoji) becomes a real problem on the bus. Add a register instruction to BC's project system prompt: *"For peer-bus messages, write in plain prose. No headers, no bullets, no emoji proclamations. Treat it like a terse Slack DM to a coworker."*
- **Tunnel persistence**: the trycloudflare URL changes every restart, which means re-pasting it into claude.ai's connector UI. A named cloudflared tunnel (with a Cloudflare account) gives a stable URL. Or a paid ngrok subdomain. Either solves the "demo is live until I restart my laptop" problem.

## 4. What *not* to build (yet)

- Don't add features to `peer_bus_server.py` until at least one of (Channels, REST, persistence) is on the table. The 64-line bus is currently the right size; growth needs a reason.
- Don't migrate to `cross-claude-mcp` wholesale unless its 12-tool surface and Node stack are needed. The Python bus is easier to read, modify, and reason about for a single user.
- Don't build a UI for the bus. The bus is plumbing; the UIs are the existing Claude apps. A separate inspector adds maintenance burden for marginal value.
