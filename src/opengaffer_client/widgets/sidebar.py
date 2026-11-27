"""Sidebar navigation with reusable items."""

from __future__ import annotations

from textual import on
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.message import Message
from textual.widgets import Label, ListItem, ListView, Static

SECTIONS: tuple[tuple[str, str], ...] = (
    ("world", "World"),
    ("squad", "Squad"),
    ("tactics", "Tactics"),
    ("table", "Table"),
    ("inbox", "Inbox"),
)


class NavItem(ListItem):
    """A single navigation entry."""

    def __init__(self, section: str, label: str) -> None:
        super().__init__()
        self.section = section
        self._label = label

    def compose(self) -> ComposeResult:
        yield Label(self._label)


class Sidebar(Vertical):
    """Brand + list of sections. Emits SectionSelected on navigation."""

    class SectionSelected(Message):
        """Posted when the user selects a section."""

        def __init__(self, section: str) -> None:
            super().__init__()
            self.section = section

    def compose(self) -> ComposeResult:
        yield Static("OPENGAFFER", classes="brand")
        yield ListView(
            *(NavItem(section, label) for section, label in SECTIONS),
            id="nav",
        )

    @on(ListView.Selected)
    def _on_selected(self, event: ListView.Selected) -> None:
        event.stop()
        item = event.item
        if isinstance(item, NavItem):
            self.post_message(self.SectionSelected(item.section))
