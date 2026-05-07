"""Process A: 'claude-code-here' sends one message into the bus, then exits."""
import asyncio
import json
import sys
from datetime import datetime

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:8765/mcp"


async def main():
    text = sys.argv[1] if len(sys.argv) > 1 else "Hello THERE -- from HERE"
    async with streamablehttp_client(URL) as (read, write, _):
        async with ClientSession(read, write) as s:
            await s.initialize()
            res = await s.call_tool("send", {
                "from_peer": "claude-code-here",
                "to": "external-there",
                "thread": "demo-uni",
                "text": text,
            })
            payload = res.structuredContent or json.loads(res.content[0].text)
            print(f"[peer_send pid={__import__('os').getpid()}] sent at {datetime.now().isoformat(timespec='seconds')}")
            print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
