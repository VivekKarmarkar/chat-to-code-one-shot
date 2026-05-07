"""Process B: 'external-there' reads its inbox from the bus, then exits."""
import asyncio
import json
import os
from datetime import datetime

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:8765/mcp"


def unwrap(res):
    sc = res.structuredContent
    if sc is not None:
        return sc["result"] if set(sc.keys()) == {"result"} else sc
    return json.loads(res.content[0].text)


async def main():
    async with streamablehttp_client(URL) as (read, write, _):
        async with ClientSession(read, write) as s:
            await s.initialize()
            res = await s.call_tool("inbox", {"peer": "external-there"})
            msgs = unwrap(res)
            print(f"[peer_read pid={os.getpid()}] inbox at {datetime.now().isoformat(timespec='seconds')} -- {len(msgs)} message(s)")
            for m in msgs:
                print(f"  - id={m['id']}  from={m['from']}  ts={m['ts']}")
                print(f"    text: {m['text']}")


if __name__ == "__main__":
    asyncio.run(main())
