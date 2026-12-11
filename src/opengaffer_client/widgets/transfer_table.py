"""Transfer market list as a scrollable :class:`~textual.widgets.DataTable`."""

from __future__ import annotations

from rich.text import Text
from textual.widgets import DataTable

from ..demo_data import Transfer

COLUMNS = (
    ("Player", None),
    ("From", None),
    ("To", None),
    ("Fee", 8),
)


class TransferTable(DataTable):
    """Renders the latest transfer deals."""

    def __init__(self, transfers: tuple[Transfer, ...], **kwargs: object) -> None:
        super().__init__(
            zebra_stripes=True,
            cursor_type="row",
            show_row_labels=False,
            fixed_rows=1,
            **kwargs,
        )
        self._transfers = tuple(transfers)

    def on_mount(self) -> None:
        for label, width in COLUMNS:
            self.add_column(label, width=width, key=label.lower())

        for transfer in self._transfers:
            fee = Text(
                f"€{transfer.fee:.1f}M",
                style="bold green" if transfer.fee >= 15 else "",
            )
            self.add_row(
                transfer.player,
                transfer.from_club,
                transfer.to_club,
                fee,
                key=f"{transfer.player}-{transfer.to_club}",
            )


__all__ = ["TransferTable"]
