"""Main application and tab layout."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import Any

from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.css.query import NoMatches
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Static,
    TabbedContent,
    TabPane,
)

from .data_source import (
    AdvanceResult,
    ClubBoard,
    DataSource,
    DataSourceError,
    DemoDataSource,
    FixtureList,
    FixtureRow,
    MatchDayResult,
    MatchReport,
    MatchdayResult,
    NotFoundError,
    PlayerSearchResult,
    PlayerSearchRow,
    SeasonBracket,
    SeasonInfo,
    SeasonSummary,
    Squad,
    TableRow,
    Tactics,
    TransferDeal,
    WorldInfo,
)
from .demo_data import WORLD, World
from .history import load_history
from .protocol import request
from .session import (
    AIContractsResult,
    AIMarketResult,
    ContractReleaseResult,
    ContractRenewalResult,
    CreateWorldResult,
    JoinInviteResult,
    OffseasonResult,
    SessionClient,
    SessionError,
    SignResult,
    TrainingResult,
)
from .state import clear_session as clear_saved_session
from .state import load_session as load_saved_session
from .state import save_session as save_saved_session
from .transport import StdioTransport, TransportError, server_command
from .widgets.bracket_view import BracketView
from .widgets.content_panel import ContentPanel
from .widgets.contract_panel import ContractPanel
from .widgets.finances_panel import (
    EMPTY_NOTICE,
    NO_SEASON_NOTICE,
    FinancesPanel,
)
from .widgets.fixtures_panel import NO_CLUB_NOTICE, FixturesPanel
from .widgets.history_panel import HistoryPanel
from .widgets.lobby_pane import DEFAULT_LEASE_TTL, LobbyPane
from .widgets.match_day import MatchDayPanel
from .widgets.match_report import MatchPanel
from .widgets.world_panel import WorldPanel
from .widgets.scout_panel import ScoutPanel
from .widgets.signing_panel import SigningPanel
from .widgets.squad_table import SquadTable
from .widgets.standings_table import StandingsTable
from .widgets.status_bar import StatusBar
from .widgets.tactics_panel import TacticsPanel
from .widgets.transfer_table import TransferTable

TAB_ORDER: tuple[tuple[str, str], ...] = (
    ("world", "World"),
    ("squad", "Squad"),
    ("tactics", "Tactics"),
    ("table", "Table"),
    ("fixtures", "Fixtures"),
    ("history", "History"),
    ("scout", "Scout"),
    ("transfers", "Transfers"),
    ("finances", "Finances"),
    ("inbox", "Inbox"),
    ("match", "Match"),
    ("lobby", "Lobby"),
)

FINANCE_ERROR_LABELS = {
    "invalid_args": "Invalid request",
    "not_found": "Not found",
    "database_unavailable": "Database unavailable",
    "unavailable": "Server unavailable",
}

RESUME_INVALID_CODES = frozenset(
    {
        "unauthorized",
        "invalid_token",
        "invalid",
        "expired",
        "token_expired",
        "session_expired",
    }
)
"""``session.resume`` errors that mean the saved token is dead for good."""


def _finances_error_message(error: DataSourceError) -> str:
    code = error.code or "error"
    label = FINANCE_ERROR_LABELS.get(code, "Finances unavailable")
    return f"{label} [{code}]: {error}"


def _season_summary(world: World) -> str:
    lines = [
        f"{world.matchweeks} matchdays · {world.match_count} matches",
        "",
        f"{'Champion':<12}{world.champion}",
        f"{'League #1':<12}{world.regular_season_leader}",
        "",
        f"Clubs {len(world.clubs)} · Players {world.player_count}",
        f"Goals {world.total_goals} · "
        f"{world.total_goals / world.match_count:.1f} per match",
        "",
        "Top scorers",
    ]
    for rank, scorer in enumerate(world.top_scorers[:6], start=1):
        lines.append(
            f"  {rank}. {scorer.player} ({scorer.club_short})  {scorer.goals}"
        )
    return "\n".join(lines)


def _live_season_summary(
    summary: SeasonSummary,
    season_name: str,
    club_name: str,
    champion: str,
) -> str:
    """Human-readable World tab body for a live ``season.summary``."""
    lines = [
        season_name,
        "",
        f"{'Champion':<12}{champion}",
        f"{'Club':<12}{club_name}",
        "",
        f"Matches {summary.matches_played} · Goals {summary.goals}",
    ]
    counts = summary.counts or {}
    if counts:
        lines.append(
            " · ".join(f"{name} {value}" for name, value in counts.items())
        )
    return "\n".join(lines)


def _live_inbox(
    summary: SeasonSummary,
    season_name: str,
    champion: str,
    transfers: tuple[TransferDeal, ...],
) -> str:
    messages = [
        f"[SEASON] {season_name} complete\n  "
        f"Champion: {champion}. {summary.matches_played} matches, "
        f"{summary.goals} goals.",
    ]
    if transfers:
        latest = transfers[0]
        messages.append(
            f"[TRANSFER] {latest.player} signs for {latest.to_club}\n  "
            f"From {latest.from_club} for ${latest.fee:.1f}M."
        )
    messages.append(
        "[SCOUT] Live data\n  "
        "Read-only view served by the authoritative backend."
    )
    return "\n\n".join(messages)


def _champion_id(champion: dict | None) -> str | None:
    """Accept both ``{id,name}`` and a standings-style champion row."""
    if not champion:
        return None
    value = champion.get("id") or champion.get("club_id")
    return str(value) if value else None


def _champion_name(champion: dict | None) -> str:
    if not champion:
        return "—"
    return str(champion.get("name") or champion.get("club_name") or "—")


BOARD_EXPECTATIONS = {
    "title": "title",
    "top4": "top 4",
    "top8": "top 8",
    "survive": "survive",
}

BOARD_STATUS_STYLES = {
    "met": "bold green",
    "failed": "bold red",
    "pending": "yellow",
}


def _ordinal(value: int) -> str:
    """Render a league position as ``1st``/``2nd``/``12th``."""
    if value <= 0:
        return "—"
    if value % 100 in (11, 12, 13):
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(value % 10, "th")
    return f"{value}{suffix}"


def _board_line(board: ClubBoard | None) -> Text:
    """A compact ``Board: title · target 1st · confidence 60 · pending`` line."""
    objective = board.objective if board is not None else None
    if objective is None:
        return Text("Board: —", style="dim")

    expectation = BOARD_EXPECTATIONS.get(
        objective.expectation, objective.expectation or "—"
    )
    status = objective.status or "—"
    line = Text()
    line.append(
        f"Board: {expectation} · target {_ordinal(objective.target_position)}"
        f" · confidence {objective.confidence} · "
    )
    line.append(status, style=BOARD_STATUS_STYLES.get(status, ""))
    return line


def _played_total(rows: tuple[TableRow, ...]) -> int:
    """Total matches represented by a standings snapshot."""
    return sum(row.played for row in rows)


def _enrich_sign_result(
    result: SignResult, transfers: tuple[TransferDeal, ...]
) -> SignResult:
    """Fill the signing's player/club names from the refreshed market list."""
    transfer = result.transfer
    match = next(
        (
            deal
            for deal in transfers
            if deal.player_id == transfer.player_id
            and deal.to_club_id == transfer.to_club_id
        ),
        None,
    )
    if match is None:
        return result
    return replace(
        result,
        transfer=replace(
            transfer,
            player_name=transfer.player_name or match.player,
            from_club_name=transfer.from_club_name or match.from_club,
            to_club_name=transfer.to_club_name or match.to_club,
        ),
    )


def _event_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _matchday_status(result: MatchdayResult) -> str:
    if result.is_matchday:
        label = f"R{result.round}" if result.round else "matchday"
        return f"Matchday {label} started"
    if result.round:
        return f"Round {result.round} played"
    return "Round played"


def _ai_market_status(result: AIMarketResult) -> str:
    count = result.move_count
    if count == 0:
        return "AI market: no moves"
    return f"{count} AI move{'s' if count != 1 else ''}"


def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def _ai_contracts_status(result: AIContractsResult) -> str:
    if not result.renewals and not result.releases:
        return "AI contracts: no moves"
    return (
        f"AI contracts · {_plural(result.renewal_count, 'renewal')} · "
        f"{_plural(result.release_count, 'release')} · "
        f"{_plural(result.clubs_changed, 'club')}"
    )


def _offseason_status(result: OffseasonResult) -> str:
    next_season = result.next_season
    next_name = (
        (next_season.name or next_season.id) if next_season else "—"
    )
    return (
        f"Offseason complete · champion {result.champion_name} · "
        f"next {next_name}"
    )


def _training_status(result: TrainingResult) -> str:
    parts = [
        f"Training week {result.week}",
        f"{result.improved} improved",
        f"{result.declined} declined",
    ]
    top = result.top_improver
    if top is not None:
        name = top.player_name or top.player_id or "player"
        parts.append(f"Top {name} {top.old_ability}→{top.new_ability}")
    return " · ".join(parts)


def _inbox_body(world: World) -> str:
    return "\n\n".join(
        f"[{message.category}] {message.subject}\n  {message.body}"
        for message in world.inbox
    )


def _squad_heading(name: str, stadium: str = "") -> str:
    return f"Squad · {name}" + (f" · {stadium}" if stadium else "")


def _transfers_heading(count: int) -> str:
    return f"Transfer market · {count} deals · window open"


