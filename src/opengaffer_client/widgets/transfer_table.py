"""Transfer market list as a scrollable :class:`~textual.widgets.DataTable`."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from rich.text import Text
from textual.widgets import DataTable

from ..money import format_millions
from .fixed_rows import FixedRowsMixin

COLUMNS = (
    ("Player", None),
    ("From", None),
    ("To", None),
    ("Fee", 8),
)


class TransferTable(FixedRowsMixin, DataTable):
    """Renders the latest transfer deals.

    Accepts demo :class:`~opengaffer_client.demo_data.Transfer` objects or
    :class:`~opengaffer_client.data_source.TransferDeal` rows. Call
    :meth:`update_rows` to swap the deals in place.
    """

    def __init__(self, transfers: Iterable[Any], **kwargs: object) -> None:
        super().__init__(
            zebra_stripes=True,
            cursor_type="row",
            show_row_labels=False,
            fixed_rows=1,
            **kwargs,
        )
        self._transfers: tuple[Any, ...] = tuple(transfers)

    def on_mount(self) -> None:
        for label, width in COLUMNS:
            self.add_column(label, width=width, key=label.lower())
        self._render(self._transfers)

    def update_rows(self, transfers: Iterable[Any]) -> None:
        """Replace the rendered deals, keeping the columns in place."""
        self._transfers = tuple(transfers)
        if self.is_mounted:
            self._render(self._transfers)

    def _render(self, transfers: tuple[Any, ...]) -> None:
        self.clear()
        for index, transfer in enumerate(transfers):
            fee = Text(
                format_millions(transfer.fee),
                style="bold green" if transfer.fee >= 15 else "",
            )
            self.add_row(
                transfer.player,
                transfer.from_club,
                transfer.to_club,
                fee,
                key=f"{index}-{transfer.player}-{transfer.to_club}",
            )
        self._sync_fixed_rows()


__all__ = ["TransferTable"]
