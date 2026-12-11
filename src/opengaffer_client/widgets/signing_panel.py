"""Transfer signing form for live multiplayer worlds.

The panel is intentionally dumb: it renders the inputs, validates their
shapes and delegates the actual ``transfers.sign`` request (and the subsequent
view refresh) to an application callback. Enabling the Sign button is also the
application's job because only it knows whether the session is logged in and
owns the club seat or the world host lease.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.widgets import Button, Input, Static

from ..money import (
    MILLION_CENTS,
    THOUSAND_CENTS,
    format_millions,
    format_thousands,
)
from ..session import SignResult, SessionError

SignHandler = Callable[..., Awaitable[SignResult]]

SIGN_ERROR_LABELS = {
    "unauthorized": "Not authorized",
    "not_your_club": "Not your club",
    "lease_required": "Host lease required",
    "budget_exceeded": "Budget exceeded",
    "squad_limit": "Squad limit",
    "same_club": "Same club",
    "free_agent_mismatch": "Free agent mismatch",
    "not_found": "Not found",
    "invalid_args": "Invalid input",
    "database_unavailable": "Database unavailable",
    "unavailable": "Server unavailable",
}

DEMO_HINT = "Demo mode: transfer signings need --live."


class SigningPanel(Vertical):
    """Inputs for ``transfers.sign`` plus a status line."""

    def __init__(
        self,
        *,
        on_sign: SignHandler | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._on_sign = on_sign
        self._enabled = False

    def compose(self) -> ComposeResult:
        yield Static("Sign a player", classes="section-heading")
        with Horizontal(id="sign-row-1"):
            yield Input(placeholder="Player id", id="sign-player")
            yield Input(
                placeholder="From club (blank = free agent)",
                id="sign-from",
            )
            yield Input(placeholder="To club", id="sign-to")
        with Horizontal(id="sign-row-2"):
            yield Input(placeholder="Fee (M$)", id="sign-fee")
            yield Input(placeholder="Wage (k$)", id="sign-wage")
            yield Input(placeholder="Years (1-5)", id="sign-years")
            yield Button(
                "Sign",
                id="sign-submit",
                variant="success",
                disabled=True,
            )
        yield Static(DEMO_HINT, id="sign-hint", classes="lobby-status")
        yield Static("", id="sign-status", classes="lobby-status")

    # ── external state ─────────────────────────────────────────────────

    def set_enabled(self, enabled: bool, reason: str) -> None:
        """Enable or disable the action and explain why."""
        self._enabled = enabled and self._on_sign is not None
        try:
            self.query_one("#sign-submit", Button).disabled = not self._enabled
        except NoMatches:
            pass
        self._set_hint(reason)

    @property
    def is_enabled(self) -> bool:
        return self._enabled

    def prefill(
        self,
        *,
        player_id: str,
        player_name: str = "",
        club_id: str | None = None,
        club_name: str | None = None,
        fee_cents: int | None = None,
        wage_cents: int | None = None,
        years: int | None = None,
        to_club_id: str | None = None,
    ) -> None:
        """Fill the form from a scouted player without submitting it.

        ``fee_cents`` is rendered in millions (M$) and ``wage_cents`` in
        thousands (k$), matching the inputs. A free agent leaves the origin
        club blank; a wage of zero also clears the wage so the user supplies
        a positive offer (the server requires one).
        """
        self._set_input("#sign-player", player_id)
        self._set_input("#sign-from", club_id or "")
        if to_club_id is not None:
            self._set_input("#sign-to", to_club_id)
        if fee_cents is not None:
            self._set_input("#sign-fee", _format_cents(fee_cents, MILLION_CENTS))
        if wage_cents is not None:
            self._set_input(
                "#sign-wage",
                _format_cents(wage_cents, THOUSAND_CENTS) if wage_cents else "",
            )
        if years is not None:
            self._set_input("#sign-years", str(years))

        origin = "Free agent" if not club_id else (club_name or club_id)
        label = player_name or player_id
        self._set_status(f"Scouted {label} · {origin}")

    # ── events ─────────────────────────────────────────────────────────

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id != "sign-submit":
            return
        self.run_worker(
            self._submit(),
            name="sign-transfer",
            group="signing",
            exclusive=True,
            exit_on_error=False,
        )

    async def _submit(self) -> None:
        if self._on_sign is None:
            self._set_status(DEMO_HINT, error=True)
            return

        try:
            player_id = self._required("#sign-player", "Player id")
            to_club_id = self._required("#sign-to", "To club")
            fee_cents = self._fee_cents()
            wage_cents = self._wage_cents()
            years = self._years()
        except ValueError as exc:
            self._set_status(str(exc), error=True)
            return

        from_club_id = (
            self.query_one("#sign-from", Input).value.strip() or None
        )

        self._set_status("Signing…")
        try:
            result = await self._on_sign(
                player_id=player_id,
                from_club_id=from_club_id,
                to_club_id=to_club_id,
                fee_cents=fee_cents,
                wage_cents=wage_cents,
                years=years,
            )
        except SessionError as exc:
            self._set_status(_error_text(exc), error=True)
            return
        except Exception as exc:  # keep the app alive on unexpected failures
            self._set_status(f"Signing failed: {exc}", error=True)
            return

        self._set_status(_success_text(result))

    # ── input parsing ──────────────────────────────────────────────────

    def _required(self, selector: str, label: str) -> str:
        value = self.query_one(selector, Input).value.strip()
        if not value:
            raise ValueError(f"{label} is required.")
        return value

    def _fee_cents(self) -> int:
        raw = self.query_one("#sign-fee", Input).value.strip()
        if not raw:
            return 0
        try:
            millions = float(raw)
        except ValueError as exc:
            raise ValueError("Fee must be a number of millions (M$).") from exc
        if millions < 0:
            raise ValueError("Fee cannot be negative.")
        return round(millions * MILLION_CENTS)

    def _wage_cents(self) -> int:
        raw = self.query_one("#sign-wage", Input).value.strip()
        if not raw:
            raise ValueError("Wage is required (thousands of pesos).")
        try:
            thousands = float(raw)
        except ValueError as exc:
            raise ValueError("Wage must be a number of thousands (k$).") from exc
        if thousands <= 0:
            raise ValueError("Wage must be greater than zero.")
        return round(thousands * THOUSAND_CENTS)

    def _years(self) -> int:
        raw = self.query_one("#sign-years", Input).value.strip()
        if not raw:
            raise ValueError("Years is required (1-5).")
        try:
            years = int(raw)
        except ValueError as exc:
            raise ValueError("Years must be a whole number between 1 and 5.") from exc
        if not 1 <= years <= 5:
            raise ValueError("Years must be between 1 and 5.")
        return years

    # ── rendering ──────────────────────────────────────────────────────

    def _set_hint(self, text: str) -> None:
        self._update("#sign-hint", text, style="")

    def _set_status(self, text: str, *, error: bool = False) -> None:
        self._update(
            "#sign-status", text, style="red" if error else "green"
        )

    def _update(self, selector: str, text: str, *, style: str) -> None:
        try:
            self.query_one(selector, Static).update(
                Text(text, style=style) if style else text
            )
        except NoMatches:
            pass

    def _set_input(self, selector: str, value: str) -> None:
        try:
            self.query_one(selector, Input).value = value
        except NoMatches:
            pass


def _format_cents(cents: int, unit: int) -> str:
    """Render cents in ``unit`` without trailing zeros (``15``, not ``15.0``)."""
    value = cents / unit
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return text or "0"


def _success_text(result: SignResult) -> str:
    transfer = result.transfer
    player = transfer.player_name or transfer.player_id or "player"
    origin = (
        "Free agent"
        if not transfer.from_club_id
        else (transfer.from_club_name or transfer.from_club_id)
    )
    destination = transfer.to_club_name or transfer.to_club_id or "club"
    fee = format_millions(transfer.fee_cents / MILLION_CENTS)
    wage = format_thousands(transfer.wage_cents / THOUSAND_CENTS)
    years = result.contract.years_remaining or "?"
    return (
        f"Signed {player}: {origin} → {destination} for {fee} · "
        f"wage {wage} · {years}y"
    )


def _error_text(error: SessionError) -> str:
    label = SIGN_ERROR_LABELS.get(error.code, "Signing failed")
    return f"{label} [{error.code}]: {error.message}"


__all__ = ["SigningPanel"]