class OpenGafferApp(App[None]):
    """TUI shell: header, six tabs, status bar and footer."""

    CSS_PATH = "styles.tcss"
    TITLE = "OpenGaffer"
    SUB_TITLE = "Client"
    BINDINGS = [
        ("q", "quit", "Quit"),
        ("p", "ping", "Ping server"),
    ]

    def __init__(
        self,
        server_cmd: str | None = None,
        *,
        auto_connect: bool = True,
        data_source: DataSource | None = None,
        world_id: str | None = None,
        season_id: str | None = None,
        club_id: str | None = None,
        session_client: SessionClient | None = None,
        lease_ttl_seconds: int = DEFAULT_LEASE_TTL,
        lease_renew_interval: float | None = None,
        event_refresh_interval: float = 0.5,
    ) -> None:
        super().__init__()
        self._server_cmd = server_cmd
        self._auto_connect = auto_connect
        self._source: DataSource = data_source or DemoDataSource()
        self._world_id = world_id
        self._season_id = season_id
        self._club_id = club_id
        self._live_world: WorldInfo | None = None
        self._live_season: SeasonInfo | None = None
        self._summary: SeasonSummary | None = None
        self._club_name = ""
        self._squad_club_id = ""
        self._match_day_fixture: FixtureRow | None = None
        self._live_fixture_ids: set[str] = set()
        self._fixtures: FixtureList | None = None
        self._match_live_widget: MatchDayPanel | None = None
        self._match_live_id = ""
        self._match_generation = 0
        self._lease_ttl_seconds = max(1, int(lease_ttl_seconds))
        self._lease_renew_interval = lease_renew_interval
        # Pushed events are coalesced into at most one refresh per interval.
        self._event_refresh_interval = max(0.0, float(event_refresh_interval))
        self._event_worker: Any | None = None
        self._event_flush_task: asyncio.Task[None] | None = None
        self._pending_events: list[dict[str, Any]] = []
        self._event_cursor = 0
        self._event_cursor_world = ""
        self._event_cursor_ready = False
        # Bumped for every history load so a slower, stale response for a
        # previous world/season cannot overwrite the current tab.
        self._history_generation = 0
        self._session_client = session_client or SessionClient(
            server_cmd=server_cmd or getattr(self._source, "server_cmd", None)
        )

    @property
    def is_live(self) -> bool:
        return bool(getattr(self._source, "is_live", False))

    @property
    def session_client(self) -> SessionClient:
        """The in-memory multiplayer client, exposed for tests and bindings."""
        return self._session_client

    def compose(self) -> ComposeResult:
        squad_club = WORLD.club(WORLD.champion)
        lobby = LobbyPane(
            self._session_client,
            create_world=self._create_world if self.is_live else None,
            join_world=self._join_world if self.is_live else None,
            world_id=self._world_id,
            notify=self._sync_action_panels,
            world_selected=(
                self._on_lobby_world_selected if self.is_live else None
            ),
            club_landed=(
                self._switch_to_world_tab if self.is_live else None
            ),
            live=self.is_live,
            persist_session=self.is_live,
            lease_ttl_seconds=self._lease_ttl_seconds,
            renew_interval=self._lease_renew_interval,
            id="lobby-pane",
        )
        world_panel = WorldPanel(
            self._session_client,
            lease=lobby,
            advance=self._advance_round if self.is_live else None,
            ai_market=self._run_ai_market if self.is_live else None,
            ai_contracts=(
                self._run_ai_contracts if self.is_live else None
            ),
            offseason=self._run_offseason if self.is_live else None,
            train=self._train_week if self.is_live else None,
            play_match=self._play_live_fixture if self.is_live else None,
            season_ready=(
                (lambda: self._live_season is not None)
                if self.is_live
                else None
            ),
            world_id=lambda: self._current_world_id(),
            club_id=lambda: self._squad_club_id,
            has_club=self._has_owned_club,
            notify=self._sync_action_panels,
            reload_worlds=self._reload_lobby_worlds,
            live=self.is_live,
            id="world-panel",
        )
        lobby.set_lease_listener(world_panel.set_lease_status)

        yield Header()
        with TabbedContent(initial=TAB_ORDER[0][0], id="tabs"):
            with TabPane("World", id="world"):
                with VerticalScroll(id="world-scroll"):
                    yield world_panel
                    yield Static(
                        "",
                        id="world-board",
                        classes="world-board",
                    )
                    with Horizontal(id="world-layout"):
                        with Vertical(id="world-summary-column"):
                            yield ContentPanel(
                                title=f"Season {WORLD.season}",
                                body=_season_summary(WORLD),
                                id="world-summary",
                            )
                            yield Static(
                                "Server: disconnected  ·  protocol v0",
                                id="world-note",
                                classes="world-note",
                            )
                        yield BracketView(
                            WORLD.bracket,
                            season=WORLD.season,
                            id="liguilla",
                        )
            with TabPane("Squad", id="squad"):
                with Vertical(id="squad-layout"):
                    yield Static(
                        _squad_heading(squad_club.name, squad_club.stadium),
                        classes="section-heading",
                    )
                    yield SquadTable(squad_club, id="squad-table")
                    yield ContractPanel(
                        on_renew=(
                            self._renew_contract if self.is_live else None
                        ),
                        on_release=(
                            self._release_contract if self.is_live else None
                        ),
                        id="contract-panel",
                    )
            with TabPane("Tactics", id="tactics"):
                yield TacticsPanel(
                    loader=self._load_tactics if self.is_live else None,
                    saver=self._save_tactics if self.is_live else None,
                    id="tactics-panel",
                )
            with TabPane("Table", id="table"):
                yield Static(
                    "League table · regular season",
                    classes="section-heading",
                )
                yield StandingsTable(WORLD.standings, id="standings-table")
            with TabPane("Fixtures", id="fixtures"):
                yield FixturesPanel(
                    loader=(
                        self._fixtures_loader if self.is_live else None
                    ),
                    viewer=(
                        self._view_fixture if self.is_live else None
                    ),
                    player=(
                        self._play_fixture if self.is_live else None
                    ),
                    enabled=self.is_live,
                    id="fixtures-panel",
                )
            with TabPane("History", id="history"):
                yield HistoryPanel(enabled=self.is_live, id="history-panel")
            with TabPane("Scout", id="scout"):
                yield ScoutPanel(
                    search=self._search_players if self.is_live else None,
                    use_player=(
                        self._use_scout_player if self.is_live else None
                    ),
                    id="scout-panel",
                )
            with TabPane("Transfers", id="transfers"):
                yield Static(
                    _transfers_heading(len(WORLD.transfers)),
                    classes="section-heading",
                )
                yield SigningPanel(
                    on_sign=self._sign_transfer if self.is_live else None,
                    id="signing-panel",
                )
                yield TransferTable(WORLD.transfers, id="transfer-table")
            with TabPane("Finances", id="finances"):
                yield FinancesPanel(
                    enabled=self.is_live,
                    id="finances-panel",
                )
            with TabPane("Inbox", id="inbox"):
                yield ContentPanel(
                    title="Inbox",
                    body=_inbox_body(WORLD),
                    id="inbox-panel",
                )
            with TabPane("Match", id="match"):
                yield MatchPanel(
                    report=(
                        self._load_match_report if self.is_live else None
                    ),
                    world_id=lambda: self._current_world_id(),
                    live=self.is_live,
                    id="match-panel",
                )
            with TabPane("Lobby", id="lobby"):
                yield lobby
        yield StatusBar(
            "Server: disconnected  ·  protocol v0",
            id="status",
        )
        yield Footer()

    def on_mount(self) -> None:
        self._sync_action_panels()
        if self.is_live:
            self._start_event_consumer()
            self.run_worker(self._boot_live(), name="live", exclusive=True)
        elif self._auto_connect:
            self.action_ping()

    def _start_event_consumer(self) -> None:
        """Subscribe to pushed events from a live data source, if it has any."""
        if not hasattr(self._source, "events"):
            return
        # A plain asyncio task (not a Textual worker) so tests and callers
        # waiting on ``workers.wait_for_complete()`` are not blocked by a
        # stream that intentionally runs for the app's whole lifetime.
        self._event_worker = asyncio.create_task(
            self._consume_events(), name="opengaffer-events"
        )

    async def _boot_live(self) -> None:
        """Resume a saved session first, then populate the live tabs."""
        await self._restore_session()
        await self._load_live()

    async def _restore_session(self) -> None:
        """Try ``session.resume`` with the token persisted on the last run.

        Only live mode reads the state file. A dead token (unauthorized /
        invalid / expired) is deleted so the next start shows the login form;
        a transport failure leaves the file alone for a later attempt.
        """
        if not self.is_live:
            return

        saved = load_saved_session()
        if saved is None:
            return

        try:
            session = await self._session_client.resume_session(saved.token)
        except SessionError as exc:
            if exc.code in RESUME_INVALID_CODES:
                try:
                    save_saved_session(
                        "",
                        saved.display_name,
                        world_id=saved.world_id,
                        club_id=saved.club_id,
                    )
                except OSError:
                    clear_saved_session()
            return
        except Exception:
            # A broken/unreachable server must not delete a valid token.
            return

        try:
            save_saved_session(
                session.token or saved.token,
                session.account.display_name or saved.display_name,
                world_id=saved.world_id,
                club_id=saved.club_id,
            )
        except OSError:
            # Persisting is best effort; the session is already in memory.
            pass
        try:
            lobby = self.query_one("#lobby-pane", LobbyPane)
        except NoMatches:
            return
        lobby.show_resumed(session)
        await lobby.reload_after_resume()

    async def on_unmount(self) -> None:
        await self._stop_event_consumer()
        await self._source.close()
        await self._session_client.close()

    async def _stop_event_consumer(self) -> None:
        """Cancel the event reader and any pending coalesced refresh."""
        worker = self._event_worker
        self._event_worker = None
        if worker is not None:
            worker.cancel()
            try:
                await worker
            except (asyncio.CancelledError, Exception):
                pass

        flush = self._event_flush_task
        self._event_flush_task = None
        if flush is not None and not flush.done():
            flush.cancel()
            try:
                await flush
            except (asyncio.CancelledError, Exception):
                pass
        self._pending_events = []

    def action_ping(self) -> None:
        self.run_worker(self._ping_server(), name="ping", exclusive=True)

    async def _ping_server(self) -> None:
        status = self.query_one(StatusBar)
        status.set_status("Server: checking…")
        self._set_world("Server: checking…")

        transport = StdioTransport(command=server_command(self._server_cmd))
        try:
            await transport.start()
            response = await transport.send(request("system.ping"))
        except (OSError, TransportError) as exc:
            status.set_status(f"Server: disconnected  ·  {exc}")
            self._set_world("Could not reach the server.")
            return
        finally:
            await transport.close()

        body = response.get("body", {})
        if body.get("ok") is True:
            status.set_status("Server: connected  ·  protocol v0")
            self._set_world("Server: connected  ·  pong received")
        else:
            error = body.get("error", {})
            code = error.get("code", "unknown")
            message = error.get("message", "unknown error")
            status.set_status(f"Server: error  ·  {code}")
            self._set_world(f"Server error: {message}")

    async def _load_live(self) -> None:
        """Load the first world/season and populate every data tab."""
        status = self.query_one(StatusBar)
        status.set_status("Server: loading live data…")
        self._set_world("Server: loading live data…")

        try:
            world, season = await select_live_world(
                self._source,
                await self._source.worlds(),
                self._world_id,
                self._season_id,
            )
            world, season = await self._load_world_views(
                world.id, season.id
            )
        except DataSourceError as exc:
            status.set_status(f"Server: live error  ·  {exc}")
            self._set_world(f"Live load failed: {exc}")
            try:
                self.query_one(HistoryPanel).show_error(
                    f"History unavailable: {exc}"
                )
            except NoMatches:
                pass
            return

        status.set_status(
            f"Server: live  ·  {world.name}  ·  {season.name}"
        )

    async def _load_world_views(
        self,
        world_id: str,
        season_id: str | None = None,
    ) -> tuple[WorldInfo, SeasonInfo]:
        """Fetch and render every data tab for one world/season."""
        source = self._source
        world = _select(await source.worlds(), world_id, "world")
        season = _select(
            await source.seasons(world.id), season_id, "season"
        )
        summary = await source.summary(world.id, season.id)
        table = await source.table(world.id, season.id)
        club_id = await self._resolve_club_id(world.id, summary, table)
        board = await self._load_board(world.id, club_id, season.id)
        squad = await source.squad(world.id, club_id)
        transfers = await source.transfers(world.id, season.id)
        bracket, bracket_note = await self._load_bracket(
            world.id, season.id
        )

        self._world_id = world.id
        self._season_id = season.id
        await self._apply_live(
            world,
            season,
            summary,
            table,
            squad,
            transfers,
            bracket,
            bracket_note,
            board=board,
        )
        await self._refresh_history(world.id, current_season_id=season.id)
        await self._sync_event_cursor(world.id)
        return world, season

    async def _load_bracket(
        self, world_id: str, season_id: str
    ) -> tuple[SeasonBracket | None, str]:
        """Fetch ``liguilla.bracket``; degrade to a notice instead of failing."""
        try:
            return await self._source.bracket(world_id, season_id), ""
        except NotFoundError:
            return None, (
                "The server has no Liguilla bracket for this season yet."
            )
        except DataSourceError as exc:
            return None, f"Liguilla bracket unavailable: {exc}"

    async def _load_board(
        self, world_id: str, club_id: str, season_id: str | None
    ) -> ClubBoard | None:
        """Fetch ``clubs.board``; a failure degrades to an empty board line."""
        if not club_id:
            return None
        try:
            return await self._source.clubs_board(
                world_id, club_id, season_id
            )
        except DataSourceError:
            return None

    # ── pushed events ──────────────────────────────────────────────────

    def _current_world_id(self) -> str:
        if self._live_world is not None:
            return self._live_world.id
        return self._world_id or ""

    async def _consume_events(self) -> None:
        """Read pushed events from the live source until cancelled."""
        events = getattr(self._source, "events", None)
        if events is None:
            return

        try:
            async for envelope in events():
                if not isinstance(envelope, dict):
                    continue
                body = envelope.get("body")
                if isinstance(body, dict) and self._accept_event(body):
                    self._queue_event(body)
        except asyncio.CancelledError:
            raise
        except Exception:
            # A broken/old server must never take the app down.
            return

    def _accept_event(self, body: dict[str, Any]) -> bool:
        name = body.get("name")
        if not isinstance(name, str) or not name:
            return False
        world_id = body.get("world_id")
        current = self._current_world_id()
        if current and isinstance(world_id, str) and world_id:
            return world_id == current
        return True

    def _queue_event(self, body: dict[str, Any]) -> None:
        """Remember the event and schedule one coalesced refresh."""
        world_id = str(body.get("world_id") or "")
        seq = _event_int(body.get("seq"))
        if world_id:
            if self._event_cursor_world and self._event_cursor_world != world_id:
                self._event_cursor = 0
            self._event_cursor_world = world_id
            self._event_cursor = max(self._event_cursor, seq)
            self._event_cursor_ready = True
        elif seq:
            self._event_cursor = max(self._event_cursor, seq)

        self._pending_events.append(body)
        if self._event_flush_task is None or self._event_flush_task.done():
            self._event_flush_task = asyncio.create_task(self._flush_events())

    async def _flush_events(self) -> None:
        """Refresh at most once per interval, no matter how many events land."""
        try:
            while True:
                if not self._pending_events:
                    return
                if self._event_refresh_interval > 0:
                    await asyncio.sleep(self._event_refresh_interval)
                batch = self._pending_events
                self._pending_events = []
                if batch:
                    await self._dispatch_events(batch)
        except asyncio.CancelledError:
            raise
        finally:
            self._event_flush_task = None

    async def _dispatch_events(self, batch: list[dict[str, Any]]) -> None:
        current = self._current_world_id()
        if current:
            batch = [
                body
                for body in batch
                if not body.get("world_id")
                or str(body.get("world_id")) == current
            ]
        if not batch:
            return

        names = {str(body.get("name") or "") for body in batch}
        season_event = bool(names & {"season.closed", "season.created"})
        round_body = next(
            (body for body in batch if body.get("name") == "round.played"),
            None,
        )
        squad_event = bool(
            names
            & {
                "transfer.signed",
                "contract.renewed",
                "contract.released",
                "training.applied",
                "ai.market_ran",
                "ai.contracts_ran",
            }
        )
        lobby_event = bool(
            names & {"club.claimed", "host.acquired", "host.released"}
        )
        match_bodies = [
            body
            for body in batch
            if body.get("name") in (
                "match.started",
                "match.updated",
                "match.finished",
            )
        ]
        matchday_finished = [
            body
            for body in batch
            if body.get("name") == "matchday.finished"
        ]
        matchday_started = [
            body
            for body in batch
            if body.get("name") == "matchday.started"
        ]

        if match_bodies:
            await self._handle_match_events(match_bodies)

        if season_event:
            await self._refresh_after_season_event()
        elif matchday_finished:
            await self._refresh_after_matchday_finished(matchday_finished)
        elif round_body is not None:
            await self._refresh_after_pushed_round(round_body)
        elif matchday_started:
            await self._refresh_after_matchday_started_event()
        elif squad_event:
            await self._refresh_squad_and_finances()

        if lobby_event:
            await self._refresh_lobby(batch)

    # ── match day pushed events ────────────────────────────────────────

    def _match_day_panel(self) -> MatchDayPanel | None:
        return self._match_live_widget

    async def _handle_match_events(
        self, batch: list[dict[str, Any]]
    ) -> None:
        """React to live match events for the inline Match Day panel."""
        panel = self._match_day_panel()
        open_fixture = panel.fixture_id if panel is not None else ""
        matching: list[dict[str, Any]] = []
        other_finished = False
        matchday_finished = False
        for body in batch:
            data = body.get("data")
            data = data if isinstance(data, dict) else {}
            fixture_id = str(data.get("fixture_id") or "")
            if data.get("matchday_finished"):
                matchday_finished = True
            if (
                panel is not None
                and open_fixture
                and fixture_id == open_fixture
            ):
                matching.append(body)
            elif body.get("name") == "match.finished":
                other_finished = True

        if matching and panel is not None:
            finished = any(
                body.get("name") == "match.finished"
                or (
                    isinstance(body.get("data"), dict)
                    and body["data"].get("status") == "finished"
                )
                for body in matching
            )
            await panel.resync_from_server(finish_hint=finished)
        elif other_finished and panel is None:
            await self._refresh_fixtures()

        if matchday_finished and panel is None:
            await self._refresh_after_match_day()

    async def _refresh_after_matchday_finished(
        self, batch: list[dict[str, Any]]
    ) -> None:
        """Reload every view after the shared matchday completed."""
        self._live_fixture_ids.clear()
        panel = self._fixtures_panel()
        if panel is not None:
            panel.set_live_fixtures(self._live_fixture_ids)
        round_no = 0
        for body in batch:
            data = body.get("data")
            if isinstance(data, dict):
                round_no = _event_int(data.get("round")) or round_no
        await self._refresh_after_match_day()
        status = (
            f"Matchday round {round_no} finished"
            if round_no
            else "Matchday finished"
        )
        try:
            self.query_one(StatusBar).set_status(status)
        except NoMatches:
            pass

    async def _refresh_after_matchday_started_event(self) -> None:
        """Reload fixtures when a matchday starts elsewhere."""
        await self._refresh_fixtures()
        try:
            self.query_one(StatusBar).set_status("Matchday started")
        except NoMatches:
            pass

    async def _refresh_after_pushed_round(
        self, body: dict[str, Any]
    ) -> None:
        """Reload the reads a ``round.played`` event can invalidate."""
        world = self._live_world
        season = self._live_season
        if world is None or season is None:
            return

        table = await self._safe_table(world.id, season.id)
        if table is not None:
            self.query_one(StandingsTable).update_rows(table)

        await self._refresh_summary_view(world.id, season.id, season.name)
        await self._refresh_squad_view(world.id, self._squad_club_id)
        await self._refresh_finances(world.id, season.id, self._season_name(season))
        await self._refresh_history(world.id, current_season_id=season.id)
        await self._refresh_fixtures(
            world.id, season.id, self._season_name(season)
        )

        round_no = _event_int(
            body.get("data", {}).get("round")
            if isinstance(body.get("data"), dict)
            else None
        )
        status = (
            f"Round {round_no} played elsewhere"
            if round_no
            else "Round played elsewhere"
        )
        self.query_one(StatusBar).set_status(status)

    async def _refresh_squad_and_finances(self) -> None:
        world = self._live_world
        season = self._live_season
        if world is None or season is None:
            return
        await self._refresh_after_contracts(world, season)

    async def _refresh_after_season_event(self) -> None:
        """Reload worlds, seasons, every current view and the history tab."""
        source = self._source
        try:
            worlds = await source.worlds()
        except DataSourceError:
            return

        current_id = self._current_world_id()
        world = next(
            (candidate for candidate in worlds if candidate.id == current_id),
            None,
        )
        if world is None:
            return

        try:
            seasons = await source.seasons(world.id)
        except DataSourceError:
            return

        season = next(
            (candidate for candidate in seasons if candidate.id == self._season_id),
            None,
        )
        if season is None:
            season = seasons[-1] if seasons else None
        if season is None:
            return

        try:
            await self._load_world_views(world.id, season.id)
        except DataSourceError:
            return

    async def _refresh_lobby(self, batch: list[dict[str, Any]]) -> None:
        try:
            lobby = self.query_one("#lobby-pane", LobbyPane)
        except NoMatches:
            return
        try:
            await lobby.refresh_after_event(batch)
        except Exception:
            return

    async def _sync_event_cursor(self, world_id: str) -> None:
        """Learn ``latest_seq`` (and replay missed events after a reconnect)."""
        reader = getattr(self._source, "world_events", None)
        if reader is None or not world_id:
            return

        first_sync = (
            not self._event_cursor_ready
            or self._event_cursor_world != world_id
        )
        after_seq = 0 if first_sync else self._event_cursor
        try:
            result = await reader(world_id, after_seq=after_seq)
        except DataSourceError:
            return
        except Exception:
            return

        latest = int(getattr(result, "latest_seq", 0) or 0)
        self._event_cursor_world = world_id
        self._event_cursor = max(latest, after_seq)
        self._event_cursor_ready = True
        if first_sync:
            return

        replay = [
            {
                "name": event.name,
                "seq": event.seq,
                "world_id": event.world_id or world_id,
                "data": event.data,
            }
            for event in getattr(result, "events", ())
        ]
        if replay:
            await self._dispatch_events(replay)

    def _season_name(self, season: SeasonInfo) -> str:
        summary = self._summary
        if summary is not None:
            return (summary.season or {}).get("name") or season.name
        return season.name

    async def _safe_table(
        self, world_id: str, season_id: str
    ) -> tuple[TableRow, ...] | None:
        try:
            return await self._source.table(world_id, season_id)
        except DataSourceError:
            return None

    async def _refresh_summary_view(
        self, world_id: str, season_id: str, season_name: str = ""
    ) -> None:
        try:
            summary = await self._source.summary(world_id, season_id)
        except DataSourceError:
            return
        self._summary = summary
        name = (summary.season or {}).get("name") or season_name
        champion = _champion_name(summary.champion)
        self.query_one("#world-summary", ContentPanel).show(
            f"Season {name}",
            _live_season_summary(summary, name, self._club_name, champion),
        )
        self._sync_world_manager(name)

    async def _refresh_squad_view(
        self, world_id: str, club_id: str
    ) -> None:
        if not club_id:
            return
        try:
            squad = await self._source.squad(world_id, club_id)
        except DataSourceError:
            return
        self._club_name = squad.name
        self._squad_club_id = squad.id or club_id
        self.query_one("#squad", TabPane).query_one(
            ".section-heading", Static
        ).update(_squad_heading(squad.name, squad.stadium))
        self.query_one(SquadTable).update_rows(squad.players)
        self._sync_contract_panel()
        self._sync_world_manager()

    # ── season history ─────────────────────────────────────────────────

    def _on_lobby_world_selected(self, world_id: str | None) -> None:
        """Reload the live views and History for the lobby's world."""
        if not self.is_live or not world_id:
            return
        if self._live_world is not None and self._live_world.id != world_id:
            try:
                self.query_one("#world-panel", WorldPanel).on_world_changed()
            except NoMatches:
                pass
        self.run_worker(
            self._refresh_history(world_id),
            name="history",
            group="history",
        )
        self.run_worker(
            self._load_lobby_world(world_id),
            name="lobby-world",
            group="world-select",
            exclusive=True,
            exit_on_error=False,
        )

    async def _load_lobby_world(self, world_id: str) -> None:
        """Load all live tabs for the world/club the lobby selected."""
        owned: set[str] = set()
        try:
            lobby = self.query_one("#lobby-pane", LobbyPane)
        except NoMatches:
            lobby = None
        if lobby is not None:
            owned = lobby.owned_club_ids
        if (
            self._live_world is not None
            and self._live_world.id == world_id
            and self._live_season is not None
            and (not owned or self._squad_club_id in owned)
        ):
            return
        try:
            await self._load_world_views(world_id, None)
        except (DataSourceError, SessionError):
            return
        status = self.query_one(StatusBar)
        world = self._live_world
        season = self._live_season
        if world is not None:
            label = world.name
            if season is not None:
                label += f"  ·  {season.name}"
            status.set_status(f"Server: live  ·  {label}")
            self._set_world(f"Server: live  ·  {world.name}")

    def _on_history_world_selected(self, world_id: str | None) -> None:
        """Backwards-compatible alias for the lobby world callback."""
        self._on_lobby_world_selected(world_id)

    async def _refresh_history(
        self,
        world_id: str | None = None,
        *,
        current_season_id: str | None = None,
    ) -> None:
        """Load ``season.list`` + every ``season.summary`` into the History tab.

        A failure only updates this tab, so the rest of the live load keeps
        working. Loads are generation-tagged: when the world changes mid-load
        the older response is dropped instead of overwriting the new one.
        """
        try:
            panel = self.query_one(HistoryPanel)
        except NoMatches:
            return

        if not self.is_live:
            panel.show_disabled()
            return

        if not world_id:
            if self._live_world is not None:
                world_id = self._live_world.id
            else:
                world_id = self._world_id
        if not world_id:
            panel.show_empty()
            return

        if (
            current_season_id is None
            and self._live_world is not None
            and world_id == self._live_world.id
        ):
            current_season_id = self._season_id

        self._history_generation += 1
        generation = self._history_generation
        panel.show_loading()

        try:
            history = await load_history(
                self._source,
                world_id,
                current_season_id=current_season_id,
            )
        except DataSourceError as exc:
            if generation == self._history_generation:
                panel.show_error(f"History unavailable: {exc}")
            return

        if generation != self._history_generation:
            return
        panel.show_history(history)

    async def _resolve_club_id(
        self,
        world_id: str,
        summary: SeasonSummary,
        table: tuple[TableRow, ...],
    ) -> str:
        """Pick the club whose squad/tactics/finances the tabs show.

        A club the current session owns wins over the champion or the league
        leader, so a fresh world with no results and a claimed seat still
        resolves to a squad instead of failing.
        """
        if self._club_id:
            return self._club_id
        try:
            owned = self.query_one("#lobby-pane", LobbyPane).owned_club_ids
        except NoMatches:
            owned = set()
        if owned:
            return sorted(owned)[0]
        champion_id = _champion_id(summary.champion)
        if champion_id:
            return champion_id
        if table:
            return table[0].club_id
        try:
            seats = await self._session_client.seats(world_id)
        except Exception:
            seats = []
        claimed = sorted(
            {seat.club_id for seat in seats if seat.manager_session_id}
        )
        if claimed:
            return claimed[0]
        available = sorted({seat.club_id for seat in seats})
        if available:
            return available[0]
        raise DataSourceError("server returned no clubs for this season")

    async def _apply_live(
        self,
        world: WorldInfo,
        season: SeasonInfo,
        summary: SeasonSummary,
        table: tuple[TableRow, ...],
        squad: Squad,
        transfers: tuple[TransferDeal, ...],
        bracket: SeasonBracket | None = None,
        bracket_note: str = "",
        board: ClubBoard | None = None,
    ) -> None:
        champion = _champion_name(summary.champion)
        season_name = (summary.season or {}).get("name") or season.name
        previous_world = (
            self._live_world.id if self._live_world is not None else None
        )
        previous_club = self._squad_club_id
        new_club = squad.id or self._club_id or ""
        if previous_world != world.id or previous_club != new_club:
            await self._reset_match_state()

        self._live_world = world
        self._live_season = season
        self._summary = summary
        self._club_name = squad.name
        self._squad_club_id = new_club

        self.query_one("#world-summary", ContentPanel).show(
            f"Season {season_name}",
            _live_season_summary(summary, season_name, squad.name, champion),
        )
        self._sync_world_manager(season_name)
        self._set_board(board)
        self._set_world(f"Server: live  ·  {world.name}")

        bracket_view = self.query_one(BracketView)
        if bracket is None or bracket.is_empty:
            await bracket_view.show_notice(
                bracket_note
                or "The server has no Liguilla bracket for this season yet."
            )
        else:
            await bracket_view.show_live(bracket, season_name)

        self.query_one("#squad", TabPane).query_one(
            ".section-heading", Static
        ).update(_squad_heading(squad.name, squad.stadium))
        self.query_one(SquadTable).update_rows(squad.players)
        self._sync_contract_panel()
        await self._refresh_tactics(world.id, squad)

        self.query_one(StandingsTable).update_rows(table)

        self.query_one("#transfers", TabPane).query_one(
            ".section-heading", Static
        ).update(_transfers_heading(len(transfers)))
        self.query_one(TransferTable).update_rows(transfers)

        await self._refresh_finances(world.id, season.id, season_name)
        await self._refresh_fixtures(world.id, season.id, season_name)

        self.query_one("#inbox-panel", ContentPanel).show(
            "Inbox",
            _live_inbox(summary, season_name, champion, transfers),
        )
        self._sync_action_panels()
        self._sync_lobby_controls()

    def _set_world(self, note: str) -> None:
        """Update the World tab's connection note without touching its data."""
        try:
            self.query_one("#world-note", Static).update(note)
        except NoMatches:
            pass

    def _set_board(self, board: ClubBoard | None) -> None:
        """Update the World tab's compact board-objective line."""
        try:
            self.query_one("#world-board", Static).update(_board_line(board))
        except NoMatches:
            pass

    def _sync_lobby_controls(self) -> None:
        """Recompute the lobby and World controls after live data lands."""
        try:
            self.query_one("#lobby-pane", LobbyPane).sync_controls()
        except NoMatches:
            pass
        self._sync_world_controls()

    def _sync_world_controls(self) -> None:
        self._sync_world_manager()
        try:
            self.query_one("#world-panel", WorldPanel).sync_controls()
        except NoMatches:
            pass

    def _has_owned_club(self) -> bool:
        try:
            return bool(
                self.query_one("#lobby-pane", LobbyPane).owned_club_ids
            )
        except NoMatches:
            return False

    def _sync_world_manager(self, season_name: str = "") -> None:
        try:
            panel = self.query_one("#world-panel", WorldPanel)
        except NoMatches:
            return
        name = season_name
        if not name and self._live_season is not None:
            name = self._season_name(self._live_season)
        club_name = self._club_name
        if not club_name:
            try:
                club_name = self.query_one(
                    "#lobby-pane", LobbyPane
                ).owned_club_name()
            except NoMatches:
                club_name = ""
        panel.set_club(
            club_name,
            name,
            owned=self._has_owned_club(),
        )

    def _switch_to_world_tab(self) -> None:
        """Move focus into the World pane and activate it."""
        try:
            self.query_one("#world-tools-toggle", Button).focus()
        except NoMatches:
            pass
        try:
            self.query_one(TabbedContent).active = "world"
        except NoMatches:
            pass

    def _switch_to_match_tab(self) -> None:
        """Move focus into the Match pane and activate it."""
        try:
            self.query_one("#match-panel", MatchPanel).focus_report()
        except NoMatches:
            pass
        try:
            self.query_one(TabbedContent).active = "match"
        except NoMatches:
            pass

    async def _reload_lobby_worlds(self) -> None:
        try:
            lobby = self.query_one("#lobby-pane", LobbyPane)
        except NoMatches:
            return
        await lobby._load_worlds(auto_lease=False)

    # ── club finances ──────────────────────────────────────────────────

    async def _refresh_finances(
        self,
        world_id: str,
        season_id: str | None,
        season_name: str = "",
    ) -> None:
        """Load ``clubs.finances`` for the club the Squad/Tactics tabs use.

        Read-only and token-free; a failure only updates the Finances panel so
        every other tab keeps working.
        """
        try:
            panel = self.query_one(FinancesPanel)
        except NoMatches:
            return

        if not self.is_live:
            panel.show_disabled()
            return
        if not self._squad_club_id:
            panel.show_empty(EMPTY_NOTICE)
            return
        if not season_id:
            panel.show_empty(NO_SEASON_NOTICE)
            return

        try:
            finances = await self._source.clubs_finances(
                world_id, self._squad_club_id, season_id
            )
        except NotFoundError:
            panel.show_error(
                "Not found [not_found]: the club or season has no finances."
            )
            return
        except DataSourceError as exc:
            panel.show_error(_finances_error_message(exc))
            return

        panel.show_finances(
            finances,
            club_name=self._club_name,
            season_name=season_name,
        )

    # ── season fixtures ────────────────────────────────────────────────

    async def _load_fixtures(
        self,
        world_id: str,
        season_id: str | None,
        club_id: str,
    ) -> FixtureList:
        """Read fixtures.list and mark fixtures started by ``world.matchday``."""
        fixtures = await self._source.fixtures_list(
            world_id, season_id, club_id
        )
        if self._live_fixture_ids:
            rows = tuple(
                replace(row, live=True)
                if row.fixture_id in self._live_fixture_ids
                and not row.is_played
                else row
                for row in fixtures.fixtures
            )
            if rows != fixtures.fixtures:
                fixtures = replace(fixtures, fixtures=rows)
        return fixtures

    async def _refresh_fixtures(
        self,
        world_id: str | None = None,
        season_id: str | None = None,
        season_name: str = "",
    ) -> None:
        """Load the selected club's calendar for the Fixtures tab.

        Read-only and token-free; a failure only updates this tab so the rest
        of the live load keeps working. Also called after ``round.played`` and
        after the offseason rolls into a new season.
        """
        try:
            panel = self.query_one("#fixtures-panel", FixturesPanel)
        except NoMatches:
            return

        if not self.is_live:
            panel.show_disabled()
            return

        world_id = world_id or (
            self._live_world.id if self._live_world is not None else self._world_id
        )
        season_id = season_id or self._season_id
        if not world_id:
            panel.show_empty("Load a live world first.")
            return
        if not self._squad_club_id:
            panel.show_empty(NO_CLUB_NOTICE)
            return

        try:
            fixtures = await self._load_fixtures(
                world_id, season_id, self._squad_club_id
            )
        except NotFoundError:
            panel.show_error(
                "Not found [not_found]: the world, season or club has no "
                "fixtures."
            )
            self._fixtures = None
            await self._sync_match_panel(None)
            return
        except DataSourceError as exc:
            panel.show_error(f"Fixtures unavailable: {exc}")
            self._fixtures = None
            await self._sync_match_panel(None)
            return

        panel.show_fixtures(
            fixtures,
            club_id=self._squad_club_id,
            club_name=self._club_name,
            season_name=season_name,
        )
        self._fixtures = fixtures
        row_live = {
            row.fixture_id
            for row in fixtures.fixtures
            if row.live and not row.is_played
        }
        if row_live or not self._live_fixture_ids:
            self._live_fixture_ids = row_live
        panel.set_live_fixtures(self._live_fixture_ids)
        self._sync_world_manager(season_name)
        try:
            world_panel = self.query_one("#world-panel", WorldPanel)
        except NoMatches:
            world_panel = None
        if world_panel is not None:
            world_panel.set_fixtures(fixtures, self._squad_club_id)
        await self._sync_match_panel(fixtures)

    async def _fixtures_loader(self) -> FixtureList:
        """Manual refresh hook for the Fixtures tab's Refresh button."""
        if not self.is_live:
            raise DataSourceError("fixtures need live mode")
        world = self._live_world
        if world is None:
            raise DataSourceError("load a live world first")
        if not self._squad_club_id:
            raise DataSourceError(NO_CLUB_NOTICE)
        season_id = self._season_id if self._live_season is not None else None
        return await self._load_fixtures(
            world.id, season_id, self._squad_club_id
        )

    def _view_fixture(self, fixture_id: str) -> None:
        """Select a played fixture's report in the Match tab and switch to it."""
        try:
            panel = self.query_one("#match-panel", MatchPanel)
        except NoMatches:
            return
        panel.select_fixture(fixture_id)
        panel.focus_report()
        try:
            self.query_one(TabbedContent).active = "match"
        except NoMatches:
            pass
        self.query_one(StatusBar).set_status(
            f"Match · {self._fixture_label(fixture_id)}"
        )

    def _fixture_label(self, fixture_id: str) -> str:
        rows = self._fixtures.fixtures if self._fixtures is not None else ()
        row = next(
            (item for item in rows if item.fixture_id == fixture_id), None
        )
        if row is None:
            return "report"
        opponent, _venue = row.opponent(self._squad_club_id)
        return f"Round {row.round} · vs {opponent}"

    # ── match day ──────────────────────────────────────────────────────

    async def _reset_match_state(self) -> None:
        """Drop the live panel and loaded report when world/club changes."""
        self._match_generation += 1
        self._match_live_widget = None
        self._match_live_id = ""
        self._match_day_fixture = None
        self._fixtures = None
        try:
            panel = self.query_one("#match-panel", MatchPanel)
        except NoMatches:
            return
        await panel.clear_live()
        panel.clear_report()

    async def _sync_match_panel(self, fixtures: FixtureList | None) -> None:
        """Pick live mode, latest played report or the empty state."""
        try:
            panel = self.query_one("#match-panel", MatchPanel)
        except NoMatches:
            return
        if not self.is_live:
            panel.show_demo()
            return
        if self._match_live_widget is not None:
            panel.show_live_mode()
            return
        club_id = self._squad_club_id
        if fixtures is None or not club_id:
            panel.show_empty_mode(
                "No matches yet. Start the matchday from World."
            )
            return
        rows = tuple(fixtures.fixtures)
        live_row = next(
            (
                row
                for row in rows
                if row.live
                and not row.is_played
                and club_id in (row.home_club_id, row.away_club_id)
            ),
            None,
        )
        if live_row is not None:
            panel.show_live_mode()
            await self._open_live_match(
                live_row.fixture_id, allow_start=False, row=live_row
            )
            return
        played = tuple(
            sorted(
                (
                    row
                    for row in rows
                    if row.is_played
                    and club_id in (row.home_club_id, row.away_club_id)
                ),
                key=lambda row: (row.round, row.leg),
                reverse=True,
            )
        )
        current_id = panel.current_fixture_id()
        current_report = panel.current_report()
        if (
            current_id
            and current_report is not None
            and all(row.fixture_id != current_id for row in played)
        ):
            # The server has not marked the just-finished fixture as played
            # yet: keep its report visible instead of overwriting it.
            panel.show_report_mode()
            panel.set_played_fixtures(played, club_id, selected_id="")
            return
        if not played:
            panel.clear_report()
            panel.show_empty_mode(
                "No matches yet. Start the matchday from World."
            )
            return
        desired = (
            current_id
            if current_id
            and any(row.fixture_id == current_id for row in played)
            else played[0].fixture_id
        )
        panel.show_report_mode()
        panel.set_played_fixtures(played, club_id, selected_id=desired)
        if desired == current_id and current_report is not None:
            return
        await panel.report_panel().load_report(desired)

    async def _open_live_match(
        self,
        fixture_id: str,
        *,
        allow_start: bool,
        row: FixtureRow | None = None,
    ) -> bool:
        """Mount the inline live Match Day panel for a fixture."""
        if not self.is_live:
            return False
        if self._match_live_id == fixture_id:
            if self._match_live_widget is not None:
                try:
                    self.query_one("#match-panel", MatchPanel).show_live_mode()
                except NoMatches:
                    pass
                return True
        if self._match_live_widget is not None:
            # Replace a live panel that belongs to another fixture.
            old = self._match_live_widget
            self._match_live_widget = None
            try:
                await self.query_one("#match-panel", MatchPanel).clear_live()
            except NoMatches:
                pass
            self._match_live_id = ""
            old._finished = True
        world = self._live_world
        if world is None:
            self._set_fixtures_status(
                "Load a live world before playing a match.", "yellow"
            )
            return False
        if not self._session_client.is_authenticated:
            self._set_fixtures_status(
                "Log in from the Lobby to play matches.", "yellow"
            )
            try:
                self.query_one("#match-panel", MatchPanel).show_empty_mode(
                    "Log in from the Lobby to play matches."
                )
            except NoMatches:
                pass
            return False
        if row is None:
            rows = (
                self._fixtures.fixtures
                if self._fixtures is not None
                else ()
            )
            row = next(
                (item for item in rows if item.fixture_id == fixture_id),
                None,
            )
        if row is None:
            fixtures_panel = self._fixtures_panel()
            if fixtures_panel is not None:
                row = fixtures_panel.row_by_id(fixture_id)
        self._match_day_fixture = row
        generation = self._match_generation
        self._match_live_id = fixture_id
        self._set_fixtures_status("Opening Match Day…")
        state: MatchDayResult | None = None
        try:
            state = await self._session_client.match_state(
                world.id, fixture_id
            )
        except DataSourceError:
            state = None

        if generation != self._match_generation:
            return False
        if state is not None and state.is_finished:
            self._match_live_id = ""
            self._on_match_day_closed(state)
            return False

        if state is None or not state.is_in_play:
            if state is not None and state.is_scheduled and not allow_start:
                self._match_live_id = ""
                try:
                    self.query_one("#match-panel", MatchPanel).show_empty_mode(
                        "Match has not started yet. Start the matchday from "
                        "World."
                    )
                except NoMatches:
                    pass
                return False
            if state is None and not allow_start:
                self._match_live_id = ""
                try:
                    self.query_one("#match-panel", MatchPanel).show_empty_mode(
                        "Match Day unavailable."
                    )
                except NoMatches:
                    pass
                return False
            try:
                started = await self._session_client.start_match(
                    world.id, fixture_id
                )
            except DataSourceError as exc:
                self._match_live_id = ""
                self._set_fixtures_status(
                    f"Match Day unavailable: {exc}", "red"
                )
                try:
                    self.query_one("#match-panel", MatchPanel).show_empty_mode(
                        f"Match Day unavailable: {exc}"
                    )
                except NoMatches:
                    pass
                return False
            state = MatchDayResult(
                world_id=started.world_id,
                fixture_id=started.fixture_id,
                status=started.status,
                minute=started.minute,
                home_club_id=started.home_club_id,
                home_club_name=started.home_club_name,
                away_club_id=started.away_club_id,
                away_club_name=started.away_club_name,
                home_goals=started.home_goals,
                away_goals=started.away_goals,
                events=started.events,
                home_lineup=started.home_lineup,
                away_lineup=started.away_lineup,
                bench=started.bench,
                subs_left=started.subs_left,
                booked=started.booked,
                injured=started.injured,
                formation=started.formation,
                mentality=started.mentality,
                pitch=started.pitch,
                controlled_side=started.controlled_side,
                controlled_club_id=started.controlled_club_id,
                home_formation=started.home_formation,
                away_formation=started.away_formation,
                home_mentality=started.home_mentality,
                away_mentality=started.away_mentality,
                subs_used=started.subs_used,
            )

        if generation != self._match_generation:
            return False
        widget = MatchDayPanel(
            state,
            club_id=self._squad_club_id or self._club_id or "",
            resume=lambda substitutions, mentality, formation, minutes, **kwargs: (
                self._resume_match_from_screen(
                    world.id,
                    fixture_id,
                    substitutions,
                    mentality,
                    formation,
                    minutes,
                    **kwargs,
                )
            ),
            resync=lambda: self._match_state_from_screen(
                world.id, fixture_id
            ),
            on_finished=self._on_live_finished,
            on_state=self._on_live_state,
        )
        try:
            panel = self.query_one("#match-panel", MatchPanel)
        except NoMatches:
            return False
        await panel.show_live(widget)
        if generation != self._match_generation:
            await panel.clear_live()
            return False
        self._match_live_widget = widget
        self._match_live_id = fixture_id
        try:
            self.query_one("#world-panel", WorldPanel).set_live_minute(
                widget.minute
            )
        except NoMatches:
            pass
        self._set_fixtures_status(
            "Match Day open · play your live fixture.", "green"
        )
        return True

    async def _play_fixture(
        self, fixture_id: str, *, allow_start: bool = True
    ) -> None:
        """Open the inline Match Day for a fixture from Fixtures/World."""
        if not self.is_live:
            self._set_fixtures_status("Match Day needs live mode.", "yellow")
            return
        if self._live_world is None:
            self._set_fixtures_status(
                "Load a live world before playing a match.", "yellow"
            )
            return
        if not self._session_client.is_authenticated:
            self._set_fixtures_status(
                "Log in from the Lobby to play matches.", "yellow"
            )
            return
        self._switch_to_match_tab()
        await self._open_live_match(fixture_id, allow_start=allow_start)
        self._focus_match_live()

    async def _play_live_fixture(self, fixture_id: str) -> None:
        """World tab Play match: switch to Match and resume the live game."""
        if not self.is_live:
            return
        self._switch_to_match_tab()
        await self._open_live_match(fixture_id, allow_start=False)
        self._focus_match_live()

    def _focus_match_live(self) -> None:
        if self._match_live_widget is None:
            return
        try:
            self.query_one("#matchday-play", Button).focus()
        except NoMatches:
            pass

    def _on_live_state(self, widget: MatchDayPanel) -> None:
        if widget is not self._match_live_widget:
            return
        try:
            self.query_one("#world-panel", WorldPanel).set_live_minute(
                widget.minute
            )
        except NoMatches:
            pass

    def _on_live_finished(self, result: MatchDayResult | None) -> None:
        self.run_worker(
            self._handle_live_finished(result),
            name="match-finished",
            group="match-day",
            exclusive=False,
            exit_on_error=False,
        )

    async def _handle_live_finished(
        self, result: MatchDayResult | None
    ) -> None:
        self._match_live_widget = None
        self._match_live_id = ""
        try:
            await self.query_one("#match-panel", MatchPanel).clear_live()
        except NoMatches:
            pass
        if result is None:
            self._set_fixtures_status("Match Day closed.", "yellow")
            return
        self._on_match_day_closed(result)

    async def _match_state_from_screen(
        self, world_id: str, fixture_id: str
    ) -> MatchDayResult:
        """Fetch authoritative live/finished state for the inline match."""
        return await self._session_client.match_state(world_id, fixture_id)

    async def _resume_match_from_screen(
        self,
        world_id: str,
        fixture_id: str,
        substitutions: list[dict[str, str]],
        mentality: str,
        formation: str,
        minutes: int,
        *,
        pause_on_events: bool = True,
        expected_minute: int | None = None,
    ) -> MatchDayResult:
        """Play one clock segment with the current decisions."""
        kwargs: dict[str, Any] = {
            "formation": formation,
            "minutes": minutes,
        }
        if expected_minute is not None:
            kwargs["expected_minute"] = expected_minute
        if not pause_on_events:
            kwargs["pause_on_events"] = False
        return await self._session_client.resume_match(
            world_id,
            fixture_id,
            substitutions,
            mentality,
            **kwargs,
        )

    def _on_match_day_closed(self, result: MatchDayResult | None) -> None:
        """Render the final report and reload the reads it invalidated."""
        if result is None:
            self._set_fixtures_status("Match Day closed.", "yellow")
            return

        if result.matchday_finished:
            self._live_fixture_ids.clear()
        elif result.fixture_id:
            self._live_fixture_ids.discard(result.fixture_id)
        panel = self._fixtures_panel()
        if panel is not None:
            panel.set_live_fixtures(self._live_fixture_ids)

        report = result.report
        fixture = self._match_day_fixture
        if report is None:
            # Older servers may omit the nested report on the last segment.
            report = MatchReport(
                world_id=result.world_id,
                fixture_id=result.fixture_id,
                home_club_id=result.home_club_id
                or (fixture.home_club_id if fixture else ""),
                home_club_name=result.home_club_name
                or (fixture.home_club_name if fixture else ""),
                away_club_id=result.away_club_id
                or (fixture.away_club_id if fixture else ""),
                away_club_name=result.away_club_name
                or (fixture.away_club_name if fixture else ""),
                home_goals=result.home_goals,
                away_goals=result.away_goals,
                events=result.events,
            )
        updates: dict[str, Any] = {}
        if not report.home_club_name:
            updates["home_club_name"] = result.home_club_name or (
                fixture.home_club_name if fixture else ""
            )
        if not report.away_club_name:
            updates["away_club_name"] = result.away_club_name or (
                fixture.away_club_name if fixture else ""
            )
        if not report.home_club_id:
            updates["home_club_id"] = result.home_club_id or (
                fixture.home_club_id if fixture else ""
            )
        if not report.away_club_id:
            updates["away_club_id"] = result.away_club_id or (
                fixture.away_club_id if fixture else ""
            )
        if fixture is not None and (not report.round or not report.leg):
            updates["round"] = fixture.round
            updates["leg"] = fixture.leg
        if updates:
            report = replace(report, **updates)
        self._show_match_report(report)
        self.run_worker(
            self._refresh_after_match_day(),
            name="match-day-refresh",
            group="match-day",
            exclusive=True,
            exit_on_error=False,
        )

    def _show_match_report(self, report: MatchReport) -> None:
        try:
            panel = self.query_one("#match-panel", MatchPanel)
        except NoMatches:
            return
        panel.show_report(report)
        panel.focus_report()
        try:
            self.query_one(TabbedContent).active = "match"
        except NoMatches:
            pass

        home = report.home_club_name or report.home_club_id or "Home"
        away = report.away_club_name or report.away_club_id or "Away"
        self.query_one(StatusBar).set_status(
            f"Full time · {home} {report.home_goals}–"
            f"{report.away_goals} {away}"
        )

    async def _refresh_after_match_day(self) -> None:
        """Reload table/summary/history/fixtures/squad/finances."""
        world = self._live_world
        season = self._live_season
        if world is None:
            return

        if season is not None:
            table = await self._safe_table(world.id, season.id)
            if table is not None:
                self.query_one(StandingsTable).update_rows(table)
            await self._refresh_summary_view(
                world.id, season.id, self._season_name(season)
            )

        await self._refresh_history(
            world.id,
            current_season_id=season.id if season is not None else None,
        )
        if season is not None:
            await self._refresh_fixtures(
                world.id, season.id, self._season_name(season)
            )
        await self._refresh_squad_view(world.id, self._squad_club_id)
        if season is not None:
            await self._refresh_finances(
                world.id, season.id, self._season_name(season)
            )
        self._sync_world_controls()

    def _fixtures_panel(self) -> FixturesPanel | None:
        try:
            return self.query_one("#fixtures-panel", FixturesPanel)
        except NoMatches:
            return None

    def _set_fixtures_status(self, message: str, style: str = "") -> None:
        panel = self._fixtures_panel()
        if panel is not None:
            panel.set_action_status(message, style=style)

    # ── new game ───────────────────────────────────────────────────────

    async def _create_world(
        self, name: str, seed: int | None = None
    ) -> CreateWorldResult:
        """Create a world from the catalog, then load it into every tab.

        Raises :class:`SessionError` for protocol failures (``unauthorized``,
        ``invalid_args``, ``catalog_missing``, ``catalog_invalid``,
        ``database_unavailable``…) so the lobby can show them.
        """
        if not self.is_live:
            raise SessionError("unavailable", "creating a world needs live mode")

        result = await self._session_client.create_world(name, seed)
        self._world_id = result.world_id
        if result.season_id:
            self._season_id = result.season_id

        display = result.name or result.world_id
        try:
            world, season = await self._load_world_views(
                result.world_id, result.season_id or None
            )
        except DataSourceError as exc:
            # The world exists even if the read model lags; keep the app usable.
            self._set_world(f"New game · live views unavailable: {exc}")
            self.query_one(StatusBar).set_status(
                f"New game · {display} · {result.fixtures} fixtures · "
                f"{result.free_agents} free agents"
            )
            return result

        display = result.name or world.name
        self.query_one(StatusBar).set_status(
            f"New game · {display} · {result.fixtures} fixtures · "
            f"{result.free_agents} free agents"
        )
        self._set_world(f"Server: live  ·  {world.name}  ·  {season.name}")
        return result

    # ── join with an invite ────────────────────────────────────────────

    async def _join_world(
        self,
        invite_code: str,
        display_name: str | None = None,
        password: str | None = None,
    ) -> JoinInviteResult:
        """Join a world from an invite, then load it into every tab.

        Raises :class:`SessionError` for protocol failures (``invite_expired``,
        ``invite_exhausted``, ``unauthorized``, ``conflict``,
        ``invalid_args``…) so the lobby can show them.
        """
        if not self.is_live:
            raise SessionError("unavailable", "joining a world needs live mode")

        result = await self._session_client.join_invite(
            invite_code, display_name, password
        )
        world_id = result.world_id
        if not world_id:
            return result

        self._world_id = world_id
        display = result.world.name or world_id
        role = result.role or "manager"
        try:
            world, season = await self._load_world_views(world_id, None)
        except DataSourceError as exc:
            # The invite landed even if the read model lags; stay usable.
            self._set_world(f"Joined · live views unavailable: {exc}")
            self.query_one(StatusBar).set_status(
                f"Joined {display} · {role}"
            )
            return result

        self.query_one(StatusBar).set_status(
            f"Joined {world.name} · {role}"
        )
        self._set_world(f"Joined  ·  {world.name}  ·  {season.name}")
        return result

    # ── scouting ───────────────────────────────────────────────────────

    async def _search_players(self, **filters: object) -> PlayerSearchResult:
        """Search ``players.search`` for the loaded live world (token-free)."""
        if not self.is_live:
            raise SessionError("unavailable", "player search needs live mode")
        if self._live_world is None:
            raise SessionError(
                "unavailable", "load a live world before searching players"
            )
        return await self._source.search_players(
            self._live_world.id, **filters
        )

    def _use_scout_player(self, player: PlayerSearchRow) -> None:
        """Prefill the signing form from a scouted player and show Transfers."""
        try:
            panel = self.query_one("#signing-panel", SigningPanel)
        except NoMatches:
            return

        destination = self._squad_club_id or self._club_id or ""
        panel.prefill(
            player_id=player.player_id,
            player_name=player.name,
            club_id=player.club_id,
            club_name=player.club_name,
            fee_cents=player.asking_price_cents,
            wage_cents=player.wage_cents,
            to_club_id=destination,
        )

        try:
            panel.query_one("#sign-player", Input).focus()
        except NoMatches:
            pass
        try:
            self.query_one(TabbedContent).active = "transfers"
        except NoMatches:
            pass
        self.query_one(StatusBar).set_status(
            f"Scout · {player.name or player.player_id} · {player.club_label}"
        )

    # ── transfer signings ──────────────────────────────────────────────

    def _sync_action_panels(self) -> None:
        """Recompute signing, contract and World controls after state moves."""
        self._sync_signing_panel()
        self._sync_contract_panel()
        self._sync_world_controls()

    def _sync_signing_panel(self) -> None:
        """Recompute whether the Sign button may be pressed."""
        try:
            panel = self.query_one("#signing-panel", SigningPanel)
        except NoMatches:
            return
        enabled, reason = self._signing_state()
        panel.set_enabled(enabled, reason)

    # ── contracts ──────────────────────────────────────────────────────

    def on_data_table_row_highlighted(
        self, event: DataTable.RowHighlighted
    ) -> None:
        """Track the squad cursor so the contract controls follow the row."""
        if getattr(event.data_table, "id", None) != "squad-table":
            return
        table = self.query_one(SquadTable)
        self._sync_contract_panel(table.selected_player)

    def _sync_contract_panel(self, player: Any | None = None) -> None:
        """Bind the contract controls to the highlighted squad player."""
        try:
            panel = self.query_one("#contract-panel", ContractPanel)
        except NoMatches:
            return

        if player is None:
            try:
                player = self.query_one(SquadTable).selected_player
            except NoMatches:
                player = None
        panel.set_player(player)

        enabled, reason = self._contract_state(player)
        panel.set_enabled(enabled, reason)

    def _contract_state(self, player: Any | None) -> tuple[bool, str]:
        if not self.is_live:
            return False, "Demo mode: contract actions need --live."
        if not self._session_client.is_authenticated:
            return False, "Log in from the Lobby to manage contracts."
        if self._live_world is None:
            return False, "Waiting for the live world to load."
        if player is None:
            return False, "Select a player in the squad table."
        if not getattr(player, "player_id", ""):
            return False, "This squad row has no player id."

        try:
            lobby = self.query_one("#lobby-pane", LobbyPane)
            world_panel = self.query_one("#world-panel", WorldPanel)
        except NoMatches:
            return False, "The lobby is still loading."

        if world_panel.lease_owned:
            return True, "Host lease active: you can manage any club."
        clubs = lobby.owned_club_ids
        if clubs:
            return True, "Seat owned: " + ", ".join(sorted(clubs))
        return False, "Claim a seat or acquire the host lease in World."

    async def _renew_contract(
        self, player_id: str, wage_cents: int, years: int
    ) -> ContractRenewalResult:
        """Renew the highlighted player's contract and refresh the views."""
        if not self.is_live:
            raise SessionError("unavailable", "contracts need live mode")
        if self._live_world is None or not self._squad_club_id:
            raise SessionError(
                "unavailable", "load a live world before renewing contracts"
            )

        result = await self._session_client.renew_contract(
            self._live_world.id,
            self._squad_club_id,
            player_id,
            wage_cents,
            years,
        )
        await self._refresh_after_contract_action()

        name = result.player_id or player_id
        self.query_one(StatusBar).set_status(
            f"Renewed {name} · {result.contract.years_remaining}y"
        )
        return result

    async def _release_contract(
        self, player_id: str
    ) -> ContractReleaseResult:
        """Release the highlighted player and refresh the views."""
        if not self.is_live:
            raise SessionError("unavailable", "contracts need live mode")
        if self._live_world is None or not self._squad_club_id:
            raise SessionError(
                "unavailable", "load a live world before releasing players"
            )

        result = await self._session_client.release_contract(
            self._live_world.id,
            self._squad_club_id,
            player_id,
        )
        await self._refresh_after_contract_action()

        self.query_one(StatusBar).set_status(
            f"Released {result.player_id or player_id} · "
            f"squad {result.squad_size}"
        )
        return result

    async def _refresh_after_contract_action(self) -> None:
        """Reload the reads a renewal/release can change, tolerating lag."""
        world = self._live_world
        season = self._live_season
        if world is None:
            return
        if season is not None:
            await self._refresh_after_contracts(world, season)
        self._sync_action_panels()

    def _signing_state(self) -> tuple[bool, str]:
        if not self.is_live:
            return False, "Demo mode: transfer signings need --live."
        if not self._session_client.is_authenticated:
            return False, "Log in from the Lobby to sign players."
        if self._live_world is None:
            return False, "Waiting for the live world to load."

        try:
            lobby = self.query_one("#lobby-pane", LobbyPane)
            world_panel = self.query_one("#world-panel", WorldPanel)
        except NoMatches:
            return False, "The lobby is still loading."

        if world_panel.lease_owned:
            return True, "Host lease active: you can sign for any club."
        clubs = lobby.owned_club_ids
        if clubs:
            return True, "Seat owned: " + ", ".join(sorted(clubs))
        return False, "Claim a seat or acquire the host lease in World."

    async def _sign_transfer(
        self,
        *,
        player_id: str,
        from_club_id: str | None,
        to_club_id: str,
        fee_cents: int,
        wage_cents: int,
        years: int,
    ) -> SignResult:
        """Sign a player and refresh the squad, market and table views."""
        if not self.is_live:
            raise SessionError("unavailable", "signing needs live mode")
        if self._live_world is None or self._live_season is None:
            raise SessionError("unavailable", "load a live world before signing")

        result = await self._session_client.sign_transfer(
            self._live_world.id,
            player_id,
            to_club_id,
            fee_cents,
            wage_cents,
            years,
            from_club_id=from_club_id,
            season_id=self._live_season.id,
        )

        transfers = await self._refresh_after_sign(to_club_id)
        enriched = _enrich_sign_result(result, transfers)

        transfer = enriched.transfer
        self.query_one(StatusBar).set_status(
            f"Signed {transfer.player_name or transfer.player_id} "
            f"to {transfer.to_club_name or transfer.to_club_id}"
        )
        self._sync_signing_panel()
        return enriched

    async def _refresh_after_sign(
        self, buyer_id: str
    ) -> tuple[TransferDeal, ...]:
        """Reload the reads that a signing can change, tolerating lag."""
        world = self._live_world
        season = self._live_season
        if world is None or season is None:
            return ()

        source = self._source
        transfers: tuple[TransferDeal, ...] = ()
        try:
            transfers = await source.transfers(world.id, season.id)
        except DataSourceError:
            transfers = ()
        else:
            self.query_one("#transfers", TabPane).query_one(
                ".section-heading", Static
            ).update(_transfers_heading(len(transfers)))
            self.query_one(TransferTable).update_rows(transfers)

        squad: Squad | None = None
        if buyer_id:
            try:
                squad = await source.squad(world.id, buyer_id)
            except DataSourceError:
                squad = None
        if squad is not None:
            self._club_name = squad.name
            self._squad_club_id = squad.id or buyer_id
            self.query_one("#squad", TabPane).query_one(
                ".section-heading", Static
            ).update(_squad_heading(squad.name, squad.stadium))
            self.query_one(SquadTable).update_rows(squad.players)
            self._sync_contract_panel()

        table: tuple[TableRow, ...] = ()
        try:
            table = await source.table(world.id, season.id)
        except DataSourceError:
            table = ()
        if table:
            self.query_one(StandingsTable).update_rows(table)

        summary = self._summary
        try:
            summary = await source.summary(world.id, season.id)
        except DataSourceError:
            pass
        if summary is None:
            summary = SeasonSummary()
        self._summary = summary

        champion = _champion_name(summary.champion)
        season_name = (summary.season or {}).get("name") or season.name
        self.query_one("#world-summary", ContentPanel).show(
            f"Season {season_name}",
            _live_season_summary(
                summary, season_name, self._club_name, champion
            ),
        )
        self._sync_world_manager(season_name)
        await self._refresh_finances(world.id, season.id, season_name)
        return transfers

    # ── tactics ────────────────────────────────────────────────────────

    async def _refresh_tactics(self, world_id: str, squad: Squad) -> None:
        """Load a club's stored tactics into the Tactics tab after a live read.

        ``tactics.get`` is read-only, so a failure here must never block the
        rest of the live load: the panel falls back to an unsaved best XI.
        """
        try:
            panel = self.query_one(TacticsPanel)
        except NoMatches:
            return

        panel.set_squad(squad.players, club_name=squad.name)
        panel.set_available(True)

        stored: Tactics | None = None
        error = ""
        try:
            stored = await self._source.tactics_get(
                world_id, self._squad_club_id
            )
        except DataSourceError as exc:
            error = str(exc)
        panel.apply_tactics(stored, load_error=error)

    async def _load_tactics(self) -> Tactics:
        """Reload the stored lineup for the loaded club."""
        if not self.is_live:
            raise SessionError("unavailable", "tactics need live mode")
        if self._live_world is None or not self._squad_club_id:
            raise SessionError(
                "unavailable", "load a live world before editing tactics"
            )
        return await self._source.tactics_get(
            self._live_world.id, self._squad_club_id
        )

    async def _save_tactics(
        self, formation: str, player_ids: list[str]
    ) -> Tactics:
        """Store the selected XI and refresh the panel from the response."""
        if not self.is_live:
            raise SessionError("unavailable", "tactics need live mode")
        if self._live_world is None or not self._squad_club_id:
            raise SessionError(
                "unavailable", "load a live world before editing tactics"
            )

        result = await self._session_client.tactics_set(
            self._live_world.id,
            self._squad_club_id,
            formation,
            player_ids,
        )
        self.query_one(StatusBar).set_status(
            f"Tactics saved · formation {formation}"
        )
        return result

    # ── matchdays ──────────────────────────────────────────────────────

    async def _load_match_report(
        self, world_id: str, fixture_id: str
    ) -> MatchReport:
        """Read a played fixture's report from the live server.

        Raises :class:`DataSourceError` (``not_found`` for an unknown
        fixture) so the Match panel can show it.
        """
        if not self.is_live:
            raise SessionError("unavailable", "match reports need live mode")
        return await self._source.match_report(world_id, fixture_id)

    async def _advance_round(self, world_id: str) -> MatchdayResult:
        """Start or complete the shared matchday for the live season.

        Calls ``world.matchday`` as the host lease owner. A ``completed``
        response refreshes the views like the old ``world.advance``; a
        ``matchday`` response records the live fixtures, refreshes fixtures
        and leaves managers to play their matches. Raises
        :class:`SessionError` for protocol failures (``conflict``,
        ``season_complete``, ``lease_held``, ``unauthorized``, ``not_found``…)
        so the lobby can show them.
        """
        if not self.is_live:
            raise SessionError("unavailable", "advance needs live mode")

        source = self._source
        season_id = (
            self._season_id
            if self._live_world is not None and world_id == self._live_world.id
            else None
        )
        try:
            worlds = await source.worlds()
            world, season = await select_live_world(
                source, worlds, world_id, season_id
            )
        except DataSourceError as exc:
            raise SessionError("unavailable", str(exc)) from exc

        result = await self._session_client.matchday(world.id, season.id)
        if result.is_matchday:
            await self._refresh_after_matchday_started(
                world, season, result
            )
            live_fixture = result.live_fixture_for(self._squad_club_id)
            if live_fixture is None and result.live_fixtures:
                live_fixture = result.live_fixtures[0]
            if live_fixture is not None:
                self._switch_to_match_tab()
                if (
                    self._match_live_widget is None
                    or self._match_live_id != live_fixture.fixture_id
                ):
                    await self._open_live_match(
                        live_fixture.fixture_id, allow_start=False
                    )
                self._focus_match_live()
        else:
            self._live_fixture_ids.clear()
            panel = self._fixtures_panel()
            if panel is not None:
                panel.set_live_fixtures(self._live_fixture_ids)
            await self._refresh_after_advance(world, season, result)

        self.query_one(StatusBar).set_status(_matchday_status(result))
        return result

    async def _refresh_after_matchday_started(
        self,
        world: WorldInfo,
        season: SeasonInfo,
        result: MatchdayResult,
    ) -> None:
        """Refresh views/fixtures after ``world.matchday`` started a round."""
        self._live_fixture_ids = {
            fixture.fixture_id
            for fixture in result.live_fixtures
            if fixture.fixture_id
        }
        panel = self._fixtures_panel()
        if panel is not None:
            panel.set_live_fixtures(self._live_fixture_ids)

        table = await self._safe_table(world.id, season.id)
        if table is not None:
            self.query_one(StandingsTable).update_rows(table)
        await self._refresh_summary_view(
            world.id, season.id, self._season_name(season)
        )
        await self._refresh_fixtures(
            world.id, season.id, self._season_name(season)
        )
        await self._refresh_history(world.id, current_season_id=season.id)
        await self._refresh_finances(
            world.id, season.id, self._season_name(season)
        )

    # ── AI market ──────────────────────────────────────────────────────

    async def _run_ai_market(self, world_id: str) -> AIMarketResult:
        """Let the AI clubs sign players and refresh the affected views.

        Raises :class:`SessionError` for protocol failures (``lease_held``,
        ``unauthorized``, ``invalid_args``…) so the lobby can show them.
        """
        if not self.is_live:
            raise SessionError("unavailable", "AI market needs live mode")

        source = self._source
        season_id = (
            self._season_id
            if self._live_world is not None and world_id == self._live_world.id
            else None
        )
        try:
            worlds = await source.worlds()
            world, season = await select_live_world(
                source, worlds, world_id, season_id
            )
        except DataSourceError as exc:
            raise SessionError("unavailable", str(exc)) from exc

        result = await self._session_client.ai_market(world.id, season.id)
        await self._refresh_after_sign(self._squad_club_id)
        self.query_one(StatusBar).set_status(_ai_market_status(result))
        return result

    # ── AI contracts ───────────────────────────────────────────────────

    async def _run_ai_contracts(
        self, world_id: str
    ) -> AIContractsResult:
        """Run AI contract renewals/releases and refresh the affected views.

        Raises :class:`SessionError` for protocol failures (``lease_held``,
        ``unauthorized``, ``invalid_args``, ``not_found``…) so the lobby can
        show them.
        """
        if not self.is_live:
            raise SessionError("unavailable", "AI contracts need live mode")

        source = self._source
        season_id = (
            self._season_id
            if self._live_world is not None and world_id == self._live_world.id
            else None
        )
        try:
            worlds = await source.worlds()
            world, season = await select_live_world(
                source, worlds, world_id, season_id
            )
        except DataSourceError as exc:
            raise SessionError("unavailable", str(exc)) from exc

        result = await self._session_client.ai_contracts(
            world.id, season.id
        )
        await self._refresh_after_contracts(world, season)
        self.query_one(StatusBar).set_status(_ai_contracts_status(result))
        return result

    async def _refresh_after_contracts(
        self, world: WorldInfo, season: SeasonInfo
    ) -> None:
        """Reload the loaded club's squad and finances after contracts move."""
        season_name = season.name
        summary = self._summary
        if summary is not None:
            season_name = (summary.season or {}).get("name") or season_name

        club_id = self._squad_club_id
        if club_id:
            try:
                squad = await self._source.squad(world.id, club_id)
            except DataSourceError:
                squad = None
            if squad is not None:
                self._club_name = squad.name
                self._squad_club_id = squad.id or club_id
                self.query_one("#squad", TabPane).query_one(
                    ".section-heading", Static
                ).update(_squad_heading(squad.name, squad.stadium))
                self.query_one(SquadTable).update_rows(squad.players)
                self._sync_contract_panel()

        await self._refresh_finances(world.id, season.id, season_name)

    # ── offseason ──────────────────────────────────────────────────────

    async def _run_offseason(self, world_id: str) -> OffseasonResult:
        """Close the live season and roll the views into the next one.

        Raises :class:`SessionError` for protocol failures
        (``season_not_finished``, ``lease_held``, ``unauthorized``…) so the
        lobby can show them.
        """
        if not self.is_live:
            raise SessionError("unavailable", "offseason needs live mode")

        source = self._source
        season_id = (
            self._season_id
            if self._live_world is not None and world_id == self._live_world.id
            else None
        )
        try:
            worlds = await source.worlds()
            world, season = await select_live_world(
                source, worlds, world_id, season_id
            )
        except DataSourceError as exc:
            raise SessionError("unavailable", str(exc)) from exc

        result = await self._session_client.offseason(world.id, season.id)
        await self._refresh_after_offseason(world, result)
        self.query_one(StatusBar).set_status(_offseason_status(result))
        return result

    # ── weekly training ────────────────────────────────────────────────

    async def _train_week(self, world_id: str) -> TrainingResult:
        """Run one weekly development cycle and refresh the squad views.

        Raises :class:`SessionError` for protocol failures (``conflict``,
        ``invalid_args``, ``lease_held``, ``unauthorized``…) so the lobby can
        show them.
        """
        if not self.is_live:
            raise SessionError("unavailable", "training needs live mode")

        source = self._source
        season_id = (
            self._season_id
            if self._live_world is not None and world_id == self._live_world.id
            else None
        )
        try:
            worlds = await source.worlds()
            world, season = await select_live_world(
                source, worlds, world_id, season_id
            )
        except DataSourceError as exc:
            raise SessionError("unavailable", str(exc)) from exc

        result = await self._session_client.train(world.id, season.id)
        await self._refresh_after_training(world)
        self.query_one(StatusBar).set_status(_training_status(result))
        return result

    async def _refresh_after_training(self, world: WorldInfo) -> None:
        """Reload the loaded club's squad so improved abilities show up."""
        club_id = self._squad_club_id
        if not club_id:
            return
        try:
            squad = await self._source.squad(world.id, club_id)
        except DataSourceError:
            return

        self._club_name = squad.name
        self._squad_club_id = squad.id or club_id
        self.query_one("#squad", TabPane).query_one(
            ".section-heading", Static
        ).update(_squad_heading(squad.name, squad.stadium))
        self.query_one(SquadTable).update_rows(squad.players)

    async def _refresh_after_offseason(
        self, world: WorldInfo, result: OffseasonResult
    ) -> None:
        """Reload worlds/seasons and every data tab for the new season."""
        source = self._source
        try:
            worlds = await source.worlds()
        except DataSourceError:
            worlds = []
        current = next(
            (candidate for candidate in worlds if candidate.id == world.id),
            world,
        )

        try:
            seasons = await source.seasons(current.id)
        except DataSourceError as exc:
            raise SessionError("unavailable", str(exc)) from exc

        wanted = result.next_season.id if result.next_season else None
        season = _pick_next_season(seasons, wanted, self._live_season)
        if season is None:
            raise SessionError(
                "not_found",
                "the server returned no seasons after the offseason",
            )

        summary = SeasonSummary()
        try:
            summary = await source.summary(current.id, season.id)
        except DataSourceError:
            pass

        table: tuple[TableRow, ...] = ()
        try:
            table = await source.table(current.id, season.id)
        except DataSourceError:
            table = ()

        club_id = self._offseason_club_id(summary, table)
        board = await self._load_board(current.id, club_id, season.id)
        squad = Squad(id=club_id, name=self._club_name)
        if club_id:
            try:
                squad = await source.squad(current.id, club_id)
            except DataSourceError:
                squad = Squad(id=club_id, name=self._club_name)

        transfers: tuple[TransferDeal, ...] = ()
        try:
            transfers = await source.transfers(current.id, season.id)
        except DataSourceError:
            transfers = ()

        bracket, bracket_note = await self._load_bracket(
            current.id, season.id
        )

        self._world_id = current.id
        self._season_id = season.id
        await self._apply_live(
            current,
            season,
            summary,
            table,
            squad,
            transfers,
            bracket,
            bracket_note,
            board=board,
        )
        await self._refresh_history(
            current.id, current_season_id=season.id
        )
        self._set_world(f"Server: live  ·  {current.name}  ·  {season.name}")

    def _offseason_club_id(
        self,
        summary: SeasonSummary,
        table: tuple[TableRow, ...],
    ) -> str:
        """Keep the loaded squad's club across a season rollover."""
        if self._squad_club_id:
            return self._squad_club_id
        if self._club_id:
            return self._club_id
        champion_id = _champion_id(summary.champion)
        if champion_id:
            return champion_id
        return table[0].club_id if table else ""

    async def _refresh_after_advance(
        self,
        world: WorldInfo,
        season: SeasonInfo,
        result: AdvanceResult | MatchdayResult,
    ) -> None:
        source = self._source

        table: tuple[TableRow, ...] = ()
        try:
            table = await source.table(world.id, season.id)
        except DataSourceError:
            table = ()
        # The advance response is authoritative; keep it when the read model
        # has not caught up yet (e.g. a separate client process in tests).
        if _played_total(result.standings) > _played_total(table):
            table = result.standings
        if table:
            self.query_one(StandingsTable).update_rows(table)

        summary = self._summary
        try:
            summary = await source.summary(world.id, season.id)
        except DataSourceError:
            pass
        if summary is None:
            summary = SeasonSummary()
        self._summary = summary

        champion = _champion_name(summary.champion)
        season_name = (summary.season or {}).get("name") or season.name
        self.query_one("#world-summary", ContentPanel).show(
            f"Season {season_name}",
            _live_season_summary(
                summary, season_name, self._club_name, champion
            ),
        )
        self._sync_world_manager(season_name)
        await self._refresh_finances(world.id, season.id, season_name)
        await self._refresh_fixtures(world.id, season.id, season_name)
        await self._refresh_history(
            world.id, current_season_id=season.id
        )


