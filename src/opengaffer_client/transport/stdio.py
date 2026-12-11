"""JSONL transport over a child process's stdio."""

from __future__ import annotations

import asyncio
import json
import os
import shlex
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ..protocol.v0 import ProtocolError, parse_response

CLIENT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SERVER_MANIFEST = CLIENT_ROOT.parent / "opengaffer-server" / "Cargo.toml"
DEFAULT_TIMEOUT = 60.0
# Offseason responses can carry hundreds of players; the asyncio StreamReader
# default of 64 KiB is too small, so give each JSONL line plenty of room.
MAX_LINE_BYTES = 32 * 1024 * 1024


class TransportError(RuntimeError):
    """Raised when the server process cannot be reached."""


def server_command(override: str | None = None) -> list[str]:
    """Return the command used to start the server."""
    if override:
        return shlex.split(override)

    from_env = os.environ.get("OPENGAFFER_SERVER_CMD")
    if from_env:
        return shlex.split(from_env)

    return [
        "cargo",
        "run",
        "--quiet",
        "--manifest-path",
        str(DEFAULT_SERVER_MANIFEST),
        "-p",
        "gaffer-server",
        "--",
        "--transport=stdio",
    ]


class StdioTransport:
    """One request/response at a time over a JSONL child process."""

    def __init__(
        self,
        command: Sequence[str] | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self._command = list(command) if command is not None else None
        self._timeout = timeout
        self._process: asyncio.subprocess.Process | None = None

    async def start(self) -> None:
        if self._process is not None:
            return

        command = self._command or server_command()
        try:
            self._process = await asyncio.create_subprocess_exec(
                *command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                limit=MAX_LINE_BYTES,
            )
        except FileNotFoundError as exc:
            raise TransportError(f"cannot start server: {command[0]!r}") from exc

    async def send(self, envelope: dict[str, Any]) -> dict[str, Any]:
        process = self._require_process()
        assert process.stdin is not None
        assert process.stdout is not None

        line = json.dumps(envelope, separators=(",", ":")) + "\n"
        try:
            process.stdin.write(line.encode())
            await process.stdin.drain()
        except (BrokenPipeError, ConnectionResetError) as exc:
            raise TransportError("server is not running") from exc

        try:
            raw = await asyncio.wait_for(
                process.stdout.readline(),
                timeout=self._timeout,
            )
        except TimeoutError as exc:
            raise TransportError("timed out waiting for the server") from exc

        if not raw:
            stderr = await self._read_stderr(process)
            raise TransportError(f"server closed the connection{stderr}")

        try:
            return parse_response(raw.decode())
        except ProtocolError as exc:
            raise TransportError(str(exc)) from exc

    async def close(self) -> None:
        process = self._process
        self._process = None
        if process is None:
            return

        if process.stdin is not None:
            try:
                process.stdin.close()
            except (BrokenPipeError, RuntimeError):
                pass

        try:
            await asyncio.wait_for(process.wait(), timeout=5)
        except TimeoutError:
            process.kill()
            await process.wait()

    def _require_process(self) -> asyncio.subprocess.Process:
        if self._process is None:
            raise TransportError("transport is not started")
        return self._process

    @staticmethod
    async def _read_stderr(process: asyncio.subprocess.Process) -> str:
        if process.stderr is None:
            return ""
        data = await process.stderr.read()
        text = data.decode(errors="replace").strip()
        return f": {text}" if text else ""
