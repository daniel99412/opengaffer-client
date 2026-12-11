"""Squad list as a scrollable :class:`~textual.widgets.DataTable`."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from rich.text import Text
from textual.widgets import DataTable

COLUMNS = (
    ("Pos", 3),
    ("Name", None),
    ("Age", 3),
    ("Ability", 7),
    ("Wage", 7),
    ("Contract", 8),
)

POSITION_STYLES = {
    "GK": "yellow",
    "DF": "cyan",
    "MF": "green",
    "FW": "bold red",
}


class SquadTable(DataTable):
    """Renders every player in a club's squad.

    Rows may be demo :class:`~opengaffer_client.demo_data.Player` objects or
    :class:`~opengaffer_client.data_source.SquadPlayer` rows; only attribute
    access is required. Call :meth:`update_rows` to swap the squad in place.
    """

    def __init__(self, squad: Any, **kwargs: object) -> None:
        super().__init__(
            zebra_stripes=True,
            cursor_type="row",
            show_row_labels=False,
            fixed_rows=1,
            **kwargs,
        )
        self._players: tuple[Any, ...] = tuple(
            getattr(squad, "players", squad) or ()
        )

    def on_mount(self) -> None:
        for label, width in COLUMNS:
            self.add_column(label, width=width, key=label.lower())
        self._render(self._players)

    def update_rows(self, players: Iterable[Any]) -> None:
        """Replace the rendered squad, keeping the columns in place."""
        self._players = tuple(players)
        if self.is_mounted:
            self._render(self._players)

    def _render(self, players: tuple[Any, ...]) -> None:
        self.clear()
        for index, player in enumerate(players):
            name = Text(player.name)
            if player.ability >= 85:
                name.stylize("bold")
            age = "—" if player.age is None else str(player.age)
            position = player.position
            self.add_row(
                Text(position, style=POSITION_STYLES.get(position, "")),
                name,
                age,
                str(player.ability),
                f"€{player.wage}k",
                str(player.contract_until),
                key=f"{index}-{player.name}",
            )


__all__ = ["SquadTable"]