def _pick_next_season(
    seasons: list[SeasonInfo],
    wanted: str | None,
    previous: SeasonInfo | None,
) -> SeasonInfo | None:
    """Choose the season the offseason created, tolerating list ordering."""
    if wanted:
        for season in seasons:
            if season.id == wanted:
                return season
    if previous is not None:
        for season in seasons:
            if season.id == previous.id:
                return season
    return seasons[-1] if seasons else None


def _select(items: list, wanted: str | None, label: str):
    """Pick the requested id or fall back to the first item."""
    if not items:
        raise DataSourceError(f"server returned no {label}s")
    if wanted:
        for item in items:
            if getattr(item, "id", None) == wanted:
                return item
        raise DataSourceError(f"{label} {wanted!r} not found")
    return items[0]


async def select_live_world(
    source: DataSource,
    worlds: list[WorldInfo],
    world_id: str | None = None,
    season_id: str | None = None,
) -> tuple[WorldInfo, SeasonInfo]:
    """Pick the requested world/season, or the newest world that has one."""
    if world_id:
        world = _select(worlds, world_id, "world")
        season = _select(
            await source.seasons(world.id), season_id, "season"
        )
        return world, season

    for world in reversed(worlds):
        seasons = await source.seasons(world.id)
        if not seasons:
            continue
        if season_id:
            for season in seasons:
                if season.id == season_id:
                    return world, season
            continue
        return world, seasons[0]

    if season_id:
        raise DataSourceError(f"season {season_id!r} not found in any world")
    raise DataSourceError("server returned no worlds with seasons")


if __name__ == "__main__":
    OpenGafferApp().run()
