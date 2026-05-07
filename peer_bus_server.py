"""peer-bus: a tiny MCP server that lets multiple model clients
(Claude Code, Browser Claude, ChatGPT) exchange messages through
shared, server-owned threads and inboxes.
"""
from collections import defaultdict
from datetime import datetime, timezone
import uuid

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

mcp = FastMCP(
    "peer-bus",
    host="127.0.0.1",
    port=8765,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=False,
        allowed_hosts=["*"],
        allowed_origins=["*"],
    ),
)

threads: dict[str, list[dict]] = defaultdict(list)
inboxes: dict[str, list[dict]] = defaultdict(list)


@mcp.tool()
def send(from_peer: str, to: str, thread: str, text: str) -> dict:
    """Drop a message from `from_peer` into `to`'s inbox under `thread`."""
    msg = {
        "id": uuid.uuid4().hex[:8],
        "from": from_peer,
        "to": to,
        "thread": thread,
        "text": text,
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    threads[thread].append(msg)
    inboxes[to].append(msg)
    return {"message_id": msg["id"], "delivered_to": to, "thread": thread}


@mcp.tool()
def inbox(peer: str) -> list[dict]:
    """Return all pending (unacked) messages addressed to `peer`."""
    return list(inboxes[peer])


@mcp.tool()
def ack(peer: str, message_id: str) -> dict:
    """Mark a message in `peer`'s inbox as consumed."""
    before = len(inboxes[peer])
    inboxes[peer] = [m for m in inboxes[peer] if m["id"] != message_id]
    return {"acked": before - len(inboxes[peer])}


@mcp.tool()
def threads_list() -> list[dict]:
    """List active threads with message counts."""
    return [{"thread": t, "count": len(msgs)} for t, msgs in threads.items()]


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
