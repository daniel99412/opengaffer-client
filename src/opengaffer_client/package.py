"""Send one JSON package to the server and print the response."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from .transport.stdio import StdioTransport, TransportError, server_command


async def _send(path: Path, command: list[str] | None) -> int:
    envelope: dict[str, Any] = json.loads(path.read_text())
    transport = StdioTransport(command=command)

    try:
        await transport.start()
        response = await transport.send(envelope)
    finally:
        await transport.close()

    print(json.dumps(response, indent=2))
    return 0 if response.get("body", {}).get("ok") is True else 1


def send_package(path: str, server_cmd: str | None = None) -> int:
    """Send a package file and return the process exit code."""
    command = server_command(server_cmd) if server_cmd else None

    try:
        return asyncio.run(_send(Path(path), command))
    except (OSError, json.JSONDecodeError, TransportError) as exc:
        print(f"opengaffer: {exc}", file=sys.stderr)
        return 2
