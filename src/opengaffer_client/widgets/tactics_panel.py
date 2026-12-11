"""Tactics editor for live multiplayer worlds.

The panel renders a formation selector and a toggle list of the selected
club's players, validates the XI locally (exactly 11 starters, at least one
goalkeeper) and delegates the actual ``tactics.get`` / ``tactics.set``
requests to application callbacks. Keeping the request plumbing in the app
lets the panel work against both the read-only data source and the session
client without knowing where either comes from.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.widgets import Button, Select, Static
from textual.widgets import SelectionList
from textual.widgets.selection_list import Selection

from ..data_source import DataSourceError, Tactics
from ..session import SessionError

Loader = Callable[[], Awaitable[Tactics]]
Saver = Callable[[str, list[str]], Awaitable[Tactics]]

FORMATIONS: tuple[str, ...] = (
    "4-4-2",
    "4-3-3",
    "3-5-2",
    "4-2-3-1",
    "5-3-2",
)
DEFAULT_FORMATION = "4-4-2"
STARTERS = 11
GOALKEEPER_POSITIONS = frozenset(
    {"gk", "g", "goalkeeper", "keeper", "portero", "arquero"}
)

DEMO_HINT = "Demo mode: tactics editing needs --live."

TACTICS_ERROR_LABELS = {
    "invalid_args": "Invalid team",
    "not_found": "Not found",
    "unauthorized": "Not authorized",
    "not_your_club": "Not your club",
    "lease_required": "Host lease required",
    "database_unavailable": "Database unavailable",
    "internal": "Server error",
    "unavailable": "Server unavailable",
}


def is_goalkeeper(position: str) -> bool:
    return position.strip().lower() in GOALKEEPER_POSITIONS


class TacticsPanel(Vertical):
    """Formation and starting XI editor for ``tactics.get``/``tactics.set``."""

    def __init__(
        self,
        *,
        loader: Loader | None = None,
        saver: Saver | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._loader = loader
        self._saver = saver
        self._available = False
        self._valid = False
        self._dirty = False
        self._players: tuple[Any, ...] = ()
        self._ids: tuple[str, ...] = ()
        self._positions: dict[str, str] = {}

    # ── compose ────────────────────────────────────────────────────────

    def compose(self) -> ComposeResult:
        yield Static("Tactics", id="tactics-title", classes="section-heading")
        with Horizontal(id="tactics-controls"):
            yield Select(
                [(formation, formation) for formation in FORMATIONS],
                prompt="Formation",
                allow_blank=False,
                value=DEFAULT_FORMATION,
                id="tactics-formation",
            )
            yield Button("Load", id="tactics-load", variant="primary")
            yield Button(
                "Save",
                id="tactics-save",
                variant="success",
                disabled=True,
            )
        yield Static("", id="tactics-summary", classes="lobby-status")
        yield SelectionList(id="tactics-players")
        yield Static("", id="tactics-status", classes="lobby-status")

    def on_mount(self) -> None:
        if self._loader is None:
            self.set_available(False)
            self._set_status(DEMO_HINT)
        else:
            self.set_available(True)
            self._set_status("Loading squad…")

    # ── external state ─────────────────────────────────────────────────

    def set_available(self, available: bool) -> None:
        """Enable/disable the whole editor (demo mode passes ``False``)."""
        self._available = bool(available and self._loader is not None)
        self._sync_controls()
        self._refresh_validation()

    def set_squad(self, players: Any, club_name: str = "") -> None:
        """Replace the selectable players and reset the list."""
        self._players = tuple(players or ())
        self._ids = tuple(
            getattr(player, "player_id", "") or f"player-{index}"
            for index, player in enumerate(self._players)
        )
        self._positions = {
            player_id: str(getattr(player, "position", "") or "")
            for player_id, player in zip(self._ids, self._players)
        }
        if club_name:
            self._set_text("#tactics-title", f"Tactics · {club_name}")
        if self.is_mounted:
            self._rebuild_selections([])
            self._refresh_validation()

    def apply_tactics(
        self,
        tactics: Tactics | None,
        *,
        load_error: str = "",
    ) -> None:
        """Render a stored lineup or preselect the best available XI."""
        formation = (tactics.formation if tactics else "") or DEFAULT_FORMATION
        self._set_formation(formation)

        stored = (
            [player.player_id for player in tactics.lineup if player.player_id]
            if tactics is not None
            else []
        )
        # Remember stored positions so goalkeeper validation still works for
        # lineup rows the current squad read may be missing.
        if tactics is not None:
            for player in tactics.lineup:
                if player.player_id and player.position:
                    self._positions.setdefault(player.player_id, player.position)

        selectable = [pid for pid in stored if pid in self._positions]
        if selectable:
            self._dirty = False
            self._rebuild_selections(selectable)
            self._refresh_validation()
            self._set_status(f"Loaded saved lineup · formation {formation}")
            return

        selected = self._best_xi()
        self._dirty = True
        self._rebuild_selections(selected)
        self._refresh_validation()
        if load_error:
            self._set_status(
                f"Could not load saved lineup: {load_error} — "
                "best XI preselected (unsaved).",
                error=True,
            )
        else:
            self._set_status(
                "No saved lineup — best XI preselected. Save to store it.",
                warning=True,
            )

    # ── selection state ────────────────────────────────────────────────

    @property
    def formation(self) -> str:
        try:
            value = self.query_one("#tactics-formation", Select).value
        except NoMatches:
            return DEFAULT_FORMATION
        return str(value) if value in FORMATIONS else DEFAULT_FORMATION

    @property
    def is_valid(self) -> bool:
        return self._valid

    @property
    def is_dirty(self) -> bool:
        return self._dirty

    def selected_ids(self) -> list[str]:
        try:
            widget = self.query_one("#tactics-players", SelectionList)
        except NoMatches:
            return []
        return [str(value) for value in widget.selected]

    def validation_error(self) -> str:
        """A human-readable reason the XI cannot be saved (empty if valid)."""
        selected = self.selected_ids()
        if len(set(selected)) != STARTERS:
            return (
                f"Pick exactly {STARTERS} starters before saving "
                f"({len(set(selected))} selected)."
            )
        if not self._has_goalkeeper(selected):
            return "Pick at least one goalkeeper before saving."
        return ""

    def _has_goalkeeper(self, selected: list[str]) -> bool:
        return any(
            is_goalkeeper(self._positions.get(player_id, ""))
            for player_id in selected
        )

    def _best_xi(self) -> list[str]:
        """Best goalkeeper first, then the highest ability outfielders."""
        if not self._players:
            return []
        keepers = [
            (index, player)
            for index, player in enumerate(self._players)
            if is_goalkeeper(self._positions.get(self._ids[index], ""))
        ]
        keepers.sort(
            key=lambda item: (
                -int(getattr(item[1], "ability", 0) or 0),
                str(getattr(item[1], "name", "")),
            )
        )
        picks: list[int] = []
        if keepers:
            picks.append(keepers[0][0])
        outfield = [index for index in range(len(self._players)) if index not in picks]
        outfield.sort(
            key=lambda index: (
                -int(getattr(self._players[index], "ability", 0) or 0),
                str(getattr(self._players[index], "name", "")),
            )
        )
        picks.extend(outfield[: max(0, STARTERS - len(picks))])
        return [self._ids[index] for index in picks]

    def _rebuild_selections(self, selected: list[str]) -> None:
        try:
            widget = self.query_one("#tactics-players", SelectionList)
        except NoMatches:
            return

        chosen = set(selected)
        options = []
        for player_id, player in zip(self._ids, self._players):
            position = str(getattr(player, "position", "") or "")
            name = str(getattr(player, "name", "") or player_id)
            ability = int(getattr(player, "ability", 0) or 0)
            prompt = f"{position:<3} {name}  · {ability}"
            options.append(
                Selection(prompt, player_id, initial_state=player_id in chosen)
            )

        with widget.prevent(SelectionList.SelectedChanged):
            widget.clear_options()
            widget.add_options(options)

    # ── events ─────────────────────────────────────────────────────────

    def on_selection_list_selected_changed(
        self, _event: SelectionList.SelectedChanged
    ) -> None:
        if not self._available:
            return
        self._dirty = True
        self._refresh_validation()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "tactics-load":
            self.run_worker(
                self._load(),
                name="tactics-load",
                group="tactics",
                exclusive=True,
                exit_on_error=False,
            )
        elif event.button.id == "tactics-save":
            self.run_worker(
                self._save(),
                name="tactics-save",
                group="tactics",
                exclusive=True,
                exit_on_error=False,
            )

    async def _load(self) -> None:
        if self._loader is None:
            self._set_status(DEMO_HINT, error=True)
            return

        self._set_status("Loading saved lineup…")
        try:
            tactics = await self._loader()
        except SessionError as exc:
            self._set_status(_error_text(exc), error=True)
            return
        except DataSourceError as exc:
            self._set_status(f"Could not load tactics: {exc}", error=True)
            return
        except Exception as exc:  # keep the app alive on unexpected failures
            self._set_status(f"Could not load tactics: {exc}", error=True)
            return

        self.apply_tactics(tactics)

    async def _save(self) -> None:
        if self._saver is None:
            self._set_status(DEMO_HINT, error=True)
            return

        error = self.validation_error()
        if error:
            self._set_status(error, error=True)
            return

        formation = self.formation
        player_ids = self.selected_ids()
        self._set_status("Saving lineup…")
        try:
            result = await self._saver(formation, player_ids)
        except SessionError as exc:
            self._set_status(_error_text(exc), error=True)
            return
        except DataSourceError as exc:
            self._set_status(f"Save failed: {exc}", error=True)
            return
        except Exception as exc:  # keep the app alive on unexpected failures
            self._set_status(f"Save failed: {exc}", error=True)
            return

        if result.lineup:
            self.apply_tactics(result)
        else:
            self._set_formation(result.formation or formation)
            self._dirty = False
            self._refresh_validation()
        self._set_status(
            f"Saved · formation {self.formation} · {STARTERS} starters"
        )

    # ── rendering helpers ──────────────────────────────────────────────

    def _refresh_validation(self) -> None:
        selected = self.selected_ids()
        count = len(set(selected))
        has_keeper = self._has_goalkeeper(selected)
        self._valid = count == STARTERS and has_keeper

        if count == 0:
            summary = "No starters selected"
        elif count != STARTERS:
            summary = f"{count}/{STARTERS} starters"
            if not has_keeper:
                summary += " · no goalkeeper"
        elif not has_keeper:
            summary = f"{STARTERS}/{STARTERS} starters · no goalkeeper"
        else:
            summary = f"{STARTERS}/{STARTERS} starters · goalkeeper ✓"

        if self._dirty and selected:
            summary = f"Unsaved · {summary}"
        style = "green" if self._valid and not self._dirty else "yellow"
        self._set_text("#tactics-summary", summary, style=style)
        self._sync_controls()

    def _sync_controls(self) -> None:
        try:
            self.query_one("#tactics-load", Button).disabled = not self._available
            self.query_one("#tactics-save", Button).disabled = not (
                self._available and self._saver is not None and self._valid
            )
            self.query_one("#tactics-formation", Select).disabled = not (
                self._available
            )
            self.query_one("#tactics-players", SelectionList).disabled = not (
                self._available
            )
        except NoMatches:
            return

    def _set_formation(self, formation: str) -> None:
        value = formation if formation in FORMATIONS else DEFAULT_FORMATION
        try:
            self.query_one("#tactics-formation", Select).value = value
        except NoMatches:
            pass

    def _set_status(
        self,
        text: str,
        *,
        error: bool = False,
        warning: bool = False,
    ) -> None:
        style = "red" if error else ("yellow" if warning else "")
        self._set_text("#tactics-status", text, style=style)

    def _set_text(self, selector: str, text: str, *, style: str = "") -> None:
        try:
            self.query_one(selector, Static).update(
                Text(text, style=style) if style else text
            )
        except NoMatches:
            return


def _error_text(error: SessionError) -> str:
    label = TACTICS_ERROR_LABELS.get(error.code, "Tactics update failed")
    return f"{label} [{error.code}]: {error.message}"


__all__ = [
    "DEFAULT_FORMATION",
    "DEMO_HINT",
    "FORMATIONS",
    "TacticsPanel",
    "is_goalkeeper",
]
