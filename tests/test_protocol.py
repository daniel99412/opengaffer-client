import json

import pytest

from opengaffer_client.protocol.v0 import (
    PROTOCOL_VERSION,
    ProtocolError,
    parse_envelope,
    parse_response,
    request,
    response_for,
)


def test_request_envelope_shape() -> None:
    envelope = request("system.ping")

    assert envelope["protocol"] == PROTOCOL_VERSION
    assert envelope["type"] == "request"
    assert len(envelope["id"]) == 26
    assert envelope["body"] == {"name": "system.ping", "args": {}}


def test_parse_response_and_match_request() -> None:
    request_envelope = request("system.ping")
    line = json.dumps(
        {
            "protocol": 0,
            "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AG",
            "type": "response",
            "body": {
                "reply_to": request_envelope["id"],
                "ok": True,
                "result": {"pong": True},
            },
        }
    )

    response = parse_response(line)

    assert response["body"]["result"] == {"pong": True}
    assert response_for(request_envelope, response)


def test_parse_envelope_rejects_unknown_protocol() -> None:
    line = json.dumps(
        {
            "protocol": 1,
            "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AB",
            "type": "request",
            "body": {"name": "system.ping", "args": {}},
        }
    )

    with pytest.raises(ProtocolError):
        parse_envelope(line)


def test_parse_response_rejects_failed_response_without_error() -> None:
    line = json.dumps(
        {
            "protocol": 0,
            "id": "01JB7Y6Q3M8ZC4R5T9V2K1X0AG",
            "type": "response",
            "body": {
                "reply_to": "01JB7Y6Q3M8ZC4R5T9V2K1X0AB",
                "ok": False,
            },
        }
    )

    with pytest.raises(ProtocolError):
        parse_response(line)
