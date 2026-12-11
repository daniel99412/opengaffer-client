"""History tab: one row per season plus a club palmarés.

The panel is passive. :func:`opengaffer_client.history.load_history` composes
the data from ``season.list`` + ``season.summary`` and the app calls
:meth:`HistoryPanel.show_history`; this widget only renders it. Demo mode keeps
the tab visible but disabled, because the local world has no season history.
"""

from __future__ import annotations

from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.css.query import NoMatches
from textual.widgets import DataTable, Static

from ..history import History, SeasonHistory, TitleCount

DEMO_NOTICE = "Demo mode: season history needs --live."
EMPTY_NOTICE = "No season history for this world yet."
LOADING_NOTICE = "Loading season history…"
NO_TITLES_NOTICE = "No titles yet: finish a season to crown a champion."

SEASON_COLUMNS = (
    ("Season", 14),
    ("Status", 12),
    ("Champion", None),
    ("Matches", 8),
    ("Goals", 7),
)

TITLE_COLUMNS = (
    ("Club", None),
    ("Titles", 7),
)

CURRENT_STYLE = "bold reverse"


class HistorySeasonsTable(DataTable):
    """One row per season, newest first; the current season is highlighted."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(
            zebra_stripes=True,
            cursor_type="row",
            show_row_labels=False,
            **kwargs,
        )

    def on_mount(self) -> None:
        for label, width in SEASON_COLUMNS:
            self.add_column(label, width=width, key=label.lower())

    def update_rows(self, seasons: tuple[SeasonHistory, ...]) -> None:
        if not self.is_mounted:
            return
        self.clear()
        for season in seasons:
            name = Text(
                season.name,
                style=CURRENT_STYLE if season.is_current else None,
            )
            self.add_row(
                name,
                Text(season.status_label),
                Text(season.champion_label),
                Text(season.matches_label),
                Text(season.goals_label),
                key=season.season_id or season.name,
            )


class HistoryTitlesTable(DataTable):
    """Championships aggregated per club, sorted by titles then name."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(
            zebra_stripes=True,
            cursor_type="row",
            show_row_labels=False,
            **kwargs,
        )

    def on_mount(self) -> None:
        for label, width in TITLE_COLUMNS:
            self.add_column(label, width=width, key=label.lower())

    def update_rows(self, titles: tuple[TitleCount, ...]) -> None:
        if not self.is_mounted:
            return
        self.clear()
        for title in titles:
            self.add_row(
                Text(title.club),
                Text(str(title.titles), style="bold"),
                key=title.club,
            )


class HistoryPanel(Vertical):
    """Season-by-season results and the club palmarés for one world."""

    def __init__(self, *, enabled: bool = False, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._enabled = enabled

    def compose(self) -> ComposeResult:
        yield Static(
            "Season history",
            id="history-heading",
            classes="section-heading",
        )
        yield HistorySeasonsTable(id="history-seasons")
        yield Static("Titles", id="history-titles-heading", classes="section-heading")
        yield HistoryTitlesTable(id="history-titles")
        yield Static("", id="history-status", classes="lobby-status")

    def on_mount(self) -> None:
        if not self._enabled:
            self.show_disabled()
        else:
            self.show_empty(LOADING_NOTICE)

    # ── state transitions ──────────────────────────────────────────────

    def show_disabled(self, message: str = DEMO_NOTICE) -> None:
        """Demo mode: keep the tab readable but explain ``--live`` is needed."""
        self._clear_tables()
        self._set_status(message, style="yellow")

    def show_loading(self) -> None:
        self._clear_tables()
        self._set_status(LOADING_NOTICE)

    def show_empty(self, message: str = EMPTY_NOTICE) -> None:
        self._clear_tables()
        self._set_status(message, style="yellow")

    def show_error(self, message: str) -> None:
        self._clear_tables()
        self._set_status(message, style="red")

    def show_history(self, history: History) -> None:
        """Render a loaded palmarés; an empty world keeps a clear notice."""
        if history.is_empty:
            self.show_empty()
            return

        seasons = self._table(HistorySeasonsTable)
        if seasons is not None:
            seasons.update_rows(history.seasons)

        titles = self._table(HistoryTitlesTable)
        if titles is not None:
            titles.update_rows(history.titles)

        parts = [
            f"{len(history.seasons)} seasons",
            f"{history.finished_count} finished",
            f"{len(history.titles)} title clubs",
        ]
        message = " · ".join(parts)
        if not history.titles:
            message += f" · {NO_TITLES_NOTICE}"
        if history.failed_count:
            message += f" · {history.failed_count} season summaries unavailable"
        self._set_status(
            message, style="yellow" if history.failed_count else ""
        )

    # ── rendering helpers ──────────────────────────────────────────────

    def _table(self, kind: type[DataTable]) -> DataTable | None:
        try:
            return self.query_one(kind)
        except NoMatches:
            return None

    def _clear_tables(self) -> None:
        seasons = self._table(HistorySeasonsTable)
        if seasons is not None:
            seasons.update_rows(())
        titles = self._table(HistoryTitlesTable)
        if titles is not None:
            titles.update_rows(())

    def _set_status(self, text: str, *, style: str = "") -> None:
        try:
            self.query_one("#history-status", Static).update(
                Text(text, style=style) if style else text
            )
        except NoMatches:
            return


__all__ = [
    "DEMO_NOTICE",
    "EMPTY_NOTICE",
    "HistoryPanel",
    "HistorySeasonsTable",
    "HistoryTitlesTable",
    "LOADING_NOTICE",
    "NO_TITLES_NOTICE",
]
