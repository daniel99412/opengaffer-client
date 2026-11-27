"""Main application and tab layout."""

from __future__ import annotations

from dataclasses import dataclass

from textual.app import App, ComposeResult
from textual.widgets import Footer, Header, TabbedContent, TabPane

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
    BINDINGS = [("q", "quit", "Quit")]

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


if __name__ == "__main__":
    OpenGafferApp().run()
