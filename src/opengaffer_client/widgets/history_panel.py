"""History tab: one row per season plus awards and a club palmarés.

The panel is passive. :func:`opengaffer_client.history.load_history` composes
the data from ``season.list`` + ``season.summary`` and the app calls
:meth:`HistoryPanel.show_history`; this widget only renders it. The awards
section follows the highlighted season row (newest finished season by
default). Demo mode keeps the tab visible but disabled, because the local
world has no season history.
"""

from __future__ import annotations

from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.widgets import DataTable, Static

from ..data_source import AwardPlayer, SeasonAwards
from ..history import History, SeasonHistory, TitleCount

DEMO_NOTICE = "Demo mode: season history needs --live."
EMPTY_NOTICE = "No season history for this world yet."
LOADING_NOTICE = "Loading season history…"
NO_TITLES_NOTICE = "No titles yet: finish a season to crown a champion."
NO_AWARDS_NOTICE = "No awards recorded for this season."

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

SCORER_COLUMNS = (
    ("Player", None),
    ("Club", None),
    ("Gls", 5),
)

ASSIST_COLUMNS = (
    ("Player", None),
    ("Club", None),
    ("Ast", 5),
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


class _AwardTable(DataTable):
    """Base for the compact top-five scorer/assist tables."""

    COLUMNS: tuple[tuple[str, int | None], ...] = ()
    STAT: str = "goals"

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(
            zebra_stripes=True,
            cursor_type="row",
            show_row_labels=False,
            **kwargs,
        )

    def on_mount(self) -> None:
        for label, width in self.COLUMNS:
            self.add_column(label, width=width, key=label.lower())

    def update_rows(self, players: tuple[AwardPlayer, ...]) -> None:
        if not self.is_mounted:
            return
        self.clear()
        for index, player in enumerate(players[:5]):
            self.add_row(
                Text(player.player_name or player.player_id or "—"),
                Text(player.club_label),
                Text(str(getattr(player, self.STAT)), style="bold"),
                key=f"{player.player_id or player.player_name or 'row'}:{index}",
            )


class HistoryScorersTable(_AwardTable):
    """The season's top scorers (at most five)."""

    COLUMNS = SCORER_COLUMNS
    STAT = "goals"


class HistoryAssistsTable(_AwardTable):
    """The season's top assist providers (at most five)."""

    COLUMNS = ASSIST_COLUMNS
    STAT = "assists"


def _awards_summary(season_name: str, awards: SeasonAwards) -> Text:
    """Render the single MVP/empty line above the award tables."""
    if awards.is_empty:
        return Text(f"{NO_AWARDS_NOTICE} ({season_name})", style="yellow")

    mvp = awards.mvp
    if mvp is None:
        return Text("MVP · —", style="dim")

    text = Text()
    text.append("MVP · ", style="bold")
    text.append(f"{mvp.player_name or mvp.player_id or '—'}", style="bold")
    text.append(f" ({mvp.club_label})")
    text.append(
        f" · {mvp.goals} G · {mvp.assists} A · score {mvp.score_label}"
    )
    return text


class HistoryPanel(Vertical):
    """Season-by-season results, awards and the club palmarés."""

    def __init__(self, *, enabled: bool = False, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._enabled = enabled
        # Kept in table order so a highlighted row can resolve its awards.
        self._seasons: tuple[SeasonHistory, ...] = ()

    def compose(self) -> ComposeResult:
        yield Static(
            "Season history",
            id="history-heading",
            classes="section-heading",
        )
        yield HistorySeasonsTable(id="history-seasons")
        yield Static(
            "Awards", id="history-awards-heading", classes="section-heading"
        )
        yield Static("", id="history-awards-summary", classes="awards-summary")
        with Horizontal(id="history-awards-tables"):
            with Vertical(classes="history-awards-column"):
                yield Static("Top scorers", classes="awards-caption")
                yield HistoryScorersTable(id="history-scorers")
            with Vertical(classes="history-awards-column"):
                yield Static("Top assists", classes="awards-caption")
                yield HistoryAssistsTable(id="history-assists")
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
        self._set_awards_visible(False)
        self._set_status(message, style="yellow")

    def show_loading(self) -> None:
        self._clear_tables()
        self._set_awards_visible(False)
        self._set_status(LOADING_NOTICE)

    def show_empty(self, message: str = EMPTY_NOTICE) -> None:
        self._clear_tables()
        self._set_awards_visible(False)
        self._set_status(message, style="yellow")

    def show_error(self, message: str) -> None:
        self._clear_tables()
        self._set_awards_visible(False)
        self._set_status(message, style="red")

    def show_history(self, history: History) -> None:
        """Render a loaded palmarés; an empty world keeps a clear notice."""
        if history.is_empty:
            self.show_empty()
            return

        self._seasons = history.seasons
        self._set_awards_visible(True)

        seasons = self._table(HistorySeasonsTable)
        if seasons is not None:
            seasons.update_rows(history.seasons)

        titles = self._table(HistoryTitlesTable)
        if titles is not None:
            titles.update_rows(history.titles)

        # Awards default to the newest finished season; the user can move the
        # season cursor to inspect any other one.
        default_index = next(
            (
                index
                for index, season in enumerate(history.seasons)
                if season.finished
            ),
            0,
        )
        self._render_awards_at(default_index)
        if seasons is not None:
            seasons.move_cursor(row=default_index, scroll=False)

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

    def on_data_table_row_highlighted(
        self, event: DataTable.RowHighlighted
    ) -> None:
        """Follow the season cursor so the awards section stays in sync."""
        seasons = self._table(HistorySeasonsTable)
        if seasons is None or event.data_table is not seasons:
            return
        self._render_awards_at(event.cursor_row)

    # ── rendering helpers ──────────────────────────────────────────────

    def _render_awards_at(self, index: int) -> None:
        if not 0 <= index < len(self._seasons):
            self._clear_awards()
            return

        season = self._seasons[index]
        awards = season.awards

        scorers = self._table(HistoryScorersTable)
        if scorers is not None:
            scorers.update_rows(awards.top_scorers)

        assists = self._table(HistoryAssistsTable)
        if assists is not None:
            assists.update_rows(awards.top_assists)

        self._set_awards_summary(_awards_summary(season.name, awards))

    def _table(self, kind: type[DataTable]) -> DataTable | None:
        try:
            return self.query_one(kind)
        except NoMatches:
            return None

    def _clear_tables(self) -> None:
        self._seasons = ()
        seasons = self._table(HistorySeasonsTable)
        if seasons is not None:
            seasons.update_rows(())
        titles = self._table(HistoryTitlesTable)
        if titles is not None:
            titles.update_rows(())
        self._clear_awards()

    def _clear_awards(self) -> None:
        scorers = self._table(HistoryScorersTable)
        if scorers is not None:
            scorers.update_rows(())
        assists = self._table(HistoryAssistsTable)
        if assists is not None:
            assists.update_rows(())
        self._set_awards_summary("")

    def _set_awards_summary(self, value: Text | str) -> None:
        try:
            self.query_one("#history-awards-summary", Static).update(value)
        except NoMatches:
            return

    def _set_awards_visible(self, visible: bool) -> None:
        for selector in (
            "#history-awards-heading",
            "#history-awards-summary",
            "#history-awards-tables",
        ):
            try:
                self.query_one(selector).display = visible
            except NoMatches:
                continue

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
    "HistoryAssistsTable",
    "HistoryPanel",
    "HistoryScorersTable",
    "HistorySeasonsTable",
    "HistoryTitlesTable",
    "LOADING_NOTICE",
    "NO_AWARDS_NOTICE",
    "NO_TITLES_NOTICE",
]
