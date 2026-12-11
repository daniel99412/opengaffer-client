"""Squad availability (INJ/SUS) rendering and live parsing."""

from __future__ import annotations

import asyncio
import html
import shlex
import sys

from fake_server import FAKE_LIVE_SERVER
from textual.app import App, ComposeResult
from textual.widgets import TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource, Squad, SquadPlayer
from opengaffer_client.session import SessionClient
from opengaffer_client.widgets.squad_table import SquadTable


class _SquadApp(App[None]):
    def __init__(self, squad: Squad) -> None:
        super().__init__()
        self._squad = squad

    def compose(self) -> ComposeResult:
        yield SquadTable(self._squad)


def _player(
    player_id: str,
    name: str,
    *,
    injured: int = 0,
    banned: int = 0,
) -> SquadPlayer:
    return SquadPlayer(
        name=name,
        position="MF",
        age=24,
        ability=75,
        wage=10,
        contract_until="2y",
        player_id=player_id,
        injured_matches=injured,
        banned_matches=banned,
    )


def test_squad_status_column_shows_inj_sus_and_available() -> None:
    async def scenario() -> None:
        squad = Squad(
            id="c1",
            name="Atlético Cañón",
            players=(
                _player("p1", "Injured", injured=3),
                _player("p2", "Suspended", banned=1),
                _player("p3", "Both", injured=1, banned=2),
                _player("p4", "Ready"),
            ),
        )
        app = _SquadApp(squad)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            table = app.query_one(SquadTable)

            assert len(table.columns) == 7
            assert str(table.get_row_at(0)[6]) == "INJ 3"
            assert str(table.get_row_at(1)[6]) == "SUS 1"
            # Both apply: the longer blocking count wins.
            assert str(table.get_row_at(2)[6]) == "SUS 2"
            assert str(table.get_row_at(3)[6]) == "—"

            # The contract panel still resolves the highlighted player.
            table.move_cursor(row=1)
            await pilot.pause()
            assert table.selected_player.player_id == "p2"

    asyncio.run(scenario())


def test_full_position_names_are_abbreviated_and_sorted() -> None:
    async def scenario() -> None:
        squad = Squad(
            id="c1",
            name="Club",
            players=(
                SquadPlayer(name="Forward", position="forward", ability=90),
                SquadPlayer(name="Keeper", position="goalkeeper", ability=50),
                SquadPlayer(name="Mid", position="midfielder", ability=70),
            ),
        )
        app = _SquadApp(squad)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            table = app.query_one(SquadTable)
            labels = [
                str(table.get_row_at(row)[0]) for row in range(3)
            ]
            assert labels == ["GK", "MF", "FW"]

    asyncio.run(scenario())


def test_live_squad_status_badge_renders_at_100x30() -> None:
    async def scenario() -> None:
        command = shlex.join([sys.executable, "-u", "-c", FAKE_LIVE_SERVER])
        app = OpenGafferApp(
            data_source=LiveDataSource(server_cmd=command),
            auto_connect=False,
            session_client=SessionClient(server_cmd=command),
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()

            table = app.query_one(SquadTable)
            assert str(table.get_row_at(0)[6]) == "INJ 3"
            assert str(table.get_row_at(1)[6]) == "SUS 1"

            app.query_one(TabbedContent).active = "squad"
            await pilot.pause()
            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Status" in screenshot
            assert "INJ 3" in screenshot
            assert "SUS 1" in screenshot

    asyncio.run(scenario())
