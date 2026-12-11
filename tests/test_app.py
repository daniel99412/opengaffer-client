import asyncio
import html
import shlex
import sys

from fake_server import FAKE_SERVER
from textual.widgets import Static, TabbedContent, TabPane

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.demo_data import WORLD
from opengaffer_client.widgets.bracket_view import BracketView
from opengaffer_client.widgets.content_panel import ContentPanel
from opengaffer_client.widgets.squad_table import SquadTable
from opengaffer_client.widgets.standings_table import StandingsTable
from opengaffer_client.widgets.status_bar import StatusBar
from opengaffer_client.widgets.transfer_table import TransferTable

TAB_IDS = ["world", "squad", "tactics", "table", "transfers", "inbox"]


def test_app_starts_on_the_world_tab_with_a_season_summary() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            assert app.query_one(TabbedContent).active == "world"

            panel = app.query_one("#world-summary", ContentPanel)
            body = str(panel.query_one(".panel-body", Static).content)
            assert "Champion" in body
            assert "Top scorers" in body
            assert WORLD.champion in body

    asyncio.run(scenario())


def test_every_section_has_a_tab() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            panes = list(app.query(TabPane))
            assert [pane.id for pane in panes] == TAB_IDS

    asyncio.run(scenario())


def test_standings_table_has_rows() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            table = app.query_one(StandingsTable)
            assert table.row_count == len(WORLD.standings) == 18
            assert len(table.columns) == 10
            assert app.query_one("#table", TabPane).query_one(StandingsTable) is table

    asyncio.run(scenario())


def test_squad_table_has_rows() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            table = app.query_one(SquadTable)
            assert table.row_count == 20
            assert len(table.columns) == 6
            assert app.query_one("#squad", TabPane).query_one(SquadTable) is table

    asyncio.run(scenario())


def test_transfer_table_has_rows() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            table = app.query_one(TransferTable)
            assert table.row_count == len(WORLD.transfers) == 16
            assert len(table.columns) == 4
            assert (
                app.query_one("#transfers", TabPane).query_one(TransferTable) is table
            )

    asyncio.run(scenario())


def test_bracket_view_renders_the_champion() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            bracket = app.query_one(BracketView)
            rendered = "\n".join(
                str(static.content) for static in bracket.query(Static)
            )
            assert WORLD.champion in rendered
            assert "Quarter-finals" in rendered
            assert "Semi-finals" in rendered
            assert "Final" in rendered

    asyncio.run(scenario())


def test_headless_render_contains_the_main_tabs() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            screenshot = html.unescape(app.export_screenshot()).replace("\u00a0", " ")
            for label in ("World", "Table", "Transfers"):
                assert label in screenshot

    asyncio.run(scenario())


def test_app_pings_the_server() -> None:
    async def scenario() -> None:
        command = shlex.join([sys.executable, "-u", "-c", FAKE_SERVER])
        app = OpenGafferApp(server_cmd=command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            status = app.query_one(StatusBar)
            assert "connected" in str(status.content)

            note = app.query_one("#world-note", Static)
            assert "connected" in str(note.content)

    asyncio.run(scenario())


def test_p_binding_pings_the_server() -> None:
    async def scenario() -> None:
        command = shlex.join([sys.executable, "-u", "-c", FAKE_SERVER])
        app = OpenGafferApp(server_cmd=command, auto_connect=False)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await pilot.press("p")
            await app.workers.wait_for_complete()

            status = app.query_one(StatusBar)
            assert "connected" in str(status.content)

    asyncio.run(scenario())
