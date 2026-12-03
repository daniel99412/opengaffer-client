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
