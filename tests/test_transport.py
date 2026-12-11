import asyncio
import sys

from fake_server import FAKE_SERVER

from opengaffer_client.protocol.v0 import request
from opengaffer_client.transport.stdio import StdioTransport


def test_stdio_transport_round_trip() -> None:
    async def scenario() -> None:
        transport = StdioTransport(
            command=[sys.executable, "-u", "-c", FAKE_SERVER],
        )
        await transport.start()
        try:
            envelope = request("system.ping")
            response = await transport.send(envelope)
        finally:
            await transport.close()

        assert response["type"] == "response"
        assert response["body"]["reply_to"] == envelope["id"]
        assert response["body"]["result"] == {"pong": True}

    asyncio.run(scenario())


LARGE_RESPONSE_SERVER = """
import json, sys
line = sys.stdin.readline()
req = json.loads(line)
payload = "x" * 200000
body = {"ok": True, "reply_to": req["id"], "result": {"payload": payload}}
resp = {"protocol": 0, "id": req["id"], "type": "response", "body": body}
sys.stdout.write(json.dumps(resp) + "\\n")
sys.stdout.flush()
"""


def test_stdio_transport_reads_large_responses() -> None:
    async def scenario() -> None:
        transport = StdioTransport(
            command=[sys.executable, "-u", "-c", LARGE_RESPONSE_SERVER],
        )
        await transport.start()
        try:
            response = await transport.send(request("system.ping"))
        finally:
            await transport.close()

        assert response["body"]["ok"] is True
        assert len(response["body"]["result"]["payload"]) == 200000

    asyncio.run(scenario())
