"""End-to-end proof: two MCP clients (cc and browser-claude) round-trip
a conversation through the peer-bus server. No browser, no scraping.
"""
import asyncio
import json

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:8765/mcp"


def unwrap(result):
    """Pull JSON payload out of a tool-call result.
    FastMCP wraps non-dict returns under a 'result' key in structuredContent.
    """
    sc = result.structuredContent
    if sc is not None:
        return sc["result"] if set(sc.keys()) == {"result"} else sc
    return json.loads(result.content[0].text)


async def call(tool: str, args: dict):
    async with streamablehttp_client(URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool(tool, args)
            return unwrap(res)


async def main():
    print("=== Step 1: browser-claude sends to cc ===")
    r = await call("send", {
        "from_peer": "browser-claude",
        "to": "cc",
        "thread": "demo",
        "text": "Hello CC, are you there? -- Browser Claude",
    })
    print(json.dumps(r, indent=2))

    print("\n=== Step 2: cc reads its inbox ===")
    r = await call("inbox", {"peer": "cc"})
    print(json.dumps(r, indent=2))
    assert r and r[0]["from"] == "browser-claude", "cc did not receive the message"
    incoming_id = r[0]["id"]

    print("\n=== Step 3: cc replies to browser-claude ===")
    r = await call("send", {
        "from_peer": "cc",
        "to": "browser-claude",
        "thread": "demo",
        "text": "Yes -- the peer-bus works. -- CC",
    })
    print(json.dumps(r, indent=2))

    print("\n=== Step 4: cc acks the original message ===")
    r = await call("ack", {"peer": "cc", "message_id": incoming_id})
    print(json.dumps(r, indent=2))

    print("\n=== Step 5: browser-claude reads its inbox ===")
    r = await call("inbox", {"peer": "browser-claude"})
    print(json.dumps(r, indent=2))
    assert r and r[0]["from"] == "cc", "browser-claude did not receive the reply"

    print("\n=== Step 6: thread state on the server ===")
    r = await call("threads_list", {})
    print(json.dumps(r, indent=2))

    print("\n=== Step 7: chatgpt joins the thread ===")
    r = await call("send", {
        "from_peer": "chatgpt",
        "to": "cc",
        "thread": "demo",
        "text": "Mind if I join? -- ChatGPT",
    })
    print(json.dumps(r, indent=2))

    r = await call("inbox", {"peer": "cc"})
    print("\ncc inbox after chatgpt joined:")
    print(json.dumps(r, indent=2))
    assert any(m["from"] == "chatgpt" for m in r), "chatgpt message not delivered"

    print("\nEnd-to-end round-trip succeeded across three peers.")


if __name__ == "__main__":
    asyncio.run(main())
