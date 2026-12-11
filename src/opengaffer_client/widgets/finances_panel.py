"""Read-only club finances panel for ``clubs.finances``.

The panel is passive: the application loads the club's budget and ledger (the
same club the Squad/Tactics tabs use) and calls :meth:`show_finances`. Money is
rendered from cents into compact pesos and the ledger keeps the server's signed
amounts, so expenses read as ``-$8.9M`` and income as ``$1.37M``.
"""

from __future__ import annotations

from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.css.query import NoMatches
from textual.widgets import Static

from ..data_source import ClubFinances, LedgerEntry

DEMO_NOTICE = "Demo mode: club finances need --live."
EMPTY_NOTICE = "Select a club to see its finances."
NO_SEASON_NOTICE = "This world has no season yet. Finances need a season."
NO_ENTRIES_NOTICE = "No ledger entries for this season."

KIND_LABELS = {
    "matchday": "Matchday",
    "wages": "Wages",
    "transfer": "Transfer",
    "prize": "Prize",
    "other": "Other",
}
KIND_ORDER = ("matchday", "wages", "transfer", "prize", "other")
DEFAULT_KIND_LABEL = "Other"


def _trim(value: str) -> str:
    """Drop trailing zeros from a fixed-point amount (``8.90`` → ``8.9``)."""
    return value.rstrip("0").rstrip(".") if "." in value else value


def format_money(cents: int) -> str:
    """Format signed cents as compact pesos (``$1.37M`` / ``-$8.9M``)."""
    pesos = (cents or 0) / 100
    sign = "-" if pesos < 0 else ""
    value = abs(pesos)
    if value >= 1_000_000_000:
        return f"{sign}${_trim(f'{value / 1_000_000_000:.2f}')}B"
    if value >= 1_000_000:
        return f"{sign}${_trim(f'{value / 1_000_000:.2f}')}M"
    if value >= 1_000:
        return f"{sign}${_trim(f'{value / 1_000:.2f}')}K"
    return f"{sign}${value:.0f}"


def _short_date(value: str) -> str:
    """Keep the calendar day from an ISO-8601 timestamp."""
    return value[:10] if len(value) >= 10 else value


def _kind_label(kind: str) -> str:
    label = KIND_LABELS.get(kind)
    if label:
        return label
    fallback = kind.replace("_", " ").strip()
    return fallback[:1].upper() + fallback[1:] if fallback else DEFAULT_KIND_LABEL


def _entry_line(entry: LedgerEntry) -> str:
    date = _short_date(entry.created_at) or "—"
    kind = _kind_label(entry.entry_kind)
    amount = format_money(entry.amount_cents)
    description = entry.description or "—"
    return f"  {date:<10}  {kind:<9} {amount:>10}  {description}"


def render_finances(
    finances: ClubFinances,
    *,
    season_name: str = "",
) -> str:
    """Render a :class:`ClubFinances` payload as the panel body text."""
    totals = finances.totals
    season_label = season_name or finances.season_id or "most recent"
    lines = [
        f"Budget        {format_money(finances.budget_cents)}",
        f"Wage budget   {format_money(finances.wage_budget_cents)}",
        f"Annual wages  {format_money(finances.annual_wage_cents)}",
        "",
        f"Totals · {season_label}",
    ]

    values = [
        f"{KIND_LABELS[kind]} {format_money(getattr(totals, kind))}"
        for kind in KIND_ORDER
    ]
    lines.append("  " + "  ·  ".join(values[:3]))
    lines.append("  " + "  ·  ".join(values[3:]))
    lines.append(f"  Net {format_money(totals.net)}")

    lines.extend(["", f"Recent entries · {len(finances.entries)}"])
    if finances.entries:
        lines.extend(_entry_line(entry) for entry in finances.entries)
    else:
        lines.append(f"  {NO_ENTRIES_NOTICE}")

    return "\n".join(lines)


class FinancesPanel(VerticalScroll):
    """Budget, season totals and the recent ledger for the selected club."""

    def __init__(self, *, enabled: bool = False, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._enabled = enabled

    def compose(self) -> ComposeResult:
        yield Static("Finances", id="finances-title", classes="section-heading")
        yield Static("", id="finances-body", classes="finances-body")
        yield Static("", id="finances-status", classes="lobby-status")

    def on_mount(self) -> None:
        if not self._enabled:
            self.show_disabled()
        else:
            self.show_empty()

    # ── state transitions ──────────────────────────────────────────────

    def show_disabled(self, message: str = DEMO_NOTICE) -> None:
        """Demo mode: keep the tab readable but explain ``--live`` is needed."""
        self._set_title("Finances")
        self._set_body("")
        self._set_status(message, style="yellow")

    def show_empty(self, message: str = EMPTY_NOTICE) -> None:
        """No club/season selected yet: show a clear empty state."""
        self._set_title("Finances")
        self._set_body("")
        self._set_status(message, style="yellow")

    def show_error(self, message: str) -> None:
        """A ``not_found`` / ``database_unavailable`` read failed."""
        self._set_status(message, style="red")

    def show_finances(
        self,
        finances: ClubFinances,
        *,
        club_name: str = "",
        season_name: str = "",
    ) -> None:
        """Render a loaded ``clubs.finances`` payload."""
        title = f"Finances · {club_name}" if club_name else "Finances"
        if season_name:
            title += f" · {season_name}"
        self._set_title(title)
        self._set_body(render_finances(finances, season_name=season_name))
        self._set_status("")

    # ── rendering helpers ──────────────────────────────────────────────

    def _set_title(self, text: str) -> None:
        try:
            self.query_one("#finances-title", Static).update(text)
        except NoMatches:
            return

    def _set_body(self, text: str) -> None:
        try:
            self.query_one("#finances-body", Static).update(text)
        except NoMatches:
            return

    def _set_status(self, text: str, *, style: str = "") -> None:
        try:
            self.query_one("#finances-status", Static).update(
                Text(text, style=style) if style else text
            )
        except NoMatches:
            return


__all__ = [
    "DEMO_NOTICE",
    "EMPTY_NOTICE",
    "FinancesPanel",
    "NO_ENTRIES_NOTICE",
    "NO_SEASON_NOTICE",
    "format_money",
    "render_finances",
]
