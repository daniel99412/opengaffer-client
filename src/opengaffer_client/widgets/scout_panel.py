"""Transfer-market scouting panel for ``players.search``.

The panel owns the filter form and the paging offset, but delegates the actual
search request to an application callback so it works against the read-only
data source without knowing where it comes from. Selecting a row and pressing
"Use in signing" calls a second callback that prefills the Transfers tab.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.widgets import Button, Checkbox, DataTable, Input, Select, Static

from ..data_source import DataSourceError, PlayerSearchResult, PlayerSearchRow
from ..session import SessionError
from .finances_panel import format_money

SearchHandler = Callable[..., Awaitable[PlayerSearchResult]]
UseHandler = Callable[[PlayerSearchRow], None]

DEMO_NOTICE = "Demo mode: player search needs --live."
EMPTY_NOTICE = "Search to find players."
DEFAULT_LIMIT = 20
MAX_LIMIT = 50

POSITIONS: tuple[tuple[str, str], ...] = (
    ("Any position", "any"),
    ("Goalkeeper", "goalkeeper"),
    ("Defender", "defender"),
    ("Midfielder", "midfielder"),
    ("Forward", "forward"),
)

SEARCH_ERROR_LABELS = {
    "invalid_args": "Invalid filters",
    "not_found": "Not found",
    "database_unavailable": "Database unavailable",
    "unavailable": "Server unavailable",
}

COLUMNS: tuple[tuple[str, int | None], ...] = (
    ("Name", 20),
    ("Pos", 4),
    ("Ability", 7),
    ("Pot", 4),
    ("Age", 4),
    ("Club", 18),
    ("Wage", 9),
    ("Asking", 9),
)


def _money(cents: int | None) -> str:
    if cents is None:
        return "—"
    return format_money(cents)


def _error_message(error: DataSourceError) -> str:
    code = error.code or "error"
    label = SEARCH_ERROR_LABELS.get(code, "Search failed")
    return f"{label} [{code}]: {error}"


def _session_message(error: SessionError) -> str:
    code = error.code or "error"
    label = SEARCH_ERROR_LABELS.get(code, "Search failed")
    return f"{label} [{code}]: {error.message}"


class ScoutPanel(Vertical):
    """Filter form, result page and paging for the transfer market."""

    def __init__(
        self,
        *,
        search: SearchHandler | None = None,
        use_player: UseHandler | None = None,
        limit: int = DEFAULT_LIMIT,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._search = search
        self._use_player = use_player
        self._limit = max(1, min(int(limit), MAX_LIMIT))
        self._offset = 0
        self._total = 0
        self._rows: tuple[PlayerSearchRow, ...] = ()

    # ── compose ────────────────────────────────────────────────────────

    def compose(self) -> ComposeResult:
        yield Static("Scout · transfer market", classes="section-heading")
        with Horizontal(id="scout-filters-1"):
            yield Input(placeholder="Name", id="scout-query")
            yield Select(
                POSITIONS,
                prompt="Position",
                allow_blank=False,
                value="any",
                id="scout-position",
            )
            yield Input(placeholder="Min ability", id="scout-min-ability")
            yield Input(placeholder="Max age", id="scout-max-age")
            yield Checkbox("Free agents", value=False, id="scout-free-agents")
        with Horizontal(id="scout-filters-2"):
            yield Button(
                "Search",
                id="scout-search",
                variant="primary",
            )
            yield Button("Previous", id="scout-prev")
            yield Button("Next", id="scout-next")
            yield Button(
                "Use in signing",
                id="scout-use",
                variant="success",
                disabled=True,
            )
        yield Static("", id="scout-status", classes="lobby-status")
        yield DataTable(
            id="scout-table",
            zebra_stripes=True,
            cursor_type="row",
            show_row_labels=False,
        )

    def on_mount(self) -> None:
        table = self.query_one("#scout-table", DataTable)
        for label, width in COLUMNS:
            table.add_column(label, width=width, key=label.lower())
        if self._search is None:
            self._set_status(DEMO_NOTICE, style="yellow")
        else:
            self._set_status(EMPTY_NOTICE)
        self._sync_controls()

    # ── external state ─────────────────────────────────────────────────

    @property
    def total(self) -> int:
        return self._total

    @property
    def offset(self) -> int:
        return self._offset

    @property
    def rows(self) -> tuple[PlayerSearchRow, ...]:
        return self._rows

    @property
    def is_available(self) -> bool:
        return self._search is not None

    # ── events ─────────────────────────────────────────────────────────

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button = event.button.id
        if button == "scout-search":
            self._start_search(0)
        elif button == "scout-prev":
            self._start_search(max(0, self._offset - self._limit))
        elif button == "scout-next":
            if self._offset + self._limit < self._total:
                self._start_search(self._offset + self._limit)
        elif button == "scout-use":
            self._use_selected()

    def _start_search(self, offset: int) -> None:
        self.run_worker(
            self._run_search(offset),
            name="scout-search",
            group="scout",
            exclusive=True,
            exit_on_error=False,
        )

    async def _run_search(self, offset: int) -> None:
        if self._search is None:
            self._set_status(DEMO_NOTICE, style="yellow")
            return

        try:
            filters = self._filters()
        except ValueError as exc:
            self._set_status(str(exc), style="red")
            return

        self._set_status("Searching…")
        try:
            result = await self._search(
                **filters, limit=self._limit, offset=offset
            )
        except SessionError as exc:
            self._set_status(_session_message(exc), style="red")
            return
        except DataSourceError as exc:
            self._set_status(_error_message(exc), style="red")
            return
        except Exception as exc:  # keep the app alive on unexpected failures
            self._set_status(f"Search failed: {exc}", style="red")
            return

        self._offset = offset
        self._total = result.total
        self._rows = result.players
        self._render_result(result)

    def _use_selected(self) -> None:
        if self._use_player is None or not self._rows:
            return
        try:
            index = self.query_one("#scout-table", DataTable).cursor_row
        except NoMatches:
            return
        if 0 <= index < len(self._rows):
            self._use_player(self._rows[index])

    # ── input parsing ──────────────────────────────────────────────────

    def _filters(self) -> dict[str, Any]:
        query = self.query_one("#scout-query", Input).value.strip()
        position = self.query_one("#scout-position", Select).value
        free_agents = self.query_one(
            "#scout-free-agents", Checkbox
        ).value

        filters: dict[str, Any] = {}
        if query:
            filters["query"] = query
        if position not in (Select.BLANK, "any", None):
            filters["position"] = str(position)
        min_ability = self._optional_int(
            "#scout-min-ability", "Min ability", minimum=0, maximum=100
        )
        if min_ability is not None:
            filters["min_ability"] = min_ability
        max_age = self._optional_int(
            "#scout-max-age", "Max age", minimum=1, maximum=100
        )
        if max_age is not None:
            filters["max_age"] = max_age
        if free_agents:
            filters["free_agents"] = True
        return filters

    def _optional_int(
        self,
        selector: str,
        label: str,
        *,
        minimum: int,
        maximum: int,
    ) -> int | None:
        raw = self.query_one(selector, Input).value.strip()
        if not raw:
            return None
        try:
            value = int(raw)
        except ValueError as exc:
            raise ValueError(f"{label} must be a whole number.") from exc
        if not minimum <= value <= maximum:
            raise ValueError(f"{label} must be between {minimum} and {maximum}.")
        return value

    # ── rendering ──────────────────────────────────────────────────────

    def _render_result(self, result: PlayerSearchResult) -> None:
        try:
            table = self.query_one("#scout-table", DataTable)
        except NoMatches:
            return
        table.clear()
        for row in result.players:
            table.add_row(
                row.name or row.player_id,
                row.position or "—",
                str(row.ability),
                str(row.potential),
                str(row.age) if row.age is not None else "—",
                row.club_label,
                _money(row.wage_cents),
                _money(row.asking_price_cents),
                key=row.player_id or row.name,
            )

        if self._total == 0:
            self._set_status("No players match those filters.")
        else:
            first = self._offset + 1
            last = self._offset + len(result.players)
            page = self._offset // self._limit + 1
            pages = max(1, (self._total + self._limit - 1) // self._limit)
            self._set_status(
                f"{self._total} players · showing {first}-{last} · "
                f"page {page}/{pages}"
            )
        self._sync_controls()

    def _sync_controls(self) -> None:
        enabled = self._search is not None
        try:
            self.query_one("#scout-query", Input).disabled = not enabled
            self.query_one("#scout-position", Select).disabled = not enabled
            self.query_one("#scout-min-ability", Input).disabled = not enabled
            self.query_one("#scout-max-age", Input).disabled = not enabled
            self.query_one("#scout-free-agents", Checkbox).disabled = not enabled
            self.query_one("#scout-search", Button).disabled = not enabled
            self.query_one("#scout-prev", Button).disabled = (
                not enabled or self._offset <= 0
            )
            self.query_one("#scout-next", Button).disabled = (
                not enabled or self._offset + self._limit >= self._total
            )
            self.query_one("#scout-use", Button).disabled = (
                not enabled or self._use_player is None or not self._rows
            )
        except NoMatches:
            return

    def _set_status(self, text: str, *, style: str = "") -> None:
        try:
            self.query_one("#scout-status", Static).update(
                Text(text, style=style) if style else text
            )
        except NoMatches:
            return


__all__ = ["DEMO_NOTICE", "EMPTY_NOTICE", "ScoutPanel"]
