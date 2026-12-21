"""Fixtures tab: next match banner plus the season calendar.

The panel renders ``fixtures.list`` for the club selected in Squad/Tactics/
Finances. It is read-only: :class:`~opengaffer_client.app.OpenGafferApp` loads
the list (also after ``round.played`` and offseason) and calls
:meth:`FixturesPanel.show_fixtures`. Selecting a played fixture enables the
**View match** action, which delegates to the Match tab through ``viewer``; a
scheduled fixture explains that it has no report yet.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable
from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.widgets import Button, DataTable, Static

from ..data_source import DataSourceError, FixtureList, FixtureRow

FixtureLoader = Callable[[], Awaitable[FixtureList]]
FixtureViewer = Callable[[str], None]
FixturePlayer = Callable[[str], Awaitable[None]]

DEMO_NOTICE = "Demo mode: fixtures need --live."
EMPTY_NOTICE = "No fixtures for this club yet."
NO_CLUB_NOTICE = "Select a club to see its fixtures."
LOADING_NOTICE = "Loading fixtures…"
NOT_PLAYED_NOTICE = "Not played yet: only played fixtures have a report."
NO_NEXT_NOTICE = "Next match · No scheduled fixtures left."

COLUMNS = (
    ("Round", 5),
    ("Date", 10),
    ("H/A", 4),
    ("Opponent", None),
    ("Score", 7),
)


def _short_date(value: str) -> str:
    """Keep the calendar day from an ISO-8601 timestamp."""
    return value[:10] if len(value) >= 10 else (value or "—")


def _round_label(row: FixtureRow) -> str:
    label = f"R{row.round}"
    if row.leg > 1:
        label += f" L{row.leg}"
    return label


def render_next_match(fixtures: FixtureList, club_id: str) -> str:
    """Render the "Next match" banner for the first scheduled fixture."""
    row = fixtures.next_scheduled(club_id)
    if row is None:
        return NO_NEXT_NOTICE

    opponent, venue = row.opponent(club_id)
    prefix = "vs" if venue == "Home" else "@"
    parts = [
        f"Next match · Round {row.round}",
        _short_date(row.match_date),
        f"{prefix} {opponent}",
        f"({venue})",
    ]
    if row.leg > 1:
        parts.insert(1, f"leg {row.leg}")
    return " · ".join(part for part in parts if part)


class FixturesTable(DataTable):
    """One row per fixture, in the server's round/leg/date order."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(
            zebra_stripes=True,
            cursor_type="row",
            show_row_labels=False,
            **kwargs,
        )

    def on_mount(self) -> None:
        for label, width in COLUMNS:
            self.add_column(label, width=width, key=label.lower())

    def update_rows(
        self,
        fixtures: tuple[FixtureRow, ...],
        club_id: str,
    ) -> None:
        if not self.is_mounted:
            return
        self.clear()
        for index, row in enumerate(fixtures):
            opponent, venue = row.opponent(club_id)
            self.add_row(
                Text(_round_label(row)),
                Text(_short_date(row.match_date)),
                Text(venue),
                Text(opponent),
                Text(
                    row.score_label,
                    style="bold" if row.is_played else "dim",
                ),
                key=row.fixture_id or f"row-{index}",
            )


