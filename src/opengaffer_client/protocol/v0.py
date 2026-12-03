"""Protocol v0 messages."""

from __future__ import annotations

import json
from typing import Any

from ulid import ULID

PROTOCOL_VERSION = 0
MESSAGE_TYPES = frozenset({"request", "command", "response", "event"})


class ProtocolError(ValueError):
    """Raised when a message does not follow protocol v0."""


def new_id() -> str:
    """Return a new ULID as a string."""
    return str(ULID())


def request(name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a `request` envelope."""
    return {
        "protocol": PROTOCOL_VERSION,
        "id": new_id(),
        "type": "request",
        "body": {
            "name": name,
            "args": args or {},
        },
    }


def parse_envelope(line: str) -> dict[str, Any]:
    """Parse and minimally validate one JSONL envelope."""
    try:
        envelope = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ProtocolError(f"invalid JSON: {exc}") from exc

    if not isinstance(envelope, dict):
        raise ProtocolError("message must be a JSON object")
    if envelope.get("protocol") != PROTOCOL_VERSION:
        raise ProtocolError(
            f"unsupported protocol {envelope.get('protocol')!r}, "
            f"expected {PROTOCOL_VERSION}"
        )
    if envelope.get("type") not in MESSAGE_TYPES:
        raise ProtocolError(f"unknown message type {envelope.get('type')!r}")
    if not isinstance(envelope.get("id"), str):
        raise ProtocolError("message id must be a string")
    if not isinstance(envelope.get("body"), dict):
        raise ProtocolError("message body must be an object")

    return envelope


def parse_response(line: str) -> dict[str, Any]:
    """Parse a response envelope and validate its `ok`/`error` shape."""
    envelope = parse_envelope(line)
    if envelope["type"] != "response":
        raise ProtocolError(f"expected response, got {envelope['type']!r}")

    body = envelope["body"]
    if not isinstance(body.get("reply_to"), str):
        raise ProtocolError("response reply_to must be a string")
    if not isinstance(body.get("ok"), bool):
        raise ProtocolError("response ok must be a boolean")

    if body["ok"]:
        if body.get("error") is not None:
            raise ProtocolError("successful response must not carry an error")
    else:
        error = body.get("error")
        if not isinstance(error, dict) or not isinstance(error.get("code"), str):
            raise ProtocolError("failed response must carry an error code")

    return envelope


def response_for(request_envelope: dict[str, Any], response: dict[str, Any]) -> bool:
    """True when `response` answers `request_envelope`."""
    return response.get("body", {}).get("reply_to") == request_envelope.get("id")
