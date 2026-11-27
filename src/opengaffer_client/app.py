"""Main application and screen layout."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Header

from .widgets.content_panel import ContentPanel
from .widgets.sidebar import Sidebar
from .widgets.status_bar import StatusBar

SECTION_CONTENT: dict[str, tuple[str, str]] = {
    "world": (
        "World",
        "Hello, OpenGaffer!\n\nYour world and calendar will appear here.",
    ),
    "squad": (
        "Squad",
        "Your players, contracts and injuries will appear here.",
    ),
    "tactics": (
        "Tactics",
        "Formation, roles and instructions will appear here.",
    ),
    "table": (
        "Table",
        "League standings will appear here.",
    ),
    "inbox": (
        "Inbox",
        "News, offers and messages will appear here.",
    ),
}


class OpenGafferApp(App[None]):
    """TUI shell: header, sidebar, content panel and status bar."""

    CSS_PATH = "styles.tcss"
    TITLE = "OpenGaffer"
    SUB_TITLE = "Client"
    BINDINGS = [("q", "quit", "Quit")]

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="shell"):
            yield Sidebar()
            with Vertical(id="main"):
                yield ContentPanel(id="content")
                yield StatusBar(
                    "Server: disconnected  ·  protocol v0",
                    id="status",
                )
        yield Footer()

    def on_mount(self) -> None:
        self._show_section("world")

    def on_sidebar_section_selected(self, message: Sidebar.SectionSelected) -> None:
        self._show_section(message.section)

    def _show_section(self, section: str) -> None:
        title, body = SECTION_CONTENT[section]
        self.query_one(ContentPanel).show(title, body)


if __name__ == "__main__":
    OpenGafferApp().run()
