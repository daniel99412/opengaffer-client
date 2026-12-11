"""Squad list as a scrollable :class:`~textual.widgets.DataTable`."""

from __future__ import annotations

from rich.text import Text
from textual.widgets import DataTable

from ..demo_data import Club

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
    """Renders every player in a club's squad."""

    def __init__(self, club: Club, **kwargs: object) -> None:
        super().__init__(
            zebra_stripes=True,
            cursor_type="row",
            show_row_labels=False,
            fixed_rows=1,
            **kwargs,
        )
        self._club = club

    def on_mount(self) -> None:
        for label, width in COLUMNS:
            self.add_column(label, width=width, key=label.lower())

        for player in self._club.players:
            name = Text(player.name)
            if player.ability >= 85:
                name.stylize("bold")
            self.add_row(
                Text(player.position, style=POSITION_STYLES[player.position]),
                name,
                str(player.age),
                str(player.ability),
                f"€{player.wage}k",
                str(player.contract_until),
                key=player.name,
            )


__all__ = ["SquadTable"]