class FixturesPanel(Vertical):
    """Next match, upcoming/played calendar and the View match action."""

    def __init__(
        self,
        loader: FixtureLoader | None = None,
        viewer: FixtureViewer | None = None,
        player: FixturePlayer | None = None,
        *,
        enabled: bool | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._loader = loader
        self._viewer = viewer
        self._player = player
        self._enabled = bool(loader) if enabled is None else enabled
        self._fixtures: tuple[FixtureRow, ...] = ()
        self._fixture_list = FixtureList()
        self._club_id = ""
        self._club_name = ""
        self._season_name = ""
        self._selected: FixtureRow | None = None
        self._live_fixture_ids: set[str] = set()

    def compose(self) -> ComposeResult:
        actions_enabled = self._enabled and self._viewer is not None
        play_enabled = self._enabled and self._player is not None
        yield Static("Fixtures", id="fixtures-title", classes="section-heading")
        yield Static("", id="fixtures-next", classes="fixtures-next")
        yield FixturesTable(id="fixtures-table")
        with Horizontal(id="fixtures-controls"):
            yield Button(
                "View match",
                id="fixtures-view",
                variant="primary",
                disabled=not actions_enabled,
            )
            yield Button(
                "Play match",
                id="fixtures-play",
                variant="success",
                disabled=not play_enabled,
            )
            yield Button(
                "Refresh",
                id="fixtures-refresh",
                disabled=not self._enabled,
            )
        yield Static("", id="fixtures-status", classes="lobby-status")

    def on_mount(self) -> None:
        if not self._enabled:
            self.show_disabled()
        else:
            self.show_loading()

    # ── state transitions ──────────────────────────────────────────────

    def show_disabled(self, message: str = DEMO_NOTICE) -> None:
        """Demo mode: keep the tab readable but explain ``--live`` is needed."""
        self._reset(EMPTY_NOTICE, message, style="yellow")

    def show_loading(self) -> None:
        self._reset(LOADING_NOTICE, LOADING_NOTICE, style="")

    def show_empty(self, message: str = EMPTY_NOTICE) -> None:
        self._reset(message, message, style="yellow")

    def show_error(self, message: str) -> None:
        self._reset(EMPTY_NOTICE, message, style="red")

    def show_fixtures(
        self,
        fixtures: FixtureList,
        *,
        club_id: str = "",
        club_name: str = "",
        season_name: str = "",
    ) -> None:
        """Render a loaded ``fixtures.list`` payload."""
        self._club_id = club_id or self._club_id
        self._club_name = club_name or self._club_name
        self._season_name = season_name or self._season_name
        self._fixture_list = fixtures
        self._fixtures = fixtures.fixtures

        self._set_title()
        self._set_next(render_next_match(fixtures, self._club_id))

        live_index = next(
            (
                index
                for index, row in enumerate(self._fixtures)
                if row.fixture_id in self._live_fixture_ids
                and not row.is_played
            ),
            None,
        )
        target = live_index if live_index is not None else 0

        table = self._table()
        if table is not None:
            table.update_rows(self._fixtures, self._club_id)
            if self._fixtures:
                table.move_cursor(row=target, scroll=False)

        if not self._fixtures:
            self._select(None)
            self._set_status(
                NO_CLUB_NOTICE if not self._club_id else EMPTY_NOTICE,
                style="yellow",
            )
            return

        self._select(target)

    def set_live_fixtures(self, fixture_ids: Iterable[str]) -> None:
        """Remember fixtures that are live in the shared matchday.

        Live fixtures can be opened with Play match even if they are not the
        next scheduled row (their server status may still be ``scheduled``
        until the match finishes).
        """
        self._live_fixture_ids = {str(item) for item in fixture_ids if item}
        self._sync_play_button()
        if self._selected is not None and self._selected.fixture_id in (
            self._live_fixture_ids
        ) and not self._selected.is_played:
            self._set_status(
                "Matchday live · press Play match.", style="green"
            )

    def set_enabled(self, enabled: bool, reason: str = "") -> None:
        """Enable/disable the panel controls (used after live state lands)."""
        self._enabled = enabled
        button = self._refresh_button()
        if button is not None:
            button.disabled = not enabled
        if not enabled and reason:
            self._set_status(reason, style="yellow")
        else:
            self._sync_view_button()
            self._sync_play_button()

    def set_action_status(self, message: str, *, style: str = "") -> None:
        """Show an action message without clearing the calendar."""
        self._set_status(message, style=style)

    def row_by_id(self, fixture_id: str) -> FixtureRow | None:
        """The loaded row for ``fixture_id`` (used by Match Day)."""
        return next(
            (
                row
                for row in self._fixtures
                if row.fixture_id == fixture_id
            ),
            None,
        )

    # ── selection ──────────────────────────────────────────────────────

    def on_data_table_row_highlighted(
        self, event: DataTable.RowHighlighted
    ) -> None:
        if event.data_table is not self._table():
            return
        self._select(event.cursor_row)

    def on_data_table_row_selected(
        self, event: DataTable.RowSelected
    ) -> None:
        if event.data_table is not self._table():
            return
        self._open_selected()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "fixtures-view":
            self._open_selected()
        elif event.button.id == "fixtures-play":
            self._play_selected()
        elif event.button.id == "fixtures-refresh":
            self._reload_async()

    def _reload_async(self) -> None:
        self.run_worker(
            self._reload(),
            name="fixtures",
            group="fixtures",
            exclusive=True,
            exit_on_error=False,
        )

    async def _reload(self) -> None:
        if self._loader is None:
            self.show_disabled()
            return
        self.show_loading()
        try:
            fixtures = await self._loader()
        except DataSourceError as exc:
            self.show_error(f"Fixtures unavailable: {exc}")
            return
        self.show_fixtures(
            fixtures,
            club_id=self._club_id,
            club_name=self._club_name,
            season_name=self._season_name,
        )

    def _select(self, index: int | None) -> None:
        if index is None or not 0 <= index < len(self._fixtures):
            self._selected = None
            self._sync_view_button()
            self._sync_play_button()
            if self._fixtures:
                self._set_status("")
            return

        self._selected = self._fixtures[index]
        self._sync_view_button()
        self._sync_play_button()
        row = self._selected
        if row.is_played:
            opponent, venue = row.opponent(self._club_id)
            self._set_status(
                f"Round {row.round} · {venue} {opponent} · "
                f"{row.score_label} · press View match"
            )
        elif row.fixture_id in self._live_fixture_ids:
            self._set_status(
                "Matchday live · press Play match.", style="green"
            )
        elif self._is_next(row):
            self._set_status(
                f"{NOT_PLAYED_NOTICE} Next match: press Play match."
            )
        else:
            self._set_status(NOT_PLAYED_NOTICE, style="yellow")

    def _is_playable(self, row: FixtureRow | None) -> bool:
        if row is None or row.is_played or not row.fixture_id:
            return False
        return (
            self._is_next(row)
            or row.fixture_id in self._live_fixture_ids
        )

    def _play_selected(self) -> None:
        row = self._selected
        if self._player is None or row is None or not row.fixture_id:
            return
        if not self._is_playable(row):
            self._set_status(
                "Only the next scheduled or live fixture can be played.",
                style="yellow",
            )
            return
        self.run_worker(
            self._player(row.fixture_id),
            name="fixtures-play",
            group="fixtures",
            exclusive=True,
            exit_on_error=False,
        )

    def _is_next(self, row: FixtureRow | None) -> bool:
        if row is None or row.is_played or not row.fixture_id:
            return False
        next_row = self._fixture_list.next_scheduled(self._club_id)
        return bool(
            next_row is not None
            and next_row.fixture_id
            and next_row.fixture_id == row.fixture_id
        )

    def _open_selected(self) -> None:
        if self._viewer is None or self._selected is None:
            return
        if not self._selected.is_played:
            self._set_status(NOT_PLAYED_NOTICE, style="yellow")
            return
        fixture_id = self._selected.fixture_id
        if not fixture_id:
            self._set_status("This fixture has no id in the server data.")
            return
        self._viewer(fixture_id)

    # ── rendering helpers ──────────────────────────────────────────────

    def _reset(
        self, next_line: str, status: str, *, style: str = ""
    ) -> None:
        self._fixtures = ()
        self._fixture_list = FixtureList()
        self._selected = None
        self._set_title()
        self._set_next(next_line)
        table = self._table()
        if table is not None:
            table.update_rows((), self._club_id)
        self._sync_view_button()
        self._sync_play_button()
        self._set_status(status, style=style)

    def _set_title(self) -> None:
        parts = ["Fixtures"]
        if self._club_name or self._club_id:
            parts.append(self._club_name or self._club_id)
        if self._season_name:
            parts.append(self._season_name)
        self._update("#fixtures-title", " · ".join(parts))

    def _set_next(self, text: str) -> None:
        self._update("#fixtures-next", text)

    def _set_status(self, text: str, *, style: str = "") -> None:
        self._update(
            "#fixtures-status",
            Text(text, style=style) if style else text,
        )

    def _update(self, selector: str, value: Any) -> None:
        try:
            self.query_one(selector, Static).update(value)
        except NoMatches:
            return

    def _table(self) -> FixturesTable | None:
        try:
            return self.query_one(FixturesTable)
        except NoMatches:
            return None

    def _refresh_button(self) -> Button | None:
        try:
            return self.query_one("#fixtures-refresh", Button)
        except NoMatches:
            return None

    def _view_button(self) -> Button | None:
        try:
            return self.query_one("#fixtures-view", Button)
        except NoMatches:
            return None

    def _sync_view_button(self) -> None:
        button = self._view_button()
        if button is None:
            return
        playable = bool(
            self._enabled
            and self._viewer is not None
            and self._selected is not None
            and self._selected.is_played
            and self._selected.fixture_id
        )
        button.disabled = not playable

    def _play_button(self) -> Button | None:
        try:
            return self.query_one("#fixtures-play", Button)
        except NoMatches:
            return None

    def _sync_play_button(self) -> None:
        button = self._play_button()
        if button is None:
            return
        # Live mode, a next scheduled/live fixture and a Play handler.
        button.disabled = not (
            self._enabled
            and self._player is not None
            and self._is_playable(self._selected)
        )


__all__ = [
    "COLUMNS",
    "DEMO_NOTICE",
    "EMPTY_NOTICE",
    "FixtureLoader",
    "FixturePlayer",
    "FixtureViewer",
    "FixturesPanel",
    "FixturesTable",
    "LOADING_NOTICE",
    "NO_CLUB_NOTICE",
    "NO_NEXT_NOTICE",
    "NOT_PLAYED_NOTICE",
    "render_next_match",
]
