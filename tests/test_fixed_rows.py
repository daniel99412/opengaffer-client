"""Regression tests for tables that pin their first data row.

Textual 8.2.8 crashes with ``KeyError: None`` when ``fixed_rows > 0`` and the
table is empty, which happens on live refreshes. ``FixedRowsMixin`` keeps the
reactive value bounded by the row count.
"""

from types import SimpleNamespace

from textual.app import App, ComposeResult

from opengaffer_client.widgets.squad_table import SquadTable
from opengaffer_client.widgets.standings_table import StandingsTable
from opengaffer_client.widgets.transfer_table import TransferTable


class TableApp(App[None]):
    def __init__(self, table) -> None:
        super().__init__()
        self._table = table

    def compose(self) -> ComposeResult:
        yield self._table


def _transfer() -> SimpleNamespace:
    return SimpleNamespace(
        player="Ana", from_club="A", to_club="B", fee=20_000_000
    )


def _player() -> SimpleNamespace:
    return SimpleNamespace(
        name="Ana",
        age=25,
        position="GK",
        ability=80,
        wage=3_000_000,
        contract_until=2028,
        injured_matches=0,
        banned_matches=0,
    )


def _standing() -> SimpleNamespace:
    return SimpleNamespace(
        club="A",
        position=1,
        played=1,
        won=1,
        drawn=0,
        lost=0,
        goals_for=2,
        goals_against=0,
        goal_difference=2,
        points=3,
    )


def _exercise(table, row) -> None:
    import asyncio

    async def scenario() -> None:
        app = TableApp(table)
        async with app.run_test(size=(80, 20)) as pilot:
            await pilot.pause()
            assert table.fixed_rows == 0
            table.update_rows([row])
            await pilot.pause()
            assert table.fixed_rows == 1
            table.update_rows([])
            await pilot.pause()
            assert table.fixed_rows == 0

    asyncio.run(scenario())


def test_transfer_table_renders_empty_without_crashing() -> None:
    _exercise(TransferTable([]), _transfer())


def test_squad_table_renders_empty_without_crashing() -> None:
    _exercise(SquadTable([]), _player())


def test_standings_table_renders_empty_without_crashing() -> None:
    _exercise(StandingsTable([]), _standing())
