# Skills created in this project

Four global Claude Code skills built on top of the peer-bus MCP server. They live at `~/.claude/skills/` (not in this repo) and connect to the bus running locally.

| Skill | Purpose |
|-------|---------|
| `text-claude-ai` | Send one message from `cc` to `browser-claude` via the peer-bus. Optional `--thread <name>` flag. |
| `inbox-claude-ai` | Read messages addressed to `cc`. Optional `N` for Nth-latest, optional `--thread <name>` filter. Combinable. |
| `start-thread-claude-ai` | Open a fresh named thread. Hard-fails if the thread name already exists. |
| `reply-last-text-claude-ai` | Reply to the most recent inbox message; reply auto-routes into the same thread the original lived in. |

Plus shared infrastructure (not user-invocable):

- `~/.claude/skills/_peer_bus_lib/.venv/` — Python venv with `mcp`
- `~/.claude/skills/_peer_bus_lib/client.py` — shared MCP client helper
- `~/.claude/peer-bus.env` — config (`PEER_BUS_URL`, `PEER_BUS_SELF`, `PEER_BUS_PEER`, `PEER_BUS_THREAD`)
