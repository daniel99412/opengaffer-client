"""Compact Mexican-peso money formatting for the TUI.

The server speaks cents; the UI speaks pesos. Wages arrive as *thousands* of
pesos (``wage_cents / 100_000``) and transfer fees as *millions* of pesos, so
the helpers below take those magnitudes directly, matching the ``M$``/``k$``
input units.

Examples::

    format_millions(33.8) -> "$33.8M"
    format_thousands(338) -> "$338k"
    format_thousands(3400) -> "$3.4M"
"""

from __future__ import annotations

THOUSAND_CENTS = 100_000
MILLION_CENTS = 100_000_000


def _trim(value: str) -> str:
    """Drop trailing zeros from a fixed-point amount (``15.0`` → ``15``)."""
    return value.rstrip("0").rstrip(".") if "." in value else value


def format_millions(millions: float) -> str:
    """Format a fee in millions of pesos (``33.8`` → ``$33.8M``)."""
    return f"${_trim(f'{float(millions):.1f}')}M"


def format_thousands(thousands: float) -> str:
    """Format a wage in thousands of pesos (``338`` → ``$338k``)."""
    value = float(thousands)
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000:
        return f"{sign}${_trim(f'{value / 1_000:.1f}')}M"
    if value == int(value):
        return f"{sign}${int(value)}k"
    return f"{sign}${_trim(f'{value:.1f}')}k"


def format_wage_cents(cents: int) -> str:
    """Format cents as a wage in thousands (``3_400_000`` → ``$34k``)."""
    return format_thousands((cents or 0) / THOUSAND_CENTS)


__all__ = [
    "MILLION_CENTS",
    "THOUSAND_CENTS",
    "format_millions",
    "format_thousands",
    "format_wage_cents",
]
