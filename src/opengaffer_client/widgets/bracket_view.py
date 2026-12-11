"""Compact Liguilla bracket for quarter-finals, semi-finals and the final."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Static

if TYPE_CHECKING:
    from ..demo_data import Bracket, Tie

NAME_WIDTH = 15


def _truncate(text: str, width: int = NAME_WIDTH) -> str:
    return text if len(text) <= width else f"{text[: width - 1]}…"


def _tie_text(tie: Tie) -> Text:
    home = _truncate(tie.home)
    away = _truncate(tie.away)

    line = Text()
    line.append(home, style="bold" if tie.winner == tie.home else "")
    line.append(f"  {tie.home_total}–{tie.away_total}  ")
    line.append(away, style="bold" if tie.winner == tie.away else "")
    if tie.penalties:
        line.append("  pens", style="dim italic")
    return line


class BracketView(Vertical):
    """Vertical bracket grouped by round, ending with the champion."""

    def __init__(
        self,
        bracket: Bracket,
        season: str = "",
        **kwargs: object,
    ) -> None:
        super().__init__(**kwargs)
        self._bracket = bracket
        self._season = season

    def compose(self) -> ComposeResult:
        title = f"Liguilla {self._season}".strip()
        yield Static(title, classes="bracket-title")

        rounds: tuple[tuple[str, Iterable[Tie]], ...] = (
            ("Quarter-finals", self._bracket.quarterfinals),
            ("Semi-finals", self._bracket.semifinals),
            ("Final", (self._bracket.final,)),
        )
        for label, ties in rounds:
            yield Static(label, classes="bracket-round")
            for tie in ties:
                yield Static(_tie_text(tie), classes="bracket-tie")

        champion = Text("Champion  ", style="bold")
        champion.append(self._bracket.champion, style="bold green")
        yield Static(champion, classes="bracket-champion")

    async def show_notice(self, message: str) -> None:
        """Replace the demo bracket with a note (used in live mode)."""
        await self.remove_children()
        await self.mount(Static(message, classes="bracket-round"))


__all__ = ["BracketView"]
