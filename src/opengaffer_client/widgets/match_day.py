"""Match Day modal: a live clock with decisions at every pause.

The screen opens from the Fixtures tab with the kickoff :class:`MatchDayState`
the server returned for ``match.start``. Each **Continue** plays a short clock
segment; the server may auto-pause early on a goal, red card or injury, so the
clock, score and events are refreshed in place. Formation, mentality and up to
three substitutions can be changed before any segment and are sent with the
next resume. When the server answers ``finished`` the screen closes and the
host renders the full report in the Match tab.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.screen import ModalScreen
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
    formation: str, mentality: str, subs_left: int, pending: int
) -> str:
    remaining = max(0, subs_left - pending)
    return (
        f"Your XI · Formation {formation} · Mentality {mentality} · "
        f"Subs left {remaining} (max {MAX_SUBS})"
    )


class MatchDayScreen(ModalScreen[MatchDayResult | None]):
    """The live Match Day screen."""

    BINDINGS = [("escape", "cancel", "Close")]

    def __init__(
        self,
        state: MatchDayState,
        *,
        club_id: str = "",
        resume: ResumeHandler | None = None,
        play_interval: float | None = None,
        play_minutes: int = DEFAULT_PLAY_MINUTES,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._state = state
        self._club_id = club_id or state.home_club_id
        self._resume = resume
        self._xi: list[MatchLineupPlayer] = []
        self._bench: list[MatchLineupPlayer] = []
        self._pending: list[tuple[MatchLineupPlayer, MatchLineupPlayer]] = []
        self._events: list[MatchEvent] = []
        self._minute = 0
        self._home_goals = 0
        self._away_goals = 0
        self._subs_left = MAX_SUBS
        self._formation = "4-4-2"
        self._mentality = "balanced"
        self._selected_out = ""
        self._selected_in = ""
        self._busy = False
        self._pitch: MatchPitch | None = None
        self._playing = False
        self._play_timer: Timer | None = None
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

    # ── state ──────────────────────────────────────────────────────────

    def _load_state(self, state: MatchDayState | MatchDayResult) -> None:
        self._minute = int(getattr(state, "minute", 0) or 0)
        self._home_goals = int(getattr(state, "home_goals", 0) or 0)
        self._away_goals = int(getattr(state, "away_goals", 0) or 0)
        self._subs_left = int(getattr(state, "subs_left", MAX_SUBS))
        self._formation = getattr(state, "formation", "") or "4-4-2"
        self._mentality = getattr(state, "mentality", "") or "balanced"
        pitch = getattr(state, "pitch", None)
        if pitch is not None:
            self._pitch = pitch
        lineage = state.lineup_for(self._club_id)
        if lineage:
            self._xi = list(lineage)
        bench = getattr(state, "bench", ())
        if bench:
            self._bench = list(bench)
        events = getattr(state, "events", ())
        if events:
            self._events = list(events)
        elif getattr(state, "new_events", ()):
            self._events.extend(state.new_events)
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
                yield Button("Cancel", id="matchday-cancel", compact=True)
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

    def on_unmount(self) -> None:
        self._stop_play_timer()

    # ── rendering ──────────────────────────────────────────────────────

    def _header_text(self) -> str:
        return render_header(
            self._formation,
            self._mentality,
            self._subs_left,
            len(self._pending),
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
                f"{self._away_goals} {self._away_club_name}"
            )
        except NoMatches:
            pass

    def _update_header(self) -> None:
        try:
            self.query_one("#matchday-header", Static).update(
                self._header_text()
            )
        except NoMatches:
            pass

    def _update_events(self) -> None:
        try:
            self.query_one("#matchday-events", Static).update(
                self._events_text()
            )
        except NoMatches:
            pass

    def _update_pitch(self, *, animate: bool = False) -> None:
        try:
            self.query_one("#matchday-pitch-caption", Static).update(
                self._pitch_caption()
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
                Text(text, style=style) if style else text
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
                self._pending_text()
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
        self._play_timer = self.set_interval(
            self._play_interval, self._play_tick
        )
        self._play_tick()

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
        try:
            if pause_on_events:
                result = await self._resume(
                    substitutions, self._mentality, self._formation, minutes
                )
            else:
                result = await self._resume(
                    substitutions,
                    self._mentality,
                    self._formation,
                    minutes,
                    pause_on_events=False,
                )
        except DataSourceError as exc:
            self._fail(exc)
            return
        except Exception as exc:  # keep the screen usable on any failure
            self._fail(exc)
            return

        if result.is_finished or result.report is not None:
            self._stop_play_timer()
            self._playing = False
            self.dismiss(result)
            return

        previous_minute = self._minute
        self._pending.clear()
        self._apply_update(result)
        self._busy = False
        self._rebuild_tables()
        self._sync_controls()
        self._update_scoreboard()
        self._update_events()
        self._update_pitch(animate=self._playing)
        if self._playing:
            stalled = from_play and self._minute <= previous_minute
            if self._minute >= 90 or stalled:
                self._pause_playback(status=f"Paused at {self._minute}'")
            else:
                self._set_status(f"Playing · {self._minute}'")
        else:
            self._set_status(self._pause_message(result))

    def _fail(self, exc: Exception) -> None:
        code = getattr(exc, "code", "") or "error"
        self._stop_play_timer()
        self._playing = False
        self._busy = False
        self._sync_controls()
        self._set_status(f"Could not continue [{code}]: {exc}", style="red")

    def _apply_update(self, result: MatchDayResult) -> None:
        self._minute = result.minute or self._minute
        self._home_goals = result.home_goals
        self._away_goals = result.away_goals
        self._subs_left = result.subs_left
        if result.formation:
            self._formation = result.formation
        if result.mentality:
            self._mentality = result.mentality
        if result.events:
            self._events = list(result.events)
        elif result.new_events:
            self._events.extend(result.new_events)
        lineage = result.lineup_for(self._club_id)
        if lineage:
            self._xi = list(lineage)
        if result.bench:
            self._bench = list(result.bench)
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
            play.label = "Pause" if self._playing else "Play"
            play.variant = "warning" if self._playing else "success"
            play.disabled = (
                self._resume is None
                or self._minute >= 90
                or (self._busy and not self._playing)
            )
        sub = self._button("#matchday-sub")
        if sub is not None:
            sub.disabled = self._busy or not self._xi or not self._bench
        remove = self._button("#matchday-remove")
        if remove is not None:
            remove.disabled = self._busy or not self._pending
        for button_id in (
            "matchday-continue-1",
            "matchday-continue-5",
        ):
            button = self._button(f"#{button_id}")
            if button is not None:
                button.disabled = self._busy or self._resume is None
        half = self._button("#matchday-half")
        if half is not None:
            half.disabled = (
                self._busy or self._resume is None or self._minute >= 45
            )
        cancel = self._button("#matchday-cancel")
        if cancel is not None:
            cancel.disabled = self._busy
        for select_id in ("matchday-formation", "matchday-mentality"):
            try:
                self.query_one(f"#{select_id}", Select).disabled = self._busy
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
        elif event.button.id == "matchday-cancel":
            self.action_cancel()

    def action_cancel(self) -> None:
        if self._busy:
            return
        self._stop_play_timer()
        self._playing = False
        self.dismiss(None)


__all__ = [
    "DEFAULT_PLAY_INTERVAL",
    "DEFAULT_PLAY_MINUTES",
    "FORMATIONS",
    "MAX_MINUTES",
    "MAX_SUBS",
    "MENTALITIES",
    "MatchDayScreen",
    "ResumeHandler",
    "event_line",
    "render_header",
    "render_scoreboard",
]
