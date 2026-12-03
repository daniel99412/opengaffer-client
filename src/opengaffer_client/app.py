"""Main application and tab layout."""

from __future__ import annotations

from dataclasses import dataclass

from textual.app import App, ComposeResult
from textual.widgets import Footer, Header, TabbedContent, TabPane

from .protocol import request
from .transport import StdioTransport, TransportError, server_command
from .widgets.content_panel import ContentPanel
from .widgets.status_bar import StatusBar


@dataclass(frozen=True)
class Section:
    key: str
    label: str
    body: str


SECTIONS: tuple[Section, ...] = (
    Section(
        "world",
        "World",
        "Hello, OpenGaffer!\n\nYour world and calendar will appear here.",
    ),
    Section(
        "squad",
        "Squad",
        "Your players, contracts and injuries will appear here.",
    ),
    Section(
        "tactics",
        "Tactics",
        "Formation, roles and instructions will appear here.",
    ),
    Section(
        "table",
        "Table",
        "League standings will appear here.",
    ),
    Section(
        "inbox",
        "Inbox",
        "News, offers and messages will appear here.",
    ),
)


class OpenGafferApp(App[None]):
    """TUI shell: header, tabs, status bar and footer."""

    CSS_PATH = "styles.tcss"
    TITLE = "OpenGaffer"
    SUB_TITLE = "Client"
    BINDINGS = [
        ("q", "quit", "Quit"),
        ("p", "ping", "Ping server"),
    ]

    def __init__(
        self,
        server_cmd: str | None = None,
        *,
        auto_connect: bool = True,
    ) -> None:
        super().__init__()
        self._server_cmd = server_cmd
        self._auto_connect = auto_connect

    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent(initial=SECTIONS[0].key, id="tabs"):
            for section in SECTIONS:
                with TabPane(section.label, id=section.key):
                    yield ContentPanel(title=section.label, body=section.body)
        yield StatusBar(
            "Server: disconnected  ·  protocol v0",
            id="status",
        )
        yield Footer()

    def on_mount(self) -> None:
        if self._auto_connect:
            self.action_ping()

    def action_ping(self) -> None:
        self.run_worker(self._ping_server(), name="ping", exclusive=True)

    async def _ping_server(self) -> None:
        status = self.query_one(StatusBar)
        status.set_status("Server: checking…")

        transport = StdioTransport(command=server_command(self._server_cmd))
        try:
            await transport.start()
            response = await transport.send(request("system.ping"))
        except (OSError, TransportError) as exc:
            status.set_status(f"Server: disconnected  ·  {exc}")
            self._set_world(
                "Hello, OpenGaffer!\n\nCould not reach the server.",
            )
            return
        finally:
            await transport.close()

        body = response.get("body", {})
        if body.get("ok") is True:
            status.set_status("Server: connected  ·  protocol v0")
            self._set_world("Hello, OpenGaffer!\n\nServer answered pong.")
        else:
            error = body.get("error", {})
            code = error.get("code", "unknown")
            message = error.get("message", "unknown error")
            status.set_status(f"Server: error  ·  {code}")
            self._set_world(
                f"Hello, OpenGaffer!\n\nServer error: {message}",
            )

    def _set_world(self, body: str) -> None:
        pane = self.query_one("#world", TabPane)
        pane.query_one(ContentPanel).show("World", body)


if __name__ == "__main__":
    OpenGafferApp().run()
