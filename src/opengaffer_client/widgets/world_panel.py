"""World tab: manager home, matchday actions and collapsible host tools."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.widgets import Button, Static

from ..data_source import FixtureList, FixtureRow, MatchdayResult
from ..money import MILLION_CENTS, format_millions
from ..session import (
    AIContractsResult,
    AIMarketResult,
    Lease,
    OffseasonResult,
    SessionClient,
    SessionError,
    TrainingResult,
)
from .finances_panel import format_money
from .lobby_pane import (
    DEFAULT_LEASE_TTL,
    HOST_OTHER_TEXT,
    LobbyPane,
)

ADVANCE_NEEDS_LIVE = (
    "Start matchday is available in live mode once you own the host lease."
)

AI_MARKET_NEEDS_LIVE = (
    "Run AI market is available in live mode once you own the host lease."
)

AI_CONTRACTS_NEEDS_LIVE = (
    "Run AI contracts is available in live mode once you own the host lease."
)

OFFSEASON_NEEDS_LIVE = (
    "Run offseason is available in live mode once you own the host lease."
)

TRAIN_NEEDS_LIVE = (
    "Train week is available in live mode once you own the host lease."
)

AdvanceHandler = Callable[[str], Awaitable[MatchdayResult]]
AIMarketHandler = Callable[[str], Awaitable[AIMarketResult]]
AIContractsHandler = Callable[[str], Awaitable[AIContractsResult]]
OffseasonHandler = Callable[[str], Awaitable[OffseasonResult]]
TrainHandler = Callable[[str], Awaitable[TrainingResult]]
PlayMatchHandler = Callable[[str], Awaitable[None]]
ControlChangeHandler = Callable[[], None]
SeasonReadyHandler = Callable[[], bool]
WorldIdProvider = Callable[[], str | None]
ClubIdProvider = Callable[[], str]
HasClubProvider = Callable[[], bool]
ReloadWorldsHandler = Callable[[], Awaitable[None]]


_COLLAPSIBLE_STATUS = (
    "#world-advance-status",
    "#world-results",
    "#world-train-results",
    "#world-ai-results",
    "#world-offseason-results",
    "#world-invite-code",
)


class WorldPanel(Vertical):
    """Manager card, matchday actions and collapsible host tools."""

    def __init__(
        self,
        client: SessionClient,
        *,
        lease: LobbyPane | None = None,
        advance: AdvanceHandler | None = None,
        ai_market: AIMarketHandler | None = None,
        ai_contracts: AIContractsHandler | None = None,
        offseason: OffseasonHandler | None = None,
        train: TrainHandler | None = None,
        play_match: PlayMatchHandler | None = None,
        season_ready: SeasonReadyHandler | None = None,
        world_id: WorldIdProvider | None = None,
        club_id: ClubIdProvider | None = None,
        has_club: HasClubProvider | None = None,
        notify: ControlChangeHandler | None = None,
        reload_worlds: ReloadWorldsHandler | None = None,
        live: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._client = client
        self._lease = lease
        self._live = bool(live)
        self._advance_handler = advance
        self._ai_market_handler = ai_market
        self._ai_contracts_handler = ai_contracts
        self._offseason_handler = offseason
        self._train_handler = train
        self._play_match_handler = play_match
        self._season_ready = season_ready
        self._world_id_provider = world_id
        self._club_id_provider = club_id
        self._has_club_provider = has_club
        self._notify = notify
        self._reload_worlds_handler = reload_worlds
        self._club_name = ""
        self._season_name = ""
        self._owned = False
        self._fixtures: FixtureList | None = None
        self._fixtures_club_id = ""
        self._live_minute: int | None = None
        self._advance_blocked = False
        self._training = False
        self._tools_open = False
        self._lease_status = "Host lease: none (not acquired)"

    # ── lease helpers ──────────────────────────────────────────────────

    @property
    def lease_owned(self) -> bool:
        return self._lease.lease_owned if self._lease is not None else False

    @property
    def lease_renewing(self) -> bool:
        return (
            self._lease.lease_renewing
            if self._lease is not None
            else False
        )

    @property
    def other_host(self) -> bool:
        return self._lease.other_host if self._lease is not None else False

    def set_lease_status(self, text: str) -> None:
        """Render the host-lease status line (called by the lobby lease)."""
        self._lease_status = text
        try:
            self.query_one("#world-lease", Static).update(text)
        except NoMatches:
            pass

    def _lease_owned_or_other(self) -> bool:
        return self.lease_owned or self.other_host

    def _stale_lease_text(
        self, error: SessionError, action: str = "advance"
    ) -> str:
        if self._lease is not None:
            return self._lease.stale_lease_text(error, action=action)
        return f"Host lease: none ({action} failed)"

    def _lease_lost(self) -> None:
        if self._lease is not None:
            self._lease.lease_lost()

    # ── manager data ───────────────────────────────────────────────────

    def _world(self) -> str | None:
        if self._world_id_provider is not None:
            value = self._world_id_provider()
            return value if isinstance(value, str) and value else None
        return None

    def _club_id(self) -> str:
        if self._club_id_provider is not None:
            try:
                return self._club_id_provider() or ""
            except Exception:
                return ""
        return ""

    def _has_club(self) -> bool:
        if self._has_club_provider is not None:
            try:
                return bool(self._has_club_provider())
            except Exception:
                return False
        return bool(self._club_id())

    def _season_is_ready(self) -> bool:
        if self._season_ready is None:
            return True
        return self._season_ready()

    def set_club(
        self, club_name: str, season_name: str = "", *, owned: bool = True
    ) -> None:
        """Update the compact manager card's club/season line."""
        self._club_name = club_name or ""
        self._season_name = season_name or ""
        self._owned = bool(owned)
        self._update_club_line()
        self._update_next_line()

    def set_fixtures(
        self, fixtures: FixtureList | None, club_id: str = ""
    ) -> None:
        """Update the next-match/live banner from ``fixtures.list``."""
        self._fixtures = fixtures
        self._fixtures_club_id = club_id or self._club_id()
        self._update_next_line()
        self._sync_advance_button()

    def set_live_minute(self, minute: int | None) -> None:
        self._live_minute = minute
        self._update_next_line()

    def on_world_changed(self) -> None:
        """Reset per-world action state when the lobby switches worlds."""
        self._advance_blocked = False
        self._live_minute = None
        self._fixtures = None
        self._fixtures_club_id = ""
        self._update_next_line()
        self._sync_advance_button()

    # ── fixture helpers ────────────────────────────────────────────────

    def _club_for_fixtures(self) -> str:
        return self._fixtures_club_id or self._club_id()

    def _live_fixture_row(self) -> FixtureRow | None:
        if self._fixtures is None:
            return None
        club_id = self._club_for_fixtures()
        return next(
            (
                row
                for row in self._fixtures.fixtures
                if row.live
                and not row.is_played
                and (
                    not club_id
                    or club_id in (row.home_club_id, row.away_club_id)
                )
            ),
            None,
        )

    def _next_fixture_row(self) -> FixtureRow | None:
        if self._fixtures is None:
            return None
        return self._fixtures.next_scheduled(self._club_for_fixtures())

    def _no_fixtures_left(self) -> bool:
        return (
            self._fixtures is not None
            and self._live_fixture_row() is None
            and self._next_fixture_row() is None
        )

    def _update_club_line(self) -> None:
        if not self._live:
            text = "Club — · Demo mode"
        elif not self._owned:
            text = "No club claimed yet"
            if self._season_name:
                text += f" · {self._season_name}"
        elif self._club_name:
            named = self._club_name
            if not named.lower().startswith(("club ", "club de ")):
                named = f"Club {named}"
            text = named
            if self._season_name:
                text += f" · {self._season_name}"
        else:
            text = "Club —"
            if self._season_name:
                text += f" · {self._season_name}"
        try:
            self.query_one("#world-club", Static).update(text, layout=False)
        except NoMatches:
            pass

    def _update_next_line(self) -> None:
        if not self._live:
            text = "Demo mode: connect with --live to manage a club."
        elif not self._owned:
            text = "No club claimed yet · pick a club in the Lobby."
        elif self._fixtures is None:
            text = "Waiting for fixtures…"
        else:
            live = self._live_fixture_row()
            if live is not None:
                home = live.home_club_name or live.home_club_id or "Home"
                away = live.away_club_name or live.away_club_id or "Away"
                text = f"Live: {home} vs {away}"
                if live.round:
                    text += f" · Round {live.round}"
                if self._live_minute is not None:
                    text += f" · {self._live_minute}'"
            else:
                nxt = self._next_fixture_row()
                if nxt is not None:
                    club_id = self._club_for_fixtures()
                    if club_id and nxt.away_club_id == club_id:
                        opponent = (
                            nxt.home_club_name
                            or nxt.home_club_id
                            or "Home"
                        )
                    else:
                        opponent = (
                            nxt.away_club_name
                            or nxt.away_club_id
                            or "Away"
                        )
                    round_label = (
                        f"Round {nxt.round}"
                        if nxt.round
                        else "Next matchday"
                    )
                    text = f"Next: {round_label} vs {opponent}"
                    if nxt.match_date:
                        text += f" · {nxt.match_date}"
                elif self._no_fixtures_left():
                    text = "Season finished"
                else:
                    text = "No scheduled fixtures left."
        try:
            self.query_one("#world-next", Static).update(text, layout=False)
        except NoMatches:
            pass

    # ── layout ─────────────────────────────────────────────────────────

    def compose(self) -> ComposeResult:
        with Vertical(id="world-manager-card"):
            yield Static("", id="world-club", classes="world-club")
            yield Static("", id="world-next", classes="world-next")
            with Horizontal(id="world-action-row"):
                yield Button(
                    "Start matchday",
                    id="world-advance",
                    variant="success",
                    disabled=True,
                )
                yield Button(
                    "Train week",
                    id="world-train",
                    variant="primary",
                    disabled=True,
                )
        yield Button("Host tools", id="world-tools-toggle")
        with Vertical(id="world-tools"):
            yield Static(
                self._lease_status,
                id="world-lease",
                classes="lobby-status",
            )
            with Horizontal(id="world-lease-row"):
                yield Button("Acquire host", id="world-acquire")
                yield Button("Renew host", id="world-renew")
                yield Button("Release host", id="world-release")
                yield Button("Create invite", id="world-invite")
            yield Static("", id="world-invite-code", classes="lobby-status")
            with Horizontal(id="world-ai-row"):
                yield Button(
                    "Run AI market",
                    id="world-ai-market",
                    variant="primary",
                    disabled=True,
                )
                yield Button(
                    "Run AI contracts",
                    id="world-ai-contracts",
                    variant="primary",
                    disabled=True,
                )
                yield Button(
                    "Run offseason",
                    id="world-offseason",
                    variant="warning",
                    disabled=True,
                )
            yield Static(
                ""
                if self._ai_market_handler is not None
                and self._ai_contracts_handler is not None
                else (
                    "Run AI market and Run AI contracts are available in live "
                    "mode once you own the host lease."
                ),
                id="world-ai-results",
                classes="lobby-results",
            )
            yield Static(
                ""
                if self._offseason_handler is not None
                else OFFSEASON_NEEDS_LIVE,
                id="world-offseason-results",
                classes="lobby-results",
            )
        yield Static(
            "" if self._advance_handler is not None else ADVANCE_NEEDS_LIVE,
            id="world-advance-status",
            classes="lobby-status",
        )
        yield Static("", id="world-results", classes="lobby-results")
        yield Static(
            "" if self._train_handler is not None else TRAIN_NEEDS_LIVE,
            id="world-train-results",
            classes="lobby-results",
        )

    def on_mount(self) -> None:
        self._apply_state()
        self._update_club_line()
        self._update_next_line()
        self.set_lease_status(self._lease_status)
        self.sync_controls()
        self._sync_status_visibility()
        if not self._live:
            for selector in (
                "#world-advance-status",
                "#world-results",
                "#world-train-results",
            ):
                try:
                    self.query_one(selector).display = False
                except NoMatches:
                    pass

    def on_button_pressed(self, event: Button.Pressed) -> None:
        handlers = {
            "world-tools-toggle": self._toggle_tools_async,
            "world-acquire": self._acquire,
            "world-renew": self._renew,
            "world-release": self._release,
            "world-invite": self._invite,
            "world-advance": self._advance,
            "world-train": self._train,
            "world-ai-market": self._run_ai_market,
            "world-ai-contracts": self._run_ai_contracts,
            "world-offseason": self._offseason,
        }
        handler = handlers.get(event.button.id or "")
        if handler is None:
            return
        self.run_worker(
            handler(),
            name="world-action",
            group="world",
            exclusive=True,
            exit_on_error=False,
        )

    def _apply_state(self) -> None:
        try:
            toggle = self.query_one("#world-tools-toggle", Button)
            toggle.label = "Hide host tools" if self._tools_open else "Host tools"
        except NoMatches:
            pass
        try:
            self.query_one("#world-tools").display = self._tools_open
        except NoMatches:
            pass

    async def _toggle_tools_async(self) -> None:
        self._tools_open = not self._tools_open
        self._apply_state()

    def _notify_change(self) -> None:
        if self._notify is not None:
            self._notify()

    def sync_controls(self) -> None:
        """Recompute every lease-gated button after state changes."""
        self._sync_advance_button()

    # ── lease actions ──────────────────────────────────────────────────

    async def _acquire(self) -> None:
        if self._lease is not None:
            await self._lease._acquire()
        self.sync_controls()

    async def _renew(self) -> None:
        if self._lease is not None:
            await self._lease._renew()
        self.sync_controls()

    async def _release(self) -> None:
        if self._lease is not None:
            await self._lease._release()
        self.sync_controls()

    def _require_login(self, status_selector: str) -> bool:
        if self._client.is_authenticated:
            return True
        self._set_status(status_selector, "Not logged in. Start a session first.")
        return False

    def _set_status(self, selector: str, text: str) -> None:
        try:
            widget = self.query_one(selector, Static)
            widget.update(text)
            if selector in _COLLAPSIBLE_STATUS:
                widget.display = bool(text)
        except NoMatches:
            pass

    def _sync_status_visibility(self) -> None:
        for selector in _COLLAPSIBLE_STATUS:
            try:
                widget = self.query_one(selector, Static)
            except NoMatches:
                continue
            widget.display = bool(str(widget.content))

    async def _ensure_host_lease(self, status_selector: str) -> bool:
        if self._lease is None:
            self._set_status(status_selector, "Host lease unavailable")
            return False
        ok, message = await self._lease.ensure_host_lease()
        if not ok:
            self._set_status(status_selector, message)
            return False
        return True

    # ── matchday ───────────────────────────────────────────────────────

    def _primary_label(self) -> str:
        if self._live_fixture_row() is not None:
            return "Play match"
        if not self._live or not self._has_club():
            return "Start matchday"
        if self._advance_blocked or self._no_fixtures_left():
            return "Season finished"
        return "Start matchday"

    def _can_advance(self) -> bool:
        if not self._live:
            return False
        if self._live_fixture_row() is not None:
            return self._play_match_handler is not None
        if not self._has_club() or self._advance_blocked:
            return False
        if self._no_fixtures_left():
            return False
        return (
            self._advance_handler is not None
            and self._client.is_authenticated
            and self._lease_owned_or_other()
            and self._world() is not None
        )

    def _sync_advance_button(self) -> None:
        try:
            button = self.query_one("#world-advance", Button)
        except NoMatches:
            button = None
        if button is not None:
            button.label = self._primary_label()
            button.disabled = not self._can_advance()
        self._sync_train_button()
        self._sync_ai_market_button()
        self._sync_ai_contracts_button()
        self._sync_offseason_button()
        self._sync_lease_buttons()

    async def _advance(self) -> None:
        if not self._require_login("#world-advance-status"):
            return
        world_id = self._world()
        if world_id is None:
            self._set_status("#world-advance-status", "Choose a world first.")
            return
        live = self._live_fixture_row()
        if live is not None:
            await self._play_live_fixture(live.fixture_id)
            return
        if self._advance_handler is None:
            self._set_status("#world-advance-status", ADVANCE_NEEDS_LIVE)
            return
        if not self._has_club():
            self._set_status(
                "#world-advance-status",
                "Claim a club in the Lobby first.",
            )
            return
        if self._advance_blocked or self._no_fixtures_left():
            self._set_status(
                "#world-advance-status",
                "Season finished: run offseason from Host tools.",
            )
            return
        if not await self._ensure_host_lease("#world-advance-status"):
            return

        self._set_status(
            "#world-advance-status", "Starting the next matchday…"
        )
        try:
            result = await self._advance_handler(world_id)
        except SessionError as exc:
            self._handle_advance_error(exc)
            return

        self._advance_blocked = False
        self._render_advance(result)
        self.sync_controls()
        self._notify_change()

    async def _play_live_fixture(self, fixture_id: str) -> None:
        if not fixture_id:
            return
        if self._play_match_handler is None:
            self._set_status(
                "#world-advance-status", "Match Day needs live mode."
            )
            return
        self._set_status("#world-advance-status", "Opening Match Day…")
        try:
            await self._play_match_handler(fixture_id)
        except SessionError as exc:
            self._set_status(
                "#world-advance-status",
                _error_text("Match Day failed", exc),
            )
            return
        self._set_status(
            "#world-advance-status",
            "Match Day open · play your live fixture.",
        )

    def _handle_advance_error(self, error: SessionError) -> None:
        if error.code == "season_complete":
            self._advance_blocked = True
            self._set_status(
                "#world-advance-status",
                "Season complete: there are no unplayed fixtures left.",
            )
        elif error.code in ("lease_held", "unauthorized"):
            self._lease_lost()
            self._lease_status = self._stale_lease_text(error)
            self.set_lease_status(self._lease_status)
            self._set_status(
                "#world-advance-status",
                _error_text("Start matchday failed", error)
                + " Lease state refreshed.",
            )
        else:
            self._set_status(
                "#world-advance-status",
                _error_text("Start matchday failed", error),
            )
        self.sync_controls()
        self._notify_change()

    def _render_advance(self, result: MatchdayResult) -> None:
        if getattr(result, "status", "") == "matchday":
            self._render_matchday_started(result)
            return

        if result.round:
            headline = f"Round {result.round} played"
        else:
            headline = "Round played"

        lines = []
        for match in result.results:
            home = match.home_club or match.home_club_id or "home"
            away = match.away_club or match.away_club_id or "away"
            digest = (
                match.digest[:12] + "…"
                if len(match.digest) > 12
                else (match.digest or "—")
            )
            lines.append(
                f"{home} {match.home_goals}–{match.away_goals} {away}"
                f"  ·  digest {digest}"
            )
        if not lines:
            lines.append("No fixtures were played.")

        self._set_status("#world-advance-status", headline)
        self._set_status("#world-results", "\n".join(lines))

    def _render_matchday_started(self, result: MatchdayResult) -> None:
        round_label = f"R{result.round}" if result.round else "matchday"
        club_ids = {self._club_id()} if self._club_id() else set()
        own = next(
            (
                fixture
                for fixture in result.live_fixtures
                if club_ids
                and club_ids & {fixture.home_club_id, fixture.away_club_id}
            ),
            None,
        )
        if own is not None:
            headline = (
                f"Matchday {round_label} started · your match: {own.label}"
            )
        elif result.live_fixtures:
            fixtures = ", ".join(
                fixture.label for fixture in result.live_fixtures
            )
            headline = f"Matchday {round_label} started · live: {fixtures}"
        else:
            headline = f"Matchday {round_label} started"

        lines = [fixture.label for fixture in result.live_fixtures]
        if not lines:
            lines.append("No live fixtures.")

        self._set_status("#world-advance-status", headline)
        self._set_status("#world-results", "\n".join(lines))

    # ── weekly training ────────────────────────────────────────────────

    async def _train(self) -> None:
        if not self._require_login("#world-train-results"):
            return
        world_id = self._world()
        if world_id is None:
            self._set_status("#world-train-results", "Choose a world first.")
            return
        if self._train_handler is None:
            self._set_status("#world-train-results", TRAIN_NEEDS_LIVE)
            return
        if not await self._ensure_host_lease("#world-train-results"):
            return
        if not self._season_is_ready():
            self._set_status(
                "#world-train-results",
                "Waiting for the live season to load.",
            )
            return

        self._training = True
        self._sync_train_button()
        self._set_status(
            "#world-train-results", "Running a training cycle…"
        )
        try:
            result = await self._train_handler(world_id)
        except SessionError as exc:
            self._handle_train_error(exc)
            return
        finally:
            self._training = False
            self._sync_train_button()

        self._render_training(result)
        self._notify_change()

    def _handle_train_error(self, error: SessionError) -> None:
        if error.code == "conflict":
            week = error.details.get("week")
            if week is not None:
                message = (
                    f"Training week {week} was already trained; "
                    "advance to the next round and train again."
                )
            else:
                message = (
                    "This week was already trained; advance to the next "
                    "round and train again."
                )
            self._set_status("#world-train-results", message)
        elif error.code == "invalid_args":
            detail = error.message or "no rounds played yet"
            self._set_status(
                "#world-train-results",
                "Training needs at least one played round first "
                f"[invalid_args]: {detail}. Use Start matchday, then try again.",
            )
        elif error.code in ("lease_held", "unauthorized", "lease_required"):
            self._lease_lost()
            self.set_lease_status(
                self._stale_lease_text(error, action="training")
            )
            self._set_status(
                "#world-train-results",
                _error_text("Training failed", error)
                + " Lease state refreshed.",
            )
        else:
            self._set_status(
                "#world-train-results",
                _error_text("Training failed", error),
            )
        self._apply_state()
        self._sync_train_button()
        self._notify_change()

    def _render_training(self, result: TrainingResult) -> None:
        self._set_status("#world-train-results", _training_text(result))

    def _sync_train_button(self) -> None:
        try:
            button = self.query_one("#world-train", Button)
        except NoMatches:
            return
        button.disabled = not self._can_train()

    def _can_train(self) -> bool:
        return (
            self._live
            and self._has_club()
            and self._train_handler is not None
            and not self._training
            and self._client.is_authenticated
            and self._lease_owned_or_other()
            and self._world() is not None
            and self._season_is_ready()
        )

    # ── AI market ──────────────────────────────────────────────────────

    async def _run_ai_market(self) -> None:
        if not self._require_login("#world-ai-results"):
            return
        world_id = self._world()
        if world_id is None:
            self._set_status("#world-ai-results", "Choose a world first.")
            return
        if self._ai_market_handler is None:
            self._set_status("#world-ai-results", AI_MARKET_NEEDS_LIVE)
            return
        if not await self._ensure_host_lease("#world-ai-results"):
            return

        self._set_status("#world-ai-results", "Running AI market…")
        try:
            result = await self._ai_market_handler(world_id)
        except SessionError as exc:
            self._handle_ai_market_error(exc)
            return

        self._render_ai_market(result)
        self._sync_ai_market_button()

    def _handle_ai_market_error(self, error: SessionError) -> None:
        if error.code in ("lease_held", "unauthorized"):
            self._lease_lost()
            self.set_lease_status(
                self._stale_lease_text(error, action="AI market")
            )
            self._set_status(
                "#world-ai-results",
                _error_text("AI market failed", error)
                + " Lease state refreshed.",
            )
        elif error.code == "invalid_args":
            self._set_status(
                "#world-ai-results",
                f"AI market failed [invalid_args]: {error.message}",
            )
        else:
            self._set_status(
                "#world-ai-results", _error_text("AI market failed", error)
            )
        self._sync_ai_market_button()
        self._notify_change()

    def _render_ai_market(self, result: AIMarketResult) -> None:
        if not result.moves:
            self._set_status("#world-ai-results", "AI market: no moves")
            return

        suffix = "s" if result.move_count != 1 else ""
        lines = [f"{result.move_count} AI move{suffix}"]
        for move in result.moves:
            club = move.club_name or move.club_id or "AI club"
            player = move.player_name or move.player_id or "player"
            origin = (
                "free agent"
                if move.is_free_agent
                else (move.from_club_id or "club")
            )
            fee = format_millions(move.fee_cents / MILLION_CENTS)
            reason = move.reason or "—"
            lines.append(
                f"  {club} ← {player} ({origin}) · {fee} · {reason}"
            )
        self._set_status("#world-ai-results", "\n".join(lines))

    def _sync_ai_market_button(self) -> None:
        try:
            button = self.query_one("#world-ai-market", Button)
        except NoMatches:
            return
        button.disabled = not self._can_ai_market()

    def _can_ai_market(self) -> bool:
        return (
            self._ai_market_handler is not None
            and self._client.is_authenticated
            and self._lease_owned_or_other()
            and self._world() is not None
        )

    # ── AI contracts ───────────────────────────────────────────────────

    async def _run_ai_contracts(self) -> None:
        if not self._require_login("#world-ai-results"):
            return
        world_id = self._world()
        if world_id is None:
            self._set_status("#world-ai-results", "Choose a world first.")
            return
        if self._ai_contracts_handler is None:
            self._set_status("#world-ai-results", AI_CONTRACTS_NEEDS_LIVE)
            return
        if not await self._ensure_host_lease("#world-ai-results"):
            return

        self._set_status("#world-ai-results", "Running AI contracts…")
        try:
            result = await self._ai_contracts_handler(world_id)
        except SessionError as exc:
            self._handle_ai_contracts_error(exc)
            return

        self._render_ai_contracts(result)
        self._sync_ai_contracts_button()

    def _handle_ai_contracts_error(self, error: SessionError) -> None:
        if error.code in ("lease_held", "unauthorized"):
            self._lease_lost()
            self.set_lease_status(
                self._stale_lease_text(error, action="AI contracts")
            )
            self._set_status(
                "#world-ai-results",
                _error_text("AI contracts failed", error)
                + " Lease state refreshed.",
            )
        elif error.code == "invalid_args":
            self._set_status(
                "#world-ai-results",
                f"AI contracts failed [invalid_args]: {error.message}",
            )
        elif error.code == "not_found":
            self._lease_lost()
            self.set_lease_status(
                "Host lease: none (world or season not found)"
            )
            self._set_status(
                "#world-ai-results",
                _error_text("AI contracts failed", error)
                + " Worlds refreshed.",
            )
            self._reload_worlds()
        else:
            self._set_status(
                "#world-ai-results",
                _error_text("AI contracts failed", error),
            )
        self._sync_ai_contracts_button()
        self._notify_change()

    def _render_ai_contracts(self, result: AIContractsResult) -> None:
        if not result.renewals and not result.releases:
            self._set_status("#world-ai-results", "AI contracts: no moves")
            return

        parts = [
            "AI contracts",
            _contracts_count(result.renewal_count, "renewal"),
            _contracts_count(result.release_count, "release"),
            _contracts_count(result.clubs_changed, "club"),
        ]
        top = result.top_renewal
        if top is not None:
            name = top.player_name or top.player_id or "player"
            parts.append(
                f"Top: {name} {_wage_text(top.old_wage_cents)}"
                f"→{_wage_text(top.new_wage_cents)}"
            )
        self._set_status("#world-ai-results", " · ".join(parts))

    def _sync_ai_contracts_button(self) -> None:
        try:
            button = self.query_one("#world-ai-contracts", Button)
        except NoMatches:
            return
        button.disabled = not self._can_ai_contracts()

    def _can_ai_contracts(self) -> bool:
        return (
            self._ai_contracts_handler is not None
            and self._client.is_authenticated
            and self._lease_owned_or_other()
            and self._world() is not None
        )

    # ── offseason ──────────────────────────────────────────────────────

    async def _offseason(self) -> None:
        if not self._require_login("#world-offseason-results"):
            return
        world_id = self._world()
        if world_id is None:
            self._set_status(
                "#world-offseason-results", "Choose a world first."
            )
            return
        if self._offseason_handler is None:
            self._set_status(
                "#world-offseason-results", OFFSEASON_NEEDS_LIVE
            )
            return
        if not await self._ensure_host_lease("#world-offseason-results"):
            return
        if not self._season_is_ready():
            self._set_status(
                "#world-offseason-results",
                "Waiting for the live season to load.",
            )
            return

        self._set_status(
            "#world-offseason-results", "Closing the season…"
        )
        try:
            result = await self._offseason_handler(world_id)
        except SessionError as exc:
            self._handle_offseason_error(exc)
            return

        self._advance_blocked = False
        await self._reload_worlds_async()
        self._render_offseason(result)
        self._sync_offseason_button()
        self._notify_change()

    def _handle_offseason_error(self, error: SessionError) -> None:
        if error.code == "season_not_finished":
            self._set_status(
                "#world-offseason-results",
                "Season not finished: play every remaining fixture "
                "(Start matchday) before running the offseason.",
            )
        elif error.code in ("lease_held", "unauthorized"):
            self._lease_lost()
            self.set_lease_status(
                self._stale_lease_text(error, action="offseason")
            )
            self._set_status(
                "#world-offseason-results",
                _error_text("Offseason failed", error)
                + " Lease state refreshed.",
            )
        elif error.code == "not_found":
            self._lease_lost()
            self.set_lease_status(
                self._stale_lease_text(error, action="offseason")
            )
            self._set_status(
                "#world-offseason-results",
                _error_text("Offseason failed", error)
                + " Worlds refreshed.",
            )
            self._reload_worlds()
        else:
            self._set_status(
                "#world-offseason-results",
                _error_text("Offseason failed", error),
            )
        self._sync_offseason_button()
        self._notify_change()

    def _render_offseason(self, result: OffseasonResult) -> None:
        next_season = result.next_season
        next_name = (
            (next_season.name or next_season.id) if next_season else "—"
        )
        lines = [
            f"Offseason complete · next {next_name} · "
            f"{result.fixtures} fixtures",
            f"Champion {result.champion_name} · "
            f"{result.expired_count} expired · "
            f"{result.renewed_count} renewed · "
            f"{result.youth_count} youth",
        ]
        improver = result.best_improver
        if improver is not None:
            name = improver.player_name or improver.player_id or "player"
            lines.append(
                f"Best improver {name} "
                f"{improver.before}→{improver.after} "
                f"({improver.delta:+d})"
            )
        self._set_status(
            "#world-offseason-results", "\n".join(lines)
        )

    def _sync_offseason_button(self) -> None:
        try:
            button = self.query_one("#world-offseason", Button)
        except NoMatches:
            return
        button.disabled = not self._can_offseason()

    def _can_offseason(self) -> bool:
        return (
            self._offseason_handler is not None
            and self._client.is_authenticated
            and self._lease_owned_or_other()
            and self._world() is not None
            and self._season_is_ready()
        )

    # ── invites ────────────────────────────────────────────────────────

    async def _invite(self) -> None:
        if not self._require_login("#world-invite-code"):
            return
        world_id = self._world()
        if world_id is None:
            self._set_status("#world-invite-code", "Choose a world first.")
            return
        try:
            invite = await self._client.create_invite(world_id)
        except SessionError as exc:
            message = _error_text("Invite failed", exc)
            if exc.code == "unauthorized":
                message += " Acquire the host lease first."
            self._set_status("#world-invite-code", message)
            return
        self._set_status(
            "#world-invite-code",
            f"Invite code (shown once): {invite.code}",
        )

    # ── reload worlds ──────────────────────────────────────────────────

    def _reload_worlds(self) -> None:
        self.run_worker(
            self._reload_worlds_async(),
            name="world-reload",
            group="world",
            exclusive=False,
            exit_on_error=False,
        )

    async def _reload_worlds_async(self) -> None:
        if self._reload_worlds_handler is not None:
            try:
                await self._reload_worlds_handler()
            except Exception:
                return

    def _sync_lease_buttons(self) -> None:
        authed = self._client.is_authenticated
        world = self._world() is not None
        for selector, enabled in (
            ("#world-acquire", authed and world and self._live),
            (
                "#world-renew",
                authed and world and self._live and self.lease_owned,
            ),
            (
                "#world-release",
                authed and world and self._live and self.lease_owned,
            ),
            ("#world-invite", authed and world and self._live),
        ):
            try:
                self.query_one(selector, Button).disabled = not enabled
            except NoMatches:
                pass


def _wage_text(cents: int) -> str:
    """Compact wage for the AI-contracts summary (``$1.1M``)."""
    return format_money(cents) if cents else "—"


def _contracts_count(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def _error_text(prefix: str, error: SessionError) -> str:
    return f"{prefix} [{error.code}]: {error.message}"


def _training_text(result: TrainingResult) -> str:
    """One-line summary of a ``world.train`` cycle for the World tab."""
    players = "1 player" if result.players == 1 else f"{result.players} players"
    parts = [
        f"Training week {result.week}",
        players,
        f"{result.improved} improved",
        f"{result.declined} declined",
    ]
    top = result.top_improver
    if top is not None:
        name = top.player_name or top.player_id or "player"
        parts.append(f"Top: {name} {top.old_ability}→{top.new_ability}")
    return " · ".join(parts)


__all__ = [
    "ADVANCE_NEEDS_LIVE",
    "AI_CONTRACTS_NEEDS_LIVE",
    "AI_MARKET_NEEDS_LIVE",
    "OFFSEASON_NEEDS_LIVE",
    "TRAIN_NEEDS_LIVE",
    "WorldPanel",
]
