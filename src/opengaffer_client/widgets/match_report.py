"""Read-only match report browser for played fixtures."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.css.query import NoMatches
from textual.widgets import Button, Input, Static

from ..data_source import (
    DataSourceError,
    MatchAssist,
    MatchEvent,
    MatchReport,
    MatchStats,
    NotFoundError,
)

MatchReportHandler = Callable[[str, str], Awaitable[MatchReport]]
WorldIdProvider = Callable[[], str | None]
LastFixtureProvider = Callable[[], Awaitable[str | None]]

DEMO_NOTICE = "Match reports need live mode: start the client with --live."
LOAD_HINT = (
    "Only played matches have a report. Pick a played fixture in Fixtures, "
    "or advance a round, then press Load match."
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


class MatchReportPanel(VerticalScroll):
    """Fixture id input plus a rendered match report.

    ``report`` is ``None`` in demo mode: the controls stay disabled and the
    panel explains that match reports are a live-mode feature.
    """

    def __init__(
        self,
        report: MatchReportHandler | None = None,
        world_id: WorldIdProvider | None = None,
        last_fixture: LastFixtureProvider | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._report_handler = report
        self._world_id = world_id
        self._last_fixture = last_fixture

    def compose(self) -> ComposeResult:
        enabled = self._report_handler is not None
        yield Static("Match report", classes="section-heading")
        with Horizontal(id="match-report-controls"):
            yield Input(
                placeholder="Fixture id",
                id="match-fixture",
                disabled=not enabled,
            )
            yield Button(
                "Load match",
                id="match-load",
                variant="primary",
                disabled=not enabled,
            )
            yield Button(
                "Load last played",
                id="match-last",
                disabled=not enabled or self._last_fixture is None,
            )
        yield Static(
            LOAD_HINT if enabled else DEMO_NOTICE,
            id="match-report-status",
            classes="lobby-status",
        )
        yield Static("", id="match-report-body", classes="match-report")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "match-load":
            worker = self._load()
        elif event.button.id == "match-last":
            worker = self._load_last()
        else:
            return
        self.run_worker(
            worker,
            name="match-report",
            group="match-report",
            exclusive=True,
            exit_on_error=False,
        )

    def load_fixture(self, fixture_id: str) -> None:
        """Load a fixture's report by id (used by the Fixtures tab).

        The app calls this after a played fixture is selected; it fills the
        manual input and runs the same load path as the button.
        """
        fixture = (fixture_id or "").strip()
        if not fixture:
            return
        try:
            self.query_one("#match-fixture", Input).value = fixture
        except NoMatches:
            pass
        self.run_worker(
            self._load_fixture(fixture),
            name="match-report",
            group="match-report",
            exclusive=True,
            exit_on_error=False,
        )

    def show_report(self, report: MatchReport) -> None:
        """Render an already-loaded report (e.g. the ``match.resume`` result).

        Used by Match Day so the final report appears without a second
        ``matches.report`` round-trip.
        """
        try:
            self.query_one("#match-fixture", Input).value = (
                report.fixture_id
            )
        except NoMatches:
            pass
        self._set_status(
            f"Round {report.round} · fixture {report.fixture_id}"
        )
        self._set_body(render_match_report(report))

    async def _load(self) -> None:
        fixture = self.query_one("#match-fixture", Input).value.strip()
        if self._report_handler is None:
            self._set_status(DEMO_NOTICE)
            return
        if not fixture:
            self._set_status("Enter a fixture id (for example f1).")
            return
        await self._load_fixture(fixture)

    async def _load_last(self) -> None:
        """Load the club's most recent played fixture when the input is empty."""
        if self._report_handler is None:
            self._set_status(DEMO_NOTICE)
            return

        fixture = self.query_one("#match-fixture", Input).value.strip()
        if not fixture:
            fixture = await self._resolve_last_fixture()
            if not fixture:
                self._set_status(
                    "No played fixtures yet: advance a round, then try again."
                )
                self._clear_body()
                return
            try:
                self.query_one("#match-fixture", Input).value = fixture
            except NoMatches:
                pass
        await self._load_fixture(fixture)

    async def _resolve_last_fixture(self) -> str:
        if self._last_fixture is None:
            return ""
        try:
            fixture = await self._last_fixture()
        except DataSourceError:
            return ""
        return (fixture or "").strip()

    async def _load_fixture(self, fixture: str) -> None:
        if self._report_handler is None:
            self._set_status(DEMO_NOTICE)
            return

        world_id = self._world_id() if self._world_id is not None else None
        if not world_id:
            self._set_status(
                "Load a live world first: the fixture belongs to it."
            )
            return

        self._set_status(f"Loading match {fixture}…")
        try:
            report = await self._report_handler(world_id, fixture)
        except NotFoundError:
            self._set_status(
                f"Match {fixture} not found in this world."
            )
            self._clear_body()
            return
        except DataSourceError as exc:
            self._set_status(f"Match report unavailable: {exc}")
            self._clear_body()
            return

        self._set_status(
            f"Round {report.round} · fixture "
            f"{report.fixture_id or fixture}"
        )
        self._set_body(render_match_report(report))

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

    def _clear_body(self) -> None:
        self._set_body("")


__all__ = [
    "LOAD_HINT",
    "LastFixtureProvider",
    "MatchReportPanel",
    "render_match_report",
]
