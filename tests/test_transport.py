import asyncio
import sys

import pytest
from fake_server import FAKE_SERVER

from opengaffer_client.protocol.v0 import request
from opengaffer_client.transport.stdio import StdioTransport, TransportError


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


def _event_server(script: str) -> StdioTransport:
    return StdioTransport(command=[sys.executable, "-u", "-c", script])


EVENT_BEFORE_RESPONSE_SERVER = """
import json, sys
line = sys.stdin.readline()
req = json.loads(line)
event = {
    "protocol": 0,
    "id": "EVENT1",
    "type": "event",
    "body": {
        "name": "round.played",
        "seq": 1,
        "world_id": "w1",
        "data": {"round": 3},
    },
}
print(json.dumps(event), flush=True)
response = {
    "protocol": 0,
    "id": "RESP1",
    "type": "response",
    "body": {"reply_to": req["id"], "ok": True, "result": {"pong": True}},
}
print(json.dumps(response), flush=True)
"""


def test_event_before_response_still_resolves_the_request() -> None:
    async def scenario() -> None:
        transport = _event_server(EVENT_BEFORE_RESPONSE_SERVER)
        await transport.start()
        try:
            envelope = request("system.ping")
            response = await transport.send(envelope)
            event = await asyncio.wait_for(transport.next_event(), 2)
        finally:
            await transport.close()

        assert response["type"] == "response"
        assert response["body"]["reply_to"] == envelope["id"]
        assert response["body"]["result"] == {"pong": True}
        assert event["type"] == "event"
        assert event["body"]["name"] == "round.played"
        assert event["body"]["data"] == {"round": 3}

    asyncio.run(scenario())


TWO_EVENTS_THEN_RESPONSE_SERVER = """
import json, sys
line = sys.stdin.readline()
req = json.loads(line)
for seq in (1, 2):
    event = {
        "protocol": 0,
        "id": f"EVENT{seq}",
        "type": "event",
        "body": {
            "name": "round.played",
            "seq": seq,
            "world_id": "w1",
            "data": {"round": seq},
        },
    }
    print(json.dumps(event), flush=True)
response = {
    "protocol": 0,
    "id": "RESP1",
    "type": "response",
    "body": {"reply_to": req["id"], "ok": True, "result": {"pong": True}},
}
print(json.dumps(response), flush=True)
"""


def test_two_events_then_response_arrive_exactly_once() -> None:
    async def scenario() -> None:
        transport = _event_server(TWO_EVENTS_THEN_RESPONSE_SERVER)
        await transport.start()
        try:
            response = await transport.send(request("system.ping"))
            first = await asyncio.wait_for(transport.next_event(), 2)
            second = await asyncio.wait_for(transport.next_event(), 2)
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(transport.next_event(), 0.1)
        finally:
            await transport.close()

        assert response["body"]["result"] == {"pong": True}
        assert first["body"]["seq"] == 1
        assert second["body"]["seq"] == 2

    asyncio.run(scenario())


EVENT_AFTER_RESPONSE_SERVER = """
import json, sys
line = sys.stdin.readline()
req = json.loads(line)
response = {
    "protocol": 0,
    "id": "RESP1",
    "type": "response",
    "body": {"reply_to": req["id"], "ok": True, "result": {"pong": True}},
}
print(json.dumps(response), flush=True)
event = {
    "protocol": 0,
    "id": "EVENT1",
    "type": "event",
    "body": {
        "name": "transfer.signed",
        "seq": 9,
        "world_id": "w1",
        "data": {"player_id": "p1"},
    },
}
print(json.dumps(event), flush=True)
"""


def test_event_after_response_is_queued() -> None:
    async def scenario() -> None:
        transport = _event_server(EVENT_AFTER_RESPONSE_SERVER)
        await transport.start()
        try:
            response = await transport.send(request("system.ping"))
            event = await asyncio.wait_for(transport.next_event(), 2)
        finally:
            await transport.close()

        assert response["body"]["result"] == {"pong": True}
        assert event["body"]["name"] == "transfer.signed"

    asyncio.run(scenario())


PENDING_REQUEST_SERVER = """
import sys
sys.stdin.readline()
sys.stdin.readline()
"""


def test_close_fails_a_pending_request() -> None:
    async def scenario() -> None:
        transport = _event_server(PENDING_REQUEST_SERVER)
        await transport.start()
        pending = asyncio.create_task(transport.send(request("system.ping")))
        await asyncio.sleep(0.05)
        await transport.close()

        with pytest.raises(TransportError):
            await asyncio.wait_for(pending, 2)

    asyncio.run(scenario())
