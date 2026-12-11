"""Compact Liguilla bracket for quarter-finals, semi-finals and the final.

The view renders two shapes: the deterministic demo bracket
(:class:`opengaffer_client.demo_data.Bracket`) mounted at compose time, and the
wire-shaped :class:`opengaffer_client.data_source.SeasonBracket` served by
``liguilla.bracket`` in live mode through :meth:`BracketView.show_live`.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Static

if TYPE_CHECKING:
    from ..data_source import BracketTie, SeasonBracket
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


def _live_tie_texts(tie: BracketTie) -> list[Text]:
    """Render one wire-shaped tie: aggregate score plus legs/decision detail."""
    home = _truncate(tie.home)
    away = _truncate(tie.away)

    header = Text()
    header.append(home, style="bold" if tie.winner == tie.home else "")
    header.append(f"  {tie.aggregate_home}–{tie.aggregate_away}  ")
    header.append(away, style="bold" if tie.winner == tie.away else "")
    if tie.has_penalties:
        header.append(
            f"  pens {tie.penalties_home}–{tie.penalties_away}",
            style="dim italic",
        )

    lines = [header]
    detail: list[str] = []
    if tie.legs:
        detail.append(
            "legs "
            + " · ".join(
                f"{leg.home_goals}–{leg.away_goals}" for leg in tie.legs
            )
        )
    if tie.decided_by:
        detail.append(f"({tie.decided_by})")
    if detail:
        lines.append(Text("    " + "  ".join(detail), style="dim"))
    return lines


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

    def _live_widgets(
        self, bracket: SeasonBracket, season_name: str
    ) -> list[Static]:
        title = f"Liguilla {season_name}".strip()
        widgets: list[Static] = [Static(title, classes="bracket-title")]

        if not bracket.rounds:
            widgets.append(
                Static(
                    "No Liguilla bracket is available for this season.",
                    classes="bracket-round",
                )
            )
        for round_ in bracket.rounds:
            widgets.append(
                Static(round_.name or "Round", classes="bracket-round")
            )
            if not round_.ties:
                widgets.append(
                    Static("No ties recorded.", classes="bracket-tie")
                )
            for tie in round_.ties:
                widgets.extend(
                    Static(line, classes="bracket-tie")
                    for line in _live_tie_texts(tie)
                )

        champion = Text("Champion  ", style="bold")
        champion.append(bracket.champion or "—", style="bold green")
        widgets.append(Static(champion, classes="bracket-champion"))
        return widgets

    async def show_live(
        self, bracket: SeasonBracket, season_name: str = ""
    ) -> None:
        """Replace the demo bracket with a server ``liguilla.bracket``."""
        self._season = season_name
        await self.remove_children()
        await self.mount(*self._live_widgets(bracket, season_name))

    async def show_notice(self, message: str) -> None:
        """Replace the demo bracket with a note (used in live mode)."""
        await self.remove_children()
        await self.mount(Static(message, classes="bracket-round"))


__all__ = ["BracketView"]
