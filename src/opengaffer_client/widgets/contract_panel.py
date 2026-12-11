"""Contract actions for the highlighted squad player.

The panel is intentionally dumb: it shows the selected player's current wage
and contract length, validates the ``k$``/years inputs and delegates the
``contracts.renew`` / ``contracts.release`` calls (plus the squad/finances
refresh) to an application callback. Only the app knows whether the session is
logged in and owns the club seat or the world host lease.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.widgets import Button, Input, Static

from ..money import THOUSAND_CENTS, format_thousands, format_wage_cents
from ..session import (
    ContractReleaseResult,
    ContractRenewalResult,
    SessionError,
)

RenewHandler = Callable[[str, int, int], Awaitable[ContractRenewalResult]]
ReleaseHandler = Callable[[str], Awaitable[ContractReleaseResult]]

DEMO_HINT = "Demo mode: contract actions need --live."
SELECT_HINT = "Select a player in the squad table."

CONTRACT_ERROR_LABELS = {
    "unauthorized": "Not authorized",
    "not_your_club": "Not your club",
    "lease_required": "Host lease required",
    "budget_exceeded": "Budget exceeded",
    "squad_limit": "Squad limit",
    "not_found": "Not found",
    "invalid_args": "Invalid input",
    "database_unavailable": "Database unavailable",
    "unavailable": "Server unavailable",
}


class ContractPanel(Vertical):
    """Renew/release controls for the player highlighted in the squad table."""

    def __init__(
        self,
        *,
        on_renew: RenewHandler | None = None,
        on_release: ReleaseHandler | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._on_renew = on_renew
        self._on_release = on_release
        self._enabled = False
        self._player: Any | None = None
        self._player_key: str | None = None

    def compose(self) -> ComposeResult:
        yield Static(
            "Contract", id="contract-title", classes="section-heading"
        )
        yield Static(SELECT_HINT, id="contract-info", classes="lobby-status")
        with Horizontal(id="contract-controls"):
            yield Input(placeholder="Wage (k$)", id="contract-wage")
            yield Input(placeholder="Years (1-5)", id="contract-years")
            yield Button(
                "Renew",
                id="contract-renew",
                variant="success",
                disabled=True,
            )
            yield Button(
                "Release",
                id="contract-release",
                variant="error",
                disabled=True,
            )
        yield Static(DEMO_HINT, id="contract-note", classes="lobby-status")
        yield Static("", id="contract-status", classes="lobby-status")

    # ── external state ─────────────────────────────────────────────────

    def set_player(self, player: Any | None) -> None:
        """Show ``player`` and prefill the inputs when the selection changes."""
        self._player = player
        if player is None:
            self._player_key = None
            self._set_text("#contract-info", SELECT_HINT)
            self._set_input("#contract-wage", "")
            self._set_input("#contract-years", "")
            return

        name = getattr(player, "name", "") or "player"
        wage = getattr(player, "wage", 0) or 0
        label = _contract_label(player)
        self._set_text(
            "#contract-info",
            f"{name} · {format_thousands(wage)} · {label}",
        )

        key = _player_id(player) or name
        if key != self._player_key:
            self._player_key = key
            self._set_input("#contract-wage", _input_number(wage))
            years = _years_remaining(player)
            self._set_input("#contract-years", str(years) if years else "")

    def set_enabled(self, enabled: bool, reason: str = "") -> None:
        """Enable or disable both actions and explain why."""
        self._enabled = (
            enabled
            and self._on_renew is not None
            and self._on_release is not None
        )
        for selector in ("#contract-renew", "#contract-release"):
            try:
                self.query_one(selector, Button).disabled = not self._enabled
            except NoMatches:
                pass
        if reason:
            hint = reason
            if self._enabled:
                hint = f"{reason} · new wage in k$ · years 1-5"
            self._set_text("#contract-note", hint)

    @property
    def is_enabled(self) -> bool:
        return self._enabled

    # ── events ─────────────────────────────────────────────────────────

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "contract-renew":
            self.run_worker(
                self._renew(),
                name="contract-renew",
                group="contracts",
                exclusive=True,
                exit_on_error=False,
            )
        elif event.button.id == "contract-release":
            self.run_worker(
                self._release(),
                name="contract-release",
                group="contracts",
                exclusive=True,
                exit_on_error=False,
            )

    async def _renew(self) -> None:
        if not self._enabled or self._on_renew is None:
            self._set_status(DEMO_HINT, error=True)
            return

        player_id = _player_id(self._player)
        if not player_id:
            self._set_status(
                "This squad row has no player id; select a live player.",
                error=True,
            )
            return

        try:
            wage_cents = self._wage_cents()
            years = self._years()
        except ValueError as exc:
            self._set_status(str(exc), error=True)
            return

        self._set_status("Renewing…")
        try:
            result = await self._on_renew(player_id, wage_cents, years)
        except SessionError as exc:
            self._set_status(_error_text(exc), error=True)
            return
        except Exception as exc:  # keep the app alive on unexpected failures
            self._set_status(f"Renew failed: {exc}", error=True)
            return

        contract = result.contract
        wage = format_wage_cents(contract.wage_cents)
        length = contract.years_remaining or years
        self._set_status(
            f"Renewed {_player_name(self._player)} · {wage} · {length}y"
        )

    async def _release(self) -> None:
        if not self._enabled or self._on_release is None:
            self._set_status(DEMO_HINT, error=True)
            return

        player_id = _player_id(self._player)
        if not player_id:
            self._set_status(
                "This squad row has no player id; select a live player.",
                error=True,
            )
            return

        name = _player_name(self._player)
        self._set_status("Releasing…")
        try:
            result = await self._on_release(player_id)
        except SessionError as exc:
            self._set_status(_error_text(exc), error=True)
            return
        except Exception as exc:  # keep the app alive on unexpected failures
            self._set_status(f"Release failed: {exc}", error=True)
            return

        self._set_status(f"Released {name} · squad {result.squad_size}")

    # ── input parsing ──────────────────────────────────────────────────

    def _wage_cents(self) -> int:
        raw = self.query_one("#contract-wage", Input).value.strip()
        if not raw:
            raise ValueError("New wage is required (thousands of pesos).")
        try:
            thousands = float(raw)
        except ValueError as exc:
            raise ValueError("Wage must be a number of thousands (k$).") from exc
        if thousands <= 0:
            raise ValueError("Wage must be greater than zero.")
        return round(thousands * THOUSAND_CENTS)

    def _years(self) -> int:
        raw = self.query_one("#contract-years", Input).value.strip()
        if not raw:
            raise ValueError("Years is required (1-5).")
        try:
            years = int(raw)
        except ValueError as exc:
            raise ValueError(
                "Years must be a whole number between 1 and 5."
            ) from exc
        if not 1 <= years <= 5:
            raise ValueError("Years must be between 1 and 5.")
        return years

    # ── rendering ──────────────────────────────────────────────────────

    def _set_status(self, text: str, *, error: bool = False) -> None:
        self._set_text(
            "#contract-status", text, style="red" if error else "green"
        )

    def _set_text(self, selector: str, text: str, *, style: str = "") -> None:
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


def _player_id(player: Any | None) -> str:
    if player is None:
        return ""
    return str(getattr(player, "player_id", "") or "")


def _player_name(player: Any | None) -> str:
    return str(getattr(player, "name", "") or "player") if player else "player"


def _years_remaining(player: Any) -> int | None:
    until = getattr(player, "contract_until", "")
    if isinstance(until, str):
        text = until.strip().rstrip("y")
        if text.isdigit():
            return int(text)
    return None


def _contract_label(player: Any) -> str:
    years = _years_remaining(player)
    if years is not None:
        return f"{years}y"
    until = getattr(player, "contract_until", "")
    if isinstance(until, int):
        return f"until {until}"
    return str(until) or "—"


def _input_number(value: float) -> str:
    """Render a ``k$`` input value without a useless ``.0`` suffix."""
    number = float(value)
    return str(int(number)) if number == int(number) else f"{number:g}"


def _error_text(error: SessionError) -> str:
    label = CONTRACT_ERROR_LABELS.get(error.code, "Contract action failed")
    return f"{label} [{error.code}]: {error.message}"


__all__ = ["ContractPanel", "DEMO_HINT", "SELECT_HINT"]
