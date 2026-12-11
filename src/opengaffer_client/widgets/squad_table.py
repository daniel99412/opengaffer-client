"""Squad list as a scrollable :class:`~textual.widgets.DataTable`."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from rich.text import Text
from textual.widgets import DataTable

from ..money import format_thousands
from .fixed_rows import FixedRowsMixin

COLUMNS = (
    ("Pos", 3),
    ("Name", None),
    ("Age", 3),
    ("Ability", 7),
    ("Wage", 8),
    ("Contract", 8),
    ("Status", 7),
)

POSITION_STYLES = {
    "GK": "yellow",
    "DF": "cyan",
    "MF": "green",
    "FW": "bold red",
}

POSITION_LABELS = {
    "goalkeeper": "GK",
    "gk": "GK",
    "g": "GK",
    "defender": "DF",
    "df": "DF",
    "d": "DF",
    "midfielder": "MF",
    "mf": "MF",
    "m": "MF",
    "forward": "FW",
    "fw": "FW",
    "f": "FW",
    "striker": "FW",
}

POSITION_ORDER = {"GK": 0, "DF": 1, "MF": 2, "FW": 3}


def position_label(value: Any) -> str:
    """Map full position names and abbreviations to ``GK``/``DF``/``MF``/``FW``."""
    text = str(value or "").strip()
    return POSITION_LABELS.get(text.lower(), text[:3].upper() or "—")


class SquadTable(FixedRowsMixin, DataTable):
    """Renders every player in a club's squad.

    Rows may be demo :class:`~opengaffer_client.demo_data.Player` objects or
    :class:`~opengaffer_client.data_source.SquadPlayer` rows; only attribute
    access is required. Call :meth:`update_rows` to swap the squad in place.

    Live rows are keyed by their player id and :attr:`selected_player` returns
    the object under the cursor, so the contract controls always act on the
    highlighted player.
    """

    def __init__(self, squad: Any, **kwargs: object) -> None:
        super().__init__(
            zebra_stripes=True,
            cursor_type="row",
            show_row_labels=False,
            fixed_rows=1,
            **kwargs,
        )
        self._players: tuple[Any, ...] = self._ordered(
            getattr(squad, "players", squad) or ()
        )

    def _ordered(self, players: Iterable[Any]) -> tuple[Any, ...]:
        """Keep goalkeepers first, then defenders, midfielders and forwards."""
        return tuple(
            sorted(
                players,
                key=lambda player: (
                    POSITION_ORDER.get(
                        position_label(getattr(player, "position", "")), 9
                    ),
                    -int(getattr(player, "ability", 0) or 0),
                ),
            )
        )

    def on_mount(self) -> None:
        for label, width in COLUMNS:
            self.add_column(label, width=width, key=label.lower())
        self._render(self._players)

    def update_rows(self, players: Iterable[Any]) -> None:
        """Replace the rendered squad, keeping the columns in place."""
        self._players = self._ordered(players)
        if self.is_mounted:
            self._render(self._players)

    @property
    def selected_player(self) -> Any | None:
        """The player under the cursor, or ``None`` when the squad is empty."""
        row = self.cursor_row
        if row < 0 or row >= len(self._players):
            return None
        return self._players[row]

    def _key(self, index: int, player: Any) -> str:
        player_id = getattr(player, "player_id", "") or ""
        return player_id or f"{index}-{getattr(player, 'name', '')}"

    def _render(self, players: tuple[Any, ...]) -> None:
        self.clear()
        for index, player in enumerate(players):
            name = Text(player.name)
            if player.ability >= 85:
                name.stylize("bold")
            age = "—" if player.age is None else str(player.age)
            label = position_label(player.position)
            self.add_row(
                Text(label, style=POSITION_STYLES.get(label, "")),
                name,
                age,
                str(player.ability),
                format_thousands(player.wage),
                str(player.contract_until),
                availability_text(player),
                key=self._key(index, player),
            )
        self._sync_fixed_rows()


def availability_text(player: Any) -> Text:
    """Render a player's availability for the Status column.

    ``INJ n``/``SUS n`` mark injured/suspended matches; when both apply the
    larger (longer-blocking) count is shown. An available player renders ``—``.
    """
    injured = _count(player, "injured_matches")
    banned = _count(player, "banned_matches")
    if injured and banned:
        if injured >= banned:
            return Text(f"INJ {injured}", style="bold red")
        return Text(f"SUS {banned}", style="bold yellow")
    if injured:
        return Text(f"INJ {injured}", style="bold red")
    if banned:
        return Text(f"SUS {banned}", style="bold yellow")
    return Text("—", style="dim")


def _count(player: Any, field: str) -> int:
    value = getattr(player, field, 0)
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


__all__ = ["SquadTable", "availability_text"]
