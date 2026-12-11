"""Guard for tables that pin their first data row.

Textual 8.2.8 resolves the fixed row keys with
``self._row_locations.get_key(index) for index in range(self.fixed_rows)``.
With ``fixed_rows > 0`` and an empty table that yields ``None`` and
``render_line`` crashes with ``KeyError: None``. Live refreshes routinely
empty a table (new world, no transfers, an empty standings), so keep
``fixed_rows`` consistent with the number of rows before rendering.
"""

from __future__ import annotations

from typing import Any


class FixedRowsMixin:
    """Keep ``fixed_rows`` bounded by the table's row count."""

    def _sync_fixed_rows(self) -> None:
        """Pin the first row only when there is one."""
        self.fixed_rows = 1 if self.row_count else 0  # type: ignore[attr-defined]

    def render_line(self, y: int) -> Any:
        fixed = getattr(self, "fixed_rows", 0)
        rows = getattr(self, "row_count", 0)
        if fixed > rows:
            self.fixed_rows = rows  # type: ignore[attr-defined]
        return super().render_line(y)  # type: ignore[misc]


__all__ = ["FixedRowsMixin"]
