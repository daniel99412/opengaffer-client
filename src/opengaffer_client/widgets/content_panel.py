"""Bordered content panel that can swap its text without being rebuilt."""

from __future__ import annotations

from typing import Any

from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.widgets import Static


class ContentPanel(VerticalScroll):
    """Reusable panel with a title and a body."""

    def __init__(self, title: str = "", body: str = "", **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._title = title
        self._body = body

    def compose(self) -> ComposeResult:
        yield Static(self._title, classes="panel-title")
        yield Static(self._body, classes="panel-body")

    def show(self, title: str, body: str) -> None:
        """Update the panel in place."""
        self.query_one(".panel-title", Static).update(title)
        self.query_one(".panel-body", Static).update(body)
