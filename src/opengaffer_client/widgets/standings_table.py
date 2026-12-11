"""League standings as a scrollable :class:`~textual.widgets.DataTable`."""

from __future__ import annotations

from rich.text import Text
from textual.widgets import DataTable

from ..demo_data import Standing

COLUMNS = (
    ("Pos", 3),
    ("Club", None),
    ("P", 3),
    ("W", 3),
    ("D", 3),
    ("L", 3),
    ("GF", 3),
    ("GA", 3),
    ("GD", 4),
    ("Pts", 4),
)


class StandingsTable(DataTable):
    """Renders one :class:`Standing` per row."""

    def __init__(self, standings: tuple[Standing, ...], **kwargs: object) -> None:
        super().__init__(
            zebra_stripes=True,
            cursor_type="row",
            show_row_labels=False,
            fixed_rows=1,
            **kwargs,
        )
        self._standings = tuple(standings)

    def on_mount(self) -> None:
        for label, width in COLUMNS:
            self.add_column(label, width=width, key=label.lower())

        qualifier_cutoff = 4
        relegation_cutoff = len(self._standings) - 2
        for row in self._standings:
            club = Text(row.club)
            if row.position <= qualifier_cutoff:
                club.stylize("bold green")
            elif row.position >= relegation_cutoff:
                club.stylize("dim")

            difference = Text(
                f"{row.goal_difference:+d}",
                style="green" if row.goal_difference > 0 else (
                    "red" if row.goal_difference < 0 else "dim"
                ),
            )
            self.add_row(
                str(row.position),
                club,
                str(row.played),
                str(row.won),
                str(row.drawn),
                str(row.lost),
                str(row.goals_for),
                str(row.goals_against),
                difference,
                Text(str(row.points), style="bold"),
                key=row.club,
            )


__all__ = ["StandingsTable"]
