"""Match Day panel: a live clock with decisions at every pause.

The panel is mounted inline in the Match tab with the kickoff
:class:`MatchDayState` the server returned for ``match.state``/``match.start``.
Each **Continue** plays a short clock segment; the server may auto-pause early
on a goal, red card or injury, so the clock, score and events are refreshed in
place. Formation, mentality and up to three substitutions can be changed before
any segment and are sent with the next resume. When the server answers
``finished`` the host replaces the live panel with the full match report.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.timer import Timer
from textual.widgets import Button, DataTable, Select, Static

from ..data_source import (
    DataSourceError,
    MatchDayResult,
    MatchDayState,
    MatchEvent,
    MatchLineupPlayer,
    MatchPitch,
)
from .pitch import PitchWidget

FORMATIONS = ("4-4-2", "4-3-3", "3-5-2", "4-2-3-1", "5-3-2")
MENTALITIES = ("defensive", "balanced", "attacking")
MAX_SUBS = 3
MAX_MINUTES = 15
DEFAULT_PLAY_INTERVAL = 1.8
DEFAULT_PLAY_MINUTES = 1

ResumeHandler = Callable[..., Awaitable[MatchDayResult]]
ResyncHandler = Callable[[], Awaitable[MatchDayResult]]
FinishedHandler = Callable[[MatchDayResult], None]
StateHandler = Callable[["MatchDayPanel"], None]


def _kind_label(kind: str) -> str:
    label = kind.replace("_", " ").strip()
    return label[:1].upper() + label[1:] if label else "Event"


def event_line(event: MatchEvent) -> str:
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


def render_scoreboard(state: MatchDayState | MatchDayResult) -> str:
    """Render the live clock, half-time marker and scoreboard."""
    home = state.home_club_name or state.home_club_id or "Home"
    away = state.away_club_name or state.away_club_id or "Away"
    minute = int(getattr(state, "minute", 0) or 0)
    clock = f"{minute}'"
    if minute == 45:
        clock += " · Half time"
    return f"{clock} · {home} {state.home_goals}–{state.away_goals} {away}"


def render_header(
    formation: str,
    mentality: str,
    subs_left: int,
    pending: int,
    *,
    side: str = "",
    home_formation: str = "",
    away_formation: str = "",
    home_mentality: str = "",
    away_mentality: str = "",
) -> str:
    remaining = max(0, subs_left - pending)
    label = "Your XI"
    if side in ("home", "away"):
        label += f" ({side.capitalize()})"
    line = (
        f"{label} · Formation {formation} · Mentality {mentality} · "
        f"Subs left {remaining} (max {MAX_SUBS})"
    )
    if home_formation or away_formation:
        line += (
            f" · Home {home_formation or '—'}/{home_mentality or '—'}"
            f" · Away {away_formation or '—'}/{away_mentality or '—'}"
        )
    return line


class MatchDayPanel(Vertical):
    """The live Match Day panel, mounted inline in the Match tab."""

    def __init__(
        self,
        state: MatchDayState | MatchDayResult,
        *,
        club_id: str = "",
        resume: ResumeHandler | None = None,
        resync: ResyncHandler | None = None,
        on_finished: FinishedHandler | None = None,
        on_state: StateHandler | None = None,
        play_interval: float | None = None,
        play_minutes: int = DEFAULT_PLAY_MINUTES,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._state = state
        self._club_id = club_id or state.home_club_id
        self._resume = resume
        self._resync = resync
        self._on_finished = on_finished
        self._on_state = on_state
        self._finished = False
        self._controlled_side = "home"
        self._controlled_club_id = ""
        self._home_formation = "4-4-2"
        self._away_formation = "4-4-2"
        self._home_mentality = "balanced"
        self._away_mentality = "balanced"
        self._xi: list[MatchLineupPlayer] = []
        self._bench: list[MatchLineupPlayer] = []
        self._pending: list[tuple[MatchLineupPlayer, MatchLineupPlayer]] = []
        self._events: list[MatchEvent] = []
        self._minute = 0
        self._home_goals = 0
        self._away_goals = 0
        self._subs_left = MAX_SUBS
        self._subs_used = 0
        self._formation = "4-4-2"
        self._mentality = "balanced"
        self._selected_out = ""
        self._selected_in = ""
        self._busy = False
        self._pitch: MatchPitch | None = None
        self._playing = False
        self._play_timer: Timer | None = None
        self._pending_external = False
        self._lineup_dirty = False
        self._play_interval = max(
            0.01,
            float(
                DEFAULT_PLAY_INTERVAL
                if play_interval is None
                else play_interval
            ),
        )
        self._play_minutes = max(
            1, min(MAX_MINUTES, int(play_minutes))
        )
        self._load_state(state)

    @property
    def fixture_id(self) -> str:
        return getattr(self._state, "fixture_id", "") or ""

    @property
    def minute(self) -> int:
        return self._minute

    @property
    def finished(self) -> bool:
        return self._finished

    @property
    def controlled_side(self) -> str:
        return self._controlled_side

    # ── state ──────────────────────────────────────────────────────────

    def _resolve_side(
        self, state: MatchDayState | MatchDayResult
    ) -> tuple[str, str]:
        """Return the ``(side, club_id)`` the caller controls."""
        side = getattr(state, "controlled_side", "") or ""
        if side not in ("home", "away"):
            side = ""
        club_id = getattr(state, "controlled_club_id", "") or ""
        if not side:
            if club_id and club_id == state.away_club_id:
                side = "away"
            elif club_id and club_id == state.home_club_id:
                side = "home"
            elif self._club_id and self._club_id == state.away_club_id:
                side = "away"
            else:
                side = "home"
        if not club_id:
            club_id = (
                state.away_club_id if side == "away" else state.home_club_id
            )
        return side, club_id

    def _acting_lineup(
        self, state: MatchDayState | MatchDayResult
    ) -> tuple[MatchLineupPlayer, ...]:
        side = getattr(state, "controlled_side", "") or ""
        if side not in ("home", "away"):
            side = self._controlled_side
        if side in ("home", "away"):
            return state.lineup_for_side(side)
        return state.lineup_for(self._controlled_club_id or self._club_id)

    def _load_state(self, state: MatchDayState | MatchDayResult) -> None:
        side, club_id = self._resolve_side(state)
        self._controlled_side = side
        self._controlled_club_id = club_id
        if club_id:
            self._club_id = club_id
        self._minute = int(getattr(state, "minute", 0) or 0)
        self._home_goals = int(getattr(state, "home_goals", 0) or 0)
        self._away_goals = int(getattr(state, "away_goals", 0) or 0)
        self._subs_left = int(getattr(state, "subs_left", MAX_SUBS))
        self._subs_used = int(getattr(state, "subs_used", 0) or 0)
        self._formation = getattr(state, "formation", "") or "4-4-2"
        self._mentality = getattr(state, "mentality", "") or "balanced"
        self._home_formation = (
            getattr(state, "home_formation", "")
            or (self._formation if side != "away" else "4-4-2")
        )
        self._away_formation = (
            getattr(state, "away_formation", "")
            or (self._formation if side == "away" else "4-4-2")
        )
        self._home_mentality = (
            getattr(state, "home_mentality", "")
            or (self._mentality if side != "away" else "balanced")
        )
        self._away_mentality = (
            getattr(state, "away_mentality", "")
            or (self._mentality if side == "away" else "balanced")
        )
        pitch = getattr(state, "pitch", None)
        if pitch is not None:
            self._pitch = pitch
        lineage = self._acting_lineup(state)
        if lineage:
            self._xi = list(lineage)
        bench = getattr(state, "bench", ())
        if bench:
            self._bench = list(bench)
        events = getattr(state, "events", ())
        if events:
            self._events = list(events)
        elif getattr(state, "new_events", ()):
            self._events = list(state.new_events)
        if self._selected_out not in {
            player.player_id for player in self._xi
        }:
            self._selected_out = (
                self._xi[0].player_id if self._xi else ""
            )
        if self._selected_in not in {
            player.player_id for player in self._bench
        }:
            self._selected_in = (
                self._bench[0].player_id if self._bench else ""
            )

    @property
    def _limit(self) -> int:
        return max(0, min(MAX_SUBS, self._subs_left))

    # ── compose ────────────────────────────────────────────────────────

    def compose(self) -> ComposeResult:
        with Vertical(id="matchday-dialog"):
            yield Static(
                render_scoreboard(self._state), id="matchday-scoreboard"
            )
            yield Static(self._header_text(), id="matchday-header")
            with Horizontal(id="matchday-main"):
                with Vertical(id="matchday-pitch-panel"):
                    yield Static(
                        self._pitch_caption(),
                        id="matchday-pitch-caption",
                    )
                    yield PitchWidget(id="matchday-pitch")
                with Vertical(id="matchday-side"):
                    yield Static(self._events_text(), id="matchday-events")
                    with Vertical(classes="matchday-column"):
                        yield Static("Your XI", classes="matchday-caption")
                        yield DataTable(
                            zebra_stripes=True,
                            cursor_type="row",
                            show_row_labels=False,
                            id="matchday-xi",
                        )
                    with Vertical(classes="matchday-column"):
                        yield Static("Bench", classes="matchday-caption")
                        yield DataTable(
                            zebra_stripes=True,
                            cursor_type="row",
                            show_row_labels=False,
                            id="matchday-bench",
                        )
            yield Static(self._pending_text(), id="matchday-pending")
            with Horizontal(id="matchday-controls"):
                yield Select(
                    [
                        (mentality.capitalize(), mentality)
                        for mentality in MENTALITIES
                    ],
                    value=(
                        self._mentality
                        if self._mentality in MENTALITIES
                        else "balanced"
                    ),
                    allow_blank=False,
                    compact=True,
                    id="matchday-mentality",
                )
                yield Select(
                    [(formation, formation) for formation in FORMATIONS],
                    value=(
                        self._formation
                        if self._formation in FORMATIONS
                        else FORMATIONS[0]
                    ),
                    allow_blank=False,
                    compact=True,
                    id="matchday-formation",
                )
                yield Button("Substitute", id="matchday-sub", compact=True)
                yield Button(
                    "Remove last sub",
                    id="matchday-remove",
                    compact=True,
                    disabled=True,
                )
            with Horizontal(id="matchday-actions"):
                yield Button(
                    "Play",
                    id="matchday-play",
                    variant="success",
                    compact=True,
                )
                yield Button(
                    "Continue 1'", id="matchday-continue-1", compact=True
                )
                yield Button(
                    "Continue 5'",
                    id="matchday-continue-5",
                    variant="primary",
                    compact=True,
                )
                yield Button("To half time", id="matchday-half", compact=True)
            yield Static("", id="matchday-status")

    def on_mount(self) -> None:
        for table_id in ("matchday-xi", "matchday-bench"):
            table = self.query_one(f"#{table_id}", DataTable)
            table.add_column("Player", key="player")
            table.add_column("Pos", width=5, key="position")
            table.add_column("Ability", width=7, key="ability")
        self._rebuild_tables()
        self._sync_controls()
        self._update_pitch(animate=False)
        self._notify_state()

    def on_unmount(self) -> None:
        self._stop_play_timer()

    # ── rendering ──────────────────────────────────────────────────────

    def _header_text(self) -> str:
        return render_header(
            self._formation,
            self._mentality,
            self._subs_left,
            len(self._pending),
            side=self._controlled_side,
            home_formation=self._home_formation,
            away_formation=self._away_formation,
            home_mentality=self._home_mentality,
            away_mentality=self._away_mentality,
        )

    def _events_text(self) -> str:
        if not self._events:
            return "Latest events · Kickoff, no events yet."
        latest = self._events[-4:]
        lines = ["Latest events"]
        lines.extend(f"  {event_line(event)}" for event in latest)
        return "\n".join(lines)

    def _pending_text(self) -> str:
        if not self._pending:
            return (
                f"Pending substitutions · none · {self._limit} available"
            )
        queued = ", ".join(
            f"{out_player.label} → {in_player.label}"
            for out_player, in_player in self._pending
        )
        return (
            f"Pending substitutions · {len(self._pending)}/{self._limit}"
            f" · {queued}"
        )

    def _pitch_caption(self) -> str:
        if self._pitch is None:
            return "Pitch · awaiting live positions"
        if self._pitch.possession == "home":
            side = self._home_club_name
        elif self._pitch.possession == "away":
            side = self._away_club_name
        else:
            side = "—"
        return f"Pitch · Possession: {side} · @ ball"

    def _update_scoreboard(self) -> None:
        try:
            self.query_one("#matchday-scoreboard", Static).update(
                f"{self._minute}' · "
                f"{self._home_club_name} {self._home_goals}–"
                f"{self._away_goals} {self._away_club_name}",
                layout=False,
            )
        except NoMatches:
            pass

    def _update_header(self) -> None:
        try:
            self.query_one("#matchday-header", Static).update(
                self._header_text(), layout=False
            )
        except NoMatches:
            pass

    def _update_events(self) -> None:
        try:
            self.query_one("#matchday-events", Static).update(
                self._events_text(), layout=False
            )
        except NoMatches:
            pass

    def _update_pitch(self, *, animate: bool = False) -> None:
        try:
            self.query_one("#matchday-pitch-caption", Static).update(
                self._pitch_caption(), layout=False
            )
        except NoMatches:
            pass
        try:
            widget = self.query_one("#matchday-pitch", PitchWidget)
        except NoMatches:
            return
        widget.set_pitch(self._pitch, animate=animate)

    def _set_status(self, text: str, *, style: str = "") -> None:
        try:
            self.query_one("#matchday-status", Static).update(
                Text(text, style=style) if style else text,
                layout=False,
            )
        except NoMatches:
            pass

    @property
    def _home_club_name(self) -> str:
        return (
            self._state.home_club_name or self._state.home_club_id or "Home"
        )

    @property
    def _away_club_name(self) -> str:
        return (
            self._state.away_club_name or self._state.away_club_id or "Away"
        )

    # ── tables ─────────────────────────────────────────────────────────

    def _rebuild_tables(self) -> None:
        if self._selected_out not in {
            player.player_id for player in self._xi
        }:
            self._selected_out = (
                self._xi[0].player_id if self._xi else ""
            )
        if self._selected_in not in {
            player.player_id for player in self._bench
        }:
            self._selected_in = (
                self._bench[0].player_id if self._bench else ""
            )
        self._fill_table("matchday-xi", self._xi)
        self._fill_table("matchday-bench", self._bench)
        self._update_pending()
        self._update_header()

    def _fill_table(
        self, table_id: str, rows: list[MatchLineupPlayer]
    ) -> None:
        try:
            table = self.query_one(f"#{table_id}", DataTable)
        except NoMatches:
            return
        table.clear()
        for player in rows:
            table.add_row(
                Text(player.label),
                Text(player.position or "—"),
                Text(str(player.ability) if player.ability else "—"),
                key=player.player_id or player.label,
            )
        if rows:
            table.move_cursor(row=0, scroll=False)

    def _update_pending(self) -> None:
        try:
            self.query_one("#matchday-pending", Static).update(
                self._pending_text(), layout=False
            )
        except NoMatches:
            pass

    # ── selection ──────────────────────────────────────────────────────

    def on_data_table_row_highlighted(
        self, event: DataTable.RowHighlighted
    ) -> None:
        table_id = event.data_table.id
        if table_id == "matchday-xi" and 0 <= event.cursor_row < len(self._xi):
            self._selected_out = self._xi[event.cursor_row].player_id
        elif (
            table_id == "matchday-bench"
            and 0 <= event.cursor_row < len(self._bench)
        ):
            self._selected_in = self._bench[event.cursor_row].player_id

    def on_select_changed(self, event: Select.Changed) -> None:
        value = str(event.value) if event.value is not None else ""
        changed = False
        if event.select.id == "matchday-formation" and value:
            self._formation = value
            changed = True
        elif event.select.id == "matchday-mentality" and value:
            self._mentality = value
            changed = True
        if changed:
            self._auto_pause_for_decision()
        self._update_header()

    # ── decisions ──────────────────────────────────────────────────────

    def set_formation(self, formation: str) -> None:
        """Set the formation used by the next resume (tests/automation)."""
        self._formation = formation
        self._auto_pause_for_decision()
        self._update_header()

    def _find(
        self, rows: list[MatchLineupPlayer], player_id: str
    ) -> MatchLineupPlayer | None:
        return next(
            (row for row in rows if row.player_id == player_id), None
        )

    def _substitute(self) -> None:
        if self._busy:
            return
        self._auto_pause_for_decision()
        if len(self._pending) >= self._limit:
            self._set_status(
                f"No substitutions left (limit {self._limit}).",
                style="yellow",
            )
            return

        out_player = self._find(self._xi, self._selected_out)
        if out_player is None and self._xi:
            out_player = self._xi[0]
        in_player = self._find(self._bench, self._selected_in)
        if in_player is None and self._bench:
            in_player = self._bench[0]
        if out_player is None or in_player is None:
            self._set_status(
                "Pick a starter and a bench player.", style="yellow"
            )
            return

        self._pending.append((out_player, in_player))
        self._xi = [
            row for row in self._xi if row.player_id != out_player.player_id
        ]
        self._bench = [
            row
            for row in self._bench
            if row.player_id != in_player.player_id
        ]
        self._selected_out = self._xi[0].player_id if self._xi else ""
        self._selected_in = self._bench[0].player_id if self._bench else ""
        self._rebuild_tables()
        self._sync_controls()
        self._set_status(
            f"Substitution queued: {out_player.label} → {in_player.label}"
        )

    def _remove_last(self) -> None:
        if self._busy or not self._pending:
            return
        self._auto_pause_for_decision()
        out_player, in_player = self._pending.pop()
        self._xi.append(out_player)
        self._bench.append(in_player)
        self._selected_out = out_player.player_id
        self._selected_in = in_player.player_id
        self._rebuild_tables()
        self._sync_controls()
        self._set_status(
            f"Removed substitution: {out_player.label} stays on."
        )

    def _continue(
        self,
        minutes: int,
        *,
        pause_on_events: bool = True,
        from_play: bool = False,
    ) -> None:
        if self._busy:
            return
        if not from_play and self._playing:
            self._pause_playback()
        if self._resume is None:
            self._set_status("Match Day is read-only here.", style="yellow")
            return
        if self._formation not in FORMATIONS:
            self._set_status(
                f"Invalid formation {self._formation!r}: choose one of "
                f"{', '.join(FORMATIONS)}.",
                style="red",
            )
            return
        if self._minute >= 90:
            return

        self._busy = True
        self._sync_controls()
        if not from_play:
            self._set_status(f"Playing {minutes} minute(s)…")
        self.run_worker(
            self._run_segment(
                minutes,
                pause_on_events=pause_on_events,
                from_play=from_play,
            ),
            name="matchday-resume",
            group="matchday",
            exclusive=True,
            exit_on_error=False,
        )

    def _to_half_time(self) -> None:
        remaining = 45 - self._minute
        if remaining <= 0:
            return
        self._continue(max(1, min(MAX_MINUTES, remaining)))

    # ── play / pause ───────────────────────────────────────────────────

    def _toggle_play(self) -> None:
        if self._playing:
            self._pause_playback(status=f"Paused at {self._minute}'")
        else:
            self._start_playback()

    def _start_playback(self) -> None:
        if self._resume is None:
            self._set_status("Match Day is read-only here.", style="yellow")
            return
        if self._formation not in FORMATIONS:
            self._set_status(
                f"Invalid formation {self._formation!r}: choose one of "
                f"{', '.join(FORMATIONS)}.",
                style="red",
            )
            return
        if self._minute >= 90 or self._busy:
            return
        self._playing = True
        self._stop_play_timer()
        self._sync_controls()
        self._set_status(f"Playing · {self._minute}'")
        if self._resync is not None:
            self._busy = True
            self._sync_controls()
            self.run_worker(
                self._start_playback_after_resync(),
                name="matchday-play-sync",
                group="matchday-sync",
                exclusive=True,
                exit_on_error=False,
            )
            return
        self._begin_play_timer()

    def _begin_play_timer(self) -> None:
        self._stop_play_timer()
        if not self._playing:
            return
        self._play_timer = self.set_interval(
            self._play_interval, self._play_tick
        )
        self._play_tick()

    async def _start_playback_after_resync(self) -> None:
        if not self._playing:
            self._busy = False
            self._sync_controls()
            return
        if self._resync is not None:
            try:
                state = await self._resync()
            except Exception:
                state = None
            if state is not None:
                if state.is_finished or state.report is not None:
                    self._stop_play_timer()
                    self._playing = False
                    self._busy = False
                    self._finish(state)
                    return
                if state.status in ("in_play", "live", ""):
                    self._apply_authoritative(
                        state, preserve_decisions=True
                    )
        self._busy = False
        self._sync_controls()
        self._refresh_after_state_change(animate=self._playing)
        if not self._playing:
            return
        self._set_status(f"Playing · {self._minute}'")
        self._begin_play_timer()

    def _play_tick(self) -> None:
        if not self._playing or self._busy:
            return
        if self._minute >= 90:
            self._pause_playback(status=f"Paused at {self._minute}'")
            return
        self._continue(
            self._play_minutes,
            pause_on_events=False,
            from_play=True,
        )

    def _stop_play_timer(self) -> None:
        if self._play_timer is not None:
            self._play_timer.stop()
            self._play_timer = None

    def _pause_playback(self, *, status: str | None = None) -> None:
        self._stop_play_timer()
        was_playing = self._playing
        self._playing = False
        try:
            self.query_one("#matchday-pitch", PitchWidget).settle()
        except NoMatches:
            pass
        if was_playing:
            self._sync_controls()
        if status is not None:
            self._set_status(status)

    def _auto_pause_for_decision(self) -> None:
        if not self._playing:
            return
        self._pause_playback()
        self._set_status(f"Paused at {self._minute}' · change queued")

    async def _run_segment(
        self,
        minutes: int,
        *,
        pause_on_events: bool = True,
        from_play: bool = False,
    ) -> None:
        substitutions = [
            {
                "out_player_id": out_player.player_id,
                "in_player_id": in_player.player_id,
            }
            for out_player, in_player in self._pending
        ]
        expected_minute = self._minute
        try:
            if pause_on_events:
                result = await self._resume(
                    substitutions,
                    self._mentality,
                    self._formation,
                    minutes,
                    expected_minute=expected_minute,
                )
            else:
                result = await self._resume(
                    substitutions,
                    self._mentality,
                    self._formation,
                    minutes,
                    pause_on_events=False,
                    expected_minute=expected_minute,
                )
        except DataSourceError as exc:
            if getattr(exc, "code", "") == "conflict":
                await self._handle_conflict()
                return
            self._fail(exc)
            return
        except Exception as exc:  # keep the screen usable on any failure
            self._fail(exc)
            return

        if result.is_finished or result.report is not None:
            self._stop_play_timer()
            self._playing = False
            self._busy = False
            self._finish(result)
            return

        previous_minute = self._minute
        self._pending.clear()
        self._apply_update(result)
        self._busy = False
        self._refresh_after_state_change(animate=self._playing)
        if self._pending_external:
            self._pending_external = False
            await self.resync_from_server()
            return
        if self._playing:
            stalled = from_play and self._minute <= previous_minute
            if self._minute >= 90 or stalled:
                self._pause_playback(status=f"Paused at {self._minute}'")
            else:
                self._set_status(f"Playing · {self._minute}'")
        else:
            self._set_status(self._pause_message(result))

    async def _handle_conflict(self) -> None:
        """Resync from ``match.state`` after an optimistic-lock conflict."""
        state: MatchDayResult | None = None
        if self._resync is not None:
            try:
                state = await self._resync()
            except DataSourceError as exc:
                self._fail(exc)
                return
            except Exception as exc:
                self._fail(exc)
                return
        if state is None:
            self._fail(
                DataSourceError("match changed; could not resync", code="conflict")
            )
            return
        if state.is_finished or state.report is not None:
            self._stop_play_timer()
            self._playing = False
            self._busy = False
            self._finish(state)
            return
        if state.status == "scheduled":
            self._fail(
                DataSourceError("match has not started", code="conflict")
            )
            return
        self._apply_authoritative(state)
        self._busy = False
        self._refresh_after_state_change(animate=self._playing)
        if self._playing:
            if self._play_timer is None:
                self._play_timer = self.set_interval(
                    self._play_interval, self._play_tick
                )
            self._set_status(f"Resynced · Playing · {self._minute}'")
        else:
            self._set_status(f"Resynced at {self._minute}'")
        if self._pending_external:
            self._pending_external = False
            await self.resync_from_server()

    async def resync_from_server(self, *, finish_hint: bool = False) -> None:
        """Fetch authoritative state (pushed event or reconnect)."""
        if self._resync is None:
            return
        if self._busy:
            self._pending_external = True
            return
        try:
            state = await self._resync()
        except DataSourceError as exc:
            if finish_hint:
                code = getattr(exc, "code", "") or "error"
                self._set_status(
                    f"Could not sync match [{code}]: {exc}", style="red"
                )
            return
        except Exception:
            return
        if state.is_finished or state.report is not None:
            self._stop_play_timer()
            self._playing = False
            self._busy = False
            self._finish(state)
            return
        if state.status not in ("in_play", "live", ""):
            return
        self._apply_authoritative(state)
        self._busy = False
        self._refresh_after_state_change(animate=self._playing)
        if self._playing:
            if self._play_timer is None:
                self._play_timer = self.set_interval(
                    self._play_interval, self._play_tick
                )
            self._set_status(f"Playing · {self._minute}'")
        else:
            self._set_status(f"Synced at {self._minute}'")

    def _fail(self, exc: Exception) -> None:
        code = getattr(exc, "code", "") or "error"
        self._stop_play_timer()
        self._playing = False
        self._busy = False
        self._sync_controls()
        self._set_status(f"Could not continue [{code}]: {exc}", style="red")

    def _apply_authoritative(
        self, result: MatchDayResult, *, preserve_decisions: bool = False
    ) -> None:
        """Apply a full server snapshot, optionally keeping local decisions."""
        pending = list(self._pending)
        formation = self._formation
        mentality = self._mentality
        xi = list(self._xi)
        bench = list(self._bench)
        selected_out = self._selected_out
        selected_in = self._selected_in
        self._pending.clear()
        self._apply_update(result, authoritative=True)
        if preserve_decisions:
            self._pending = pending
            self._formation = formation
            self._mentality = mentality
            if self._controlled_side == "away":
                self._away_formation = formation
                self._away_mentality = mentality
            else:
                self._home_formation = formation
                self._home_mentality = mentality
            if pending:
                self._xi = xi
                self._bench = bench
                self._selected_out = selected_out
                self._selected_in = selected_in
        if self._selected_out not in {
            player.player_id for player in self._xi
        }:
            self._selected_out = self._xi[0].player_id if self._xi else ""
        if self._selected_in not in {
            player.player_id for player in self._bench
        }:
            self._selected_in = self._bench[0].player_id if self._bench else ""

    def _refresh_after_state_change(self, *, animate: bool = False) -> None:
        if self._lineup_dirty:
            self._lineup_dirty = False
            self._rebuild_tables()
        else:
            self._update_pending()
            self._update_header()
        self._sync_controls()
        self._update_scoreboard()
        self._update_events()
        self._update_pitch(animate=animate)
        self._notify_state()

    def _notify_state(self) -> None:
        if self._on_state is not None:
            try:
                self._on_state(self)
            except Exception:
                pass

    def _finish(self, result: MatchDayResult | None) -> None:
        """Stop the clock and hand the finished state to the host panel."""
        if self._finished:
            return
        self._finished = True
        self._stop_play_timer()
        self._playing = False
        self._busy = False
        if self._on_finished is not None:
            self._on_finished(result)  # type: ignore[arg-type]

    def _apply_update(
        self, result: MatchDayResult, *, authoritative: bool = False
    ) -> None:
        side, club_id = self._resolve_side(result)
        if getattr(result, "controlled_side", "") in ("home", "away"):
            self._controlled_side = side
            self._controlled_club_id = club_id
            if club_id:
                self._club_id = club_id
        self._minute = (
            result.minute
            if authoritative
            else (result.minute or self._minute)
        )
        self._home_goals = result.home_goals
        self._away_goals = result.away_goals
        self._subs_left = result.subs_left
        self._subs_used = result.subs_used
        if result.formation:
            self._formation = result.formation
        if result.mentality:
            self._mentality = result.mentality
        if getattr(result, "home_formation", ""):
            self._home_formation = result.home_formation
        if getattr(result, "away_formation", ""):
            self._away_formation = result.away_formation
        if getattr(result, "home_mentality", ""):
            self._home_mentality = result.home_mentality
        if getattr(result, "away_mentality", ""):
            self._away_mentality = result.away_mentality
        if authoritative:
            self._events = (
                list(result.events)
                if result.events
                else list(result.new_events)
            )
        elif result.events:
            self._events = list(result.events)
        elif result.new_events:
            self._events.extend(result.new_events)
        lineage = self._acting_lineup(result)
        if lineage:
            new_xi = list(lineage)
            if new_xi != self._xi:
                self._lineup_dirty = True
            self._xi = new_xi
        if result.bench or authoritative:
            new_bench = list(result.bench)
            if new_bench != self._bench:
                self._lineup_dirty = True
            self._bench = new_bench
        if result.pitch is not None:
            self._pitch = result.pitch

    def _pause_message(self, result: MatchDayResult) -> str:
        kinds = {event.kind for event in result.new_events}
        if "goal" in kinds:
            suffix = " · Goal!"
        elif "red_card" in kinds:
            suffix = " · Red card!"
        elif "injury" in kinds:
            suffix = " · Injury!"
        else:
            suffix = ""
        return f"Paused at {result.minute}'{suffix}"

    def _sync_controls(self) -> None:
        play = self._button("#matchday-play")
        if play is not None:
            label = "Pause" if self._playing else "Play"
            variant = "warning" if self._playing else "success"
            disabled = (
                self._resume is None
                or self._minute >= 90
                or (self._busy and not self._playing)
            )
            if play.label != label:
                play.label = label
            if play.variant != variant:
                play.variant = variant
            if play.disabled != disabled:
                play.disabled = disabled
        locked = self._busy and not self._playing
        sub = self._button("#matchday-sub")
        if sub is not None:
            disabled = locked or not self._xi or not self._bench
            if sub.disabled != disabled:
                sub.disabled = disabled
        remove = self._button("#matchday-remove")
        if remove is not None:
            disabled = locked or not self._pending
            if remove.disabled != disabled:
                remove.disabled = disabled
        for button_id in (
            "matchday-continue-1",
            "matchday-continue-5",
        ):
            button = self._button(f"#{button_id}")
            if button is not None:
                disabled = locked or self._resume is None
                if button.disabled != disabled:
                    button.disabled = disabled
        half = self._button("#matchday-half")
        if half is not None:
            disabled = (
                locked or self._resume is None or self._minute >= 45
            )
            if half.disabled != disabled:
                half.disabled = disabled
        for select_id in ("matchday-formation", "matchday-mentality"):
            try:
                select = self.query_one(f"#{select_id}", Select)
                if select.disabled != locked:
                    select.disabled = locked
            except NoMatches:
                pass

    def _button(self, selector: str) -> Button | None:
        try:
            return self.query_one(selector, Button)
        except NoMatches:
            return None

    # ── events ─────────────────────────────────────────────────────────

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "matchday-play":
            self._toggle_play()
        elif event.button.id == "matchday-sub":
            self._substitute()
        elif event.button.id == "matchday-remove":
            self._remove_last()
        elif event.button.id == "matchday-continue-1":
            self._continue(1)
        elif event.button.id == "matchday-continue-5":
            self._continue(5)
        elif event.button.id == "matchday-half":
            self._to_half_time()

    def action_cancel(self) -> None:
        if self._busy:
            return
        self._finish(None)


__all__ = [
    "DEFAULT_PLAY_INTERVAL",
    "DEFAULT_PLAY_MINUTES",
    "FORMATIONS",
    "MAX_MINUTES",
    "MAX_SUBS",
    "MENTALITIES",
    "MatchDayPanel",
    "MatchDayScreen",
    "ResumeHandler",
    "event_line",
    "render_header",
    "render_scoreboard",
]


# Backwards-compatible alias for callers that still import the old name.
MatchDayScreen = MatchDayPanel
