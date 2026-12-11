"""JSONL transport over a child process's stdio.

The server speaks protocol v0 over one newline-delimited JSON stream. Besides
answering requests it may push ``event`` envelopes at any time, including
between a request and its response. A single background reader therefore owns
stdout: responses are matched to the pending request by ``body.reply_to`` and
events are handed to subscribers, so a pushed event can never be mistaken for
the answer to the current request.
"""

from __future__ import annotations

import asyncio
import json
import os
import shlex
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from ..protocol.v0 import ProtocolError, parse_envelope, parse_response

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
    """Request/response over a JSONL child process with pushed events.

    ``send`` registers a future keyed by the request id, writes the line and
    waits for the reader to resolve that exact future. Lines of type ``event``
    are queued (or handed to a configured handler) and never resolve a pending
    request, which keeps request/response flow correct even when the server
    interleaves events arbitrarily.
    """

    def __init__(
        self,
        command: Sequence[str] | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self._command = list(command) if command is not None else None
        self._timeout = timeout
        self._process: asyncio.subprocess.Process | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._pending: dict[str, asyncio.Future[dict[str, Any]]] = {}
        self._events: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._event_handler: Callable[[dict[str, Any]], None] | None = None
        self._write_lock = asyncio.Lock()
        self._closing = False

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

        self._closing = False
        self._reader_task = asyncio.create_task(
            self._read_loop(), name="opengaffer-stdio-reader"
        )

    async def send(self, envelope: dict[str, Any]) -> dict[str, Any]:
        """Write ``envelope`` and await the response with a matching id."""
        process = self._require_process()
        assert process.stdin is not None

        request_id = envelope.get("id")
        if not isinstance(request_id, str):
            raise TransportError("request envelope needs a string id")

        loop = asyncio.get_running_loop()
        future: asyncio.Future[dict[str, Any]] = loop.create_future()
        self._pending[request_id] = future

        line = json.dumps(envelope, separators=(",", ":")) + "\n"
        try:
            async with self._write_lock:
                process.stdin.write(line.encode())
                await process.stdin.drain()
        except (BrokenPipeError, ConnectionResetError) as exc:
            self._pending.pop(request_id, None)
            raise TransportError("server is not running") from exc

        try:
            return await asyncio.wait_for(future, timeout=self._timeout)
        except TimeoutError as exc:
            raise TransportError("timed out waiting for the server") from exc
        finally:
            self._pending.pop(request_id, None)

    async def next_event(self) -> dict[str, Any]:
        """Wait for the next pushed ``event`` envelope (delivered once)."""
        return await self._events.get()

    def set_event_handler(
        self, handler: Callable[[dict[str, Any]], None] | None
    ) -> None:
        """Deliver future events to ``handler`` instead of the event queue."""
        self._event_handler = handler

    def handle_line(self, line: str) -> dict[str, Any] | None:
        """Route one JSONL line.

        Responses resolve the matching pending future; events are queued (or
        passed to the event handler). A line that belongs to neither type is
        returned untouched so callers can inspect it.
        """
        envelope = parse_envelope(line)
        message_type = envelope["type"]

        if message_type == "response":
            response = parse_response(line)
            reply_to = response["body"]["reply_to"]
            future = self._pending.get(reply_to)
            if future is not None and not future.done():
                future.set_result(response)
            return response

        if message_type == "event":
            handler = self._event_handler
            if handler is not None:
                handler(envelope)
            else:
                self._events.put_nowait(envelope)
            return envelope

        return envelope

    async def close(self) -> None:
        process = self._process
        self._process = None
        self._closing = True

        reader = self._reader_task
        self._reader_task = None
        if reader is not None and not reader.done():
            reader.cancel()
            try:
                await reader
            except (asyncio.CancelledError, Exception):
                pass

        self._fail_pending(TransportError("transport closed"))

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
        finally:
            self._closing = False

    async def _read_loop(self) -> None:
        process = self._process
        if process is None or process.stdout is None:
            return

        try:
            while True:
                raw = await process.stdout.readline()
                if not raw:
                    break
                self.handle_line(raw.decode())
        except asyncio.CancelledError:
            raise
        except ProtocolError as exc:
            self._fail_pending(TransportError(str(exc)))
            return
        except Exception as exc:  # pragma: no cover - defensive
            self._fail_pending(TransportError(f"transport reader failed: {exc}"))
            return
        finally:
            if self._reader_task is asyncio.current_task():
                self._reader_task = None
            if not self._closing:
                stderr = await self._read_stderr(process)
                self._fail_pending(
                    TransportError(f"server closed the connection{stderr}")
                )

    def _fail_pending(self, error: TransportError) -> None:
        pending = list(self._pending.values())
        self._pending.clear()
        for future in pending:
            if not future.done():
                future.set_exception(error)

    def _require_process(self) -> asyncio.subprocess.Process:
        if self._process is None:
            raise TransportError("transport is not started")
        return self._process

    @staticmethod
    async def _read_stderr(process: asyncio.subprocess.Process) -> str:
        if process.stderr is None:
            return ""
        try:
            data = await asyncio.wait_for(process.stderr.read(), timeout=1)
        except Exception:  # pragma: no cover - defensive
            return ""
        text = data.decode(errors="replace").strip()
        return f": {text}" if text else ""
