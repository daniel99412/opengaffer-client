"""Match tab: live Match Day panel plus played-match reports.

The old free-form fixture-id input is gone: the Match tab shows the live
fixture automatically when the selected club has one, otherwise it lists the
club's played fixtures (by round/opponent/score) and renders the selected
report.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.css.query import NoMatches
from textual.widgets import Button, DataTable, Static

from ..data_source import (
    DataSourceError,
    FixtureRow,
    MatchAssist,
    MatchEvent,
    MatchReport,
    MatchStats,
    NotFoundError,
)
from .match_day import MatchDayPanel

MatchReportHandler = Callable[[str, str], Awaitable[MatchReport]]
WorldIdProvider = Callable[[], str | None]

DEMO_NOTICE = "Match reports need live mode: start the client with --live."
EMPTY_NOTICE = "No matches yet. Start the matchday from World."
NO_WORLD_NOTICE = "Load a live world first: the fixture belongs to it."
LOADING_NOTICE = "Loading match…"
REPORT_COLUMNS = (
    ("Round", 6),
    ("Opponent", None),
    ("Score", 7),
)


def _kind_label(kind: str) -> str:
    label = kind.replace("_", " ").strip()
    return label[:1].upper() + label[1:] if label else "Event"


def _event_line(event: MatchEvent) -> str:
    minute = f"{event.minute}'" if event.minute else "—'"
    parts = [f"{minute:<4}", _kind_label(event.kind)]
    if event.team:
        parts.append(event.team)
    player = event.player_name or event.player
    if player:
        parts.append(player)
    line = " · ".join(parts)
    if event.detail:
        line += f" · {event.detail}"
    return line


def _stats_lines(stats: MatchStats) -> list[str]:
    return [
        "Stats",
        f"  Possession {stats.possession_home}%–{stats.possession_away}%"
        f" · Shots {stats.shots_home}–{stats.shots_away}"
        f" · On target {stats.shots_on_target_home}–"
        f"{stats.shots_on_target_away}",
        f"  Corners {stats.corners_home}–{stats.corners_away}"
        f" · Fouls {stats.fouls_home}–{stats.fouls_away}",
    ]


def _assist_fragment(assist: MatchAssist) -> str:
    name = assist.player_name or assist.player_id or "—"
    minute = f"{assist.minute}' " if assist.minute else ""
    team = f" ({assist.team})" if assist.team else ""
    return f"{minute}{name}{team}"


def _short_hash(value: str, length: int = 16) -> str:
    return value if len(value) <= length else value[:length] + "…"


def render_match_report(report: MatchReport) -> str:
    """Render a :class:`MatchReport` as the panel body text."""
    home = report.home_club_name or report.home_club_id or "Home"
    away = report.away_club_name or report.away_club_id or "Away"

    lines = [
        f"Round {report.round} · leg {report.leg} · "
        f"{home} {report.home_goals}–{report.away_goals} {away}",
    ]
    if report.digest:
        lines.append(f"Digest {_short_hash(report.digest)}")
    if report.trace_hash:
        lines.append(f"Trace {_short_hash(report.trace_hash)}")

    if report.stats is not None:
        lines.append("")
        lines.extend(_stats_lines(report.stats))

    lines.extend(["", "Scorers"])
    if report.home_scorers or report.away_scorers:
        lines.append(
            f"  {home}: {', '.join(report.home_scorers) or '—'}"
        )
        lines.append(
            f"  {away}: {', '.join(report.away_scorers) or '—'}"
        )
    else:
        lines.append("  None recorded.")

    if report.assists:
        lines.append(
            "Assists: "
            + ", ".join(_assist_fragment(assist) for assist in report.assists)
        )

    lines.extend(["", "Events"])
    if report.events:
        lines.extend(f"  {_event_line(event)}" for event in report.events)
    else:
        lines.append("  No minute-by-minute events were recorded.")

    if report.cards:
        lines.extend(["", "Cards"])
        lines.extend(f"  {card}" for card in report.cards)
    if report.injuries:
        lines.extend(["", "Injuries"])
        lines.extend(f"  {injury}" for injury in report.injuries)

    return "\n".join(lines)


def _round_label(row: FixtureRow) -> str:
    label = f"R{row.round}"
    if row.leg > 1:
        label += f" L{row.leg}"
    return label


def _opponent_label(row: FixtureRow, club_id: str) -> str:
    opponent, venue = row.opponent(club_id)
    prefix = "vs" if venue == "Home" else "@"
    return f"{prefix} {opponent}"


class MatchReportPanel(Vertical):
    """Played-fixture selector plus the rendered match report (no id input)."""

    def __init__(
        self,
        report: MatchReportHandler | None = None,
        world_id: WorldIdProvider | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._report_handler = report
        self._world_id = world_id
        self._played: tuple[FixtureRow, ...] = ()
        self._club_id = ""
        self._current_fixture_id = ""
        self._current_report: MatchReport | None = None
        self._loading_fixture_id = ""
        self._ignore_highlight_row: int | None = None
        self._suppress_highlight = False

    def compose(self) -> ComposeResult:
        yield DataTable(
            id="match-report-list",
            zebra_stripes=True,
            cursor_type="row",
            show_row_labels=False,
        )
        yield Static("", id="match-report-status", classes="lobby-status")
        with VerticalScroll(id="match-report-scroll"):
            yield Static("", id="match-report-body", classes="match-report")

    def on_mount(self) -> None:
        table = self.query_one("#match-report-list", DataTable)
        for label, width in REPORT_COLUMNS:
            table.add_column(label, width=width, key=label.lower())

    @property
    def current_fixture_id(self) -> str:
        return self._current_fixture_id

    @property
    def current_report(self) -> MatchReport | None:
        return self._current_report

    def set_played_fixtures(
        self,
        rows: tuple[FixtureRow, ...] | list[FixtureRow],
        club_id: str,
        *,
        selected_id: str = "",
    ) -> None:
        """Populate the played-fixture list without exposing raw fixture ids."""
        self._played = tuple(rows)
        self._club_id = club_id
        try:
            table = self.query_one("#match-report-list", DataTable)
        except NoMatches:
            return
        self._suppress_highlight = True
        table.clear()
        selected_index: int | None = None
        for index, row in enumerate(self._played):
            table.add_row(
                Text(_round_label(row)),
                Text(_opponent_label(row, club_id)),
                Text(row.score_label, style="bold"),
                key=row.fixture_id or f"report-{index}",
            )
            if selected_id and row.fixture_id == selected_id:
                selected_index = index
        if selected_index is not None and self._played:
            table.move_cursor(row=selected_index, scroll=False)
            self._loading_fixture_id = selected_id
            self._ignore_highlight_row = selected_index
        elif self._played:
            self._ignore_highlight_row = 0
        else:
            self._ignore_highlight_row = None
        self._suppress_highlight = False

    def focus_report(self) -> None:
        try:
            self.query_one("#match-report-list", DataTable).focus()
        except NoMatches:
            pass

    def show_loading(self, text: str = LOADING_NOTICE) -> None:
        self._set_status(text)

    def show_error(self, text: str) -> None:
        self._set_status(text)
        self._current_fixture_id = ""
        self._current_report = None
        self._set_body("")

    def clear(self) -> None:
        self._current_fixture_id = ""
        self._current_report = None
        self._set_body("")
        self._set_status("")

    def show_report(self, report: MatchReport) -> None:
        """Render an already-loaded report (live finish or ``matches.report``)."""
        home = report.home_club_name or report.home_club_id or "Home"
        away = report.away_club_name or report.away_club_id or "Away"
        self._current_fixture_id = report.fixture_id
        self._current_report = report
        self._set_status(
            f"Round {report.round} · {home} {report.home_goals}–"
            f"{report.away_goals} {away}"
        )
        self._set_body(render_match_report(report))

    def select_fixture(self, fixture_id: str) -> None:
        """Select a played fixture in the list and load its report."""
        fixture = (fixture_id or "").strip()
        if not fixture:
            return
        try:
            table = self.query_one("#match-report-list", DataTable)
        except NoMatches:
            table = None
        if table is not None:
            for index, row in enumerate(self._played):
                if row.fixture_id == fixture:
                    self._suppress_highlight = True
                    table.move_cursor(row=index, scroll=False)
                    self._suppress_highlight = False
                    break
        self._loading_fixture_id = fixture
        self.run_worker(
            self.load_report(fixture),
            name="match-report",
            group="match-report",
            exclusive=True,
            exit_on_error=False,
        )

    async def load_report(self, fixture_id: str) -> None:
        self._loading_fixture_id = fixture_id
        try:
            if self._report_handler is None:
                self.show_error(DEMO_NOTICE)
                return
            world_id = self._world_id() if self._world_id is not None else None
            if not world_id:
                self.show_error(NO_WORLD_NOTICE)
                return
            self.show_loading()
            try:
                report = await self._report_handler(world_id, fixture_id)
            except NotFoundError:
                self.show_error("Match not found in this world.")
                return
            except DataSourceError as exc:
                self.show_error(f"Match report unavailable: {exc}")
                return
            self.show_report(report)
        finally:
            if self._loading_fixture_id == fixture_id:
                self._loading_fixture_id = ""

    def on_data_table_row_highlighted(
        self, event: DataTable.RowHighlighted
    ) -> None:
        if event.data_table.id != "match-report-list":
            return
        if self._suppress_highlight:
            return
        index = event.cursor_row
        if self._ignore_highlight_row is not None:
            ignored = self._ignore_highlight_row
            self._ignore_highlight_row = None
            if index == ignored:
                return
        if not 0 <= index < len(self._played):
            return
        fixture_id = self._played[index].fixture_id
        if not fixture_id:
            return
        if fixture_id == self._loading_fixture_id:
            return
        if (
            fixture_id == self._current_fixture_id
            and self._current_report is not None
        ):
            return
        self.run_worker(
            self.load_report(fixture_id),
            name="match-report",
            group="match-report",
            exclusive=True,
            exit_on_error=False,
        )

    def _set_status(self, text: str) -> None:
        try:
            self.query_one("#match-report-status", Static).update(text)
        except NoMatches:
            pass

    def _set_body(self, text: str) -> None:
        try:
            self.query_one("#match-report-body", Static).update(text)
        except NoMatches:
            pass


class MatchPanel(Vertical):
    """Single Match tab page: live match, report browser or empty state."""

    def __init__(
        self,
        report: MatchReportHandler | None = None,
        world_id: WorldIdProvider | None = None,
        *,
        live: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._report_handler = report
        self._world_id = world_id
        self._live = bool(live)
        self._mode = ""

    def compose(self) -> ComposeResult:
        yield Static("Match", id="match-title", classes="section-heading")
        yield Vertical(id="match-live")
        yield MatchReportPanel(
            report=self._report_handler,
            world_id=self._world_id,
            id="match-report-panel",
        )
        yield Static("", id="match-empty", classes="lobby-status")

    def on_mount(self) -> None:
        if not self._live:
            self.show_demo()
        else:
            self.show_empty_mode(EMPTY_NOTICE)

    # ── mode switching ─────────────────────────────────────────────────

    def _set_mode(self, mode: str) -> None:
        self._mode = mode
        for selector, visible in (
            ("#match-live", mode == "live"),
            ("#match-report-panel", mode == "report"),
            ("#match-empty", mode == "empty"),
        ):
            try:
                self.query_one(selector).display = visible
            except NoMatches:
                pass

    @property
    def mode(self) -> str:
        return self._mode

    def show_demo(self) -> None:
        self.show_empty_mode(DEMO_NOTICE)

    def show_empty_mode(self, text: str = EMPTY_NOTICE) -> None:
        try:
            self.query_one("#match-empty", Static).update(text)
        except NoMatches:
            pass
        self._set_mode("empty")

    def show_live_mode(self) -> None:
        self._set_mode("live")

    def show_report_mode(self) -> None:
        self._set_mode("report")

    # ── live widget management ─────────────────────────────────────────

    def live_widget(self) -> MatchDayPanel | None:
        try:
            return self.query_one("#match-live", Vertical).query_one(
                MatchDayPanel
            )
        except NoMatches:
            return None

    async def show_live(self, widget: MatchDayPanel) -> None:
        await self.clear_live()
        container = self.query_one("#match-live", Vertical)
        await container.mount(widget)
        self.show_live_mode()

    async def clear_live(self) -> None:
        try:
            container = self.query_one("#match-live", Vertical)
        except NoMatches:
            return
        for child in list(container.children):
            await child.remove()

    # ── report delegation ──────────────────────────────────────────────

    def report_panel(self) -> MatchReportPanel:
        return self.query_one("#match-report-panel", MatchReportPanel)

    def set_played_fixtures(
        self,
        rows: tuple[FixtureRow, ...] | list[FixtureRow],
        club_id: str,
        *,
        selected_id: str = "",
    ) -> None:
        self.report_panel().set_played_fixtures(
            rows, club_id, selected_id=selected_id
        )

    def show_report(self, report: MatchReport) -> None:
        self.show_report_mode()
        self.report_panel().show_report(report)

    def select_fixture(self, fixture_id: str) -> None:
        self.show_report_mode()
        self.report_panel().select_fixture(fixture_id)

    def clear_report(self) -> None:
        self.report_panel().clear()

    def current_fixture_id(self) -> str:
        return self.report_panel().current_fixture_id

    def current_report(self) -> MatchReport | None:
        return self.report_panel().current_report

    def focus_report(self) -> None:
        self.report_panel().focus_report()


__all__ = [
    "DEMO_NOTICE",
    "EMPTY_NOTICE",
    "LOADING_NOTICE",
    "MatchPanel",
    "MatchReportHandler",
    "MatchReportPanel",
    "NO_WORLD_NOTICE",
    "WorldIdProvider",
    "render_match_report",
]
