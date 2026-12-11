import asyncio
import html
import shlex
import sys

from fake_server import FAKE_ERROR_SERVER, FAKE_LIVE_SERVER, FAKE_SERVER
from textual.widgets import Static, TabbedContent, TabPane

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource
from opengaffer_client.demo_data import WORLD
from opengaffer_client.widgets.bracket_view import BracketView
from opengaffer_client.widgets.content_panel import ContentPanel
from opengaffer_client.widgets.squad_table import SquadTable
from opengaffer_client.widgets.standings_table import StandingsTable
from opengaffer_client.widgets.status_bar import StatusBar
from opengaffer_client.widgets.transfer_table import TransferTable

TAB_IDS = [
    "world",
    "squad",
    "tactics",
    "table",
    "fixtures",
    "history",
    "scout",
    "transfers",
    "finances",
    "inbox",
    "match",
    "lobby",
]


async def _wait_until(predicate, timeout: float = 5.0) -> bool:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if predicate():
            return True
        await asyncio.sleep(0.02)
    return predicate()


class CountingDataSource(LiveDataSource):
    """Live source that records how often the standings are fetched."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.table_calls = 0

    async def table(self, world_id: str, season_id: str):
        self.table_calls += 1
        return await super().table(world_id, season_id)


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
            assert len(table.columns) == 7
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
            for label in ("World", "Table", "History", "Transfers", "Lobby"):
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


def test_live_mode_populates_tables_from_the_server() -> None:
    async def scenario() -> None:
        command = shlex.join([sys.executable, "-u", "-c", FAKE_LIVE_SERVER])
        source = LiveDataSource(server_cmd=command)
        app = OpenGafferApp(
            data_source=source,
            auto_connect=False,
            club_id="c1",
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            table = app.query_one(StandingsTable)
            assert table.row_count == 2

            squad = app.query_one(SquadTable)
            assert squad.row_count == 2

            transfers = app.query_one(TransferTable)
            assert transfers.row_count == 1

            status = app.query_one(StatusBar)
            assert "live" in str(status.content)

            panel = app.query_one("#world-summary", ContentPanel)
            body = str(panel.query_one(".panel-body", Static).content)
            assert "Real Volcán" in body
            assert "Atlético Cañón" in body

    asyncio.run(scenario())


def test_live_mode_renders_champion_and_club_in_screenshot() -> None:
    async def scenario() -> None:
        command = shlex.join([sys.executable, "-u", "-c", FAKE_LIVE_SERVER])
        app = OpenGafferApp(
            data_source=LiveDataSource(server_cmd=command),
            auto_connect=False,
            club_id="c1",
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )

            for label in (
                "World",
                "Squad",
                "Tactics",
                "Table",
                "History",
                "Transfers",
                "Inbox",
            ):
                assert label in screenshot
            assert "Real Volcán" in screenshot
            assert "Atlético Cañón" in screenshot

    asyncio.run(scenario())


def test_live_mode_renders_the_board_line() -> None:
    async def scenario() -> None:
        command = shlex.join([sys.executable, "-u", "-c", FAKE_LIVE_SERVER])
        app = OpenGafferApp(
            data_source=LiveDataSource(server_cmd=command),
            auto_connect=False,
            club_id="c1",
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            board = app.query_one("#world-board", Static)
            assert (
                str(board.content)
                == "Board: title · target 1st · confidence 60 · pending"
            )

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Board: title · target 1st" in screenshot
            assert "confidence 60" in screenshot

    asyncio.run(scenario())


def test_live_board_emphasizes_met_and_failed_statuses() -> None:
    async def scenario(mode: str, status: str, color: str) -> None:
        command = shlex.join(
            [sys.executable, "-u", "-c", FAKE_LIVE_SERVER, mode]
        )
        app = OpenGafferApp(
            data_source=LiveDataSource(server_cmd=command),
            auto_connect=False,
            club_id="c1",
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            content = app.query_one("#world-board", Static).content
            assert status in str(content)
            assert any(color in str(span.style) for span in content.spans)

    for mode, status, color in (
        ("board_met", "met", "green"),
        ("board_failed", "failed", "red"),
    ):
        asyncio.run(scenario(mode, status, color))


def test_live_board_shows_a_dash_for_a_null_objective() -> None:
    async def scenario() -> None:
        command = shlex.join(
            [sys.executable, "-u", "-c", FAKE_LIVE_SERVER, "board_null"]
        )
        app = OpenGafferApp(
            data_source=LiveDataSource(server_cmd=command),
            auto_connect=False,
            club_id="c1",
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            content = app.query_one("#world-board", Static).content
            assert str(content) == "Board: —"
            assert "dim" in str(content.style)

    asyncio.run(scenario())


def test_live_mode_renders_the_liguilla_bracket() -> None:
    async def scenario() -> None:
        command = shlex.join([sys.executable, "-u", "-c", FAKE_LIVE_SERVER])
        app = OpenGafferApp(
            data_source=LiveDataSource(server_cmd=command),
            auto_connect=False,
            club_id="c1",
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            bracket = app.query_one(BracketView)
            rendered = "\n".join(
                str(static.content) for static in bracket.query(Static)
            )
            assert "Real Volcán" in rendered
            assert "Quarter-finals" in rendered
            assert "Semi-finals" in rendered
            assert "Final" in rendered
            assert "Champion" in rendered
            assert "legs 2–0 · 1–0" in rendered
            assert "pens 4–3" in rendered

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Real Volcán" in screenshot
            assert "Quarter-finals" in screenshot
            assert "Final" in screenshot

    asyncio.run(scenario())


def test_live_mode_bracket_not_found_shows_a_notice() -> None:
    async def scenario() -> None:
        command = shlex.join(
            [sys.executable, "-u", "-c", FAKE_LIVE_SERVER, "not_found"]
        )
        app = OpenGafferApp(
            data_source=LiveDataSource(server_cmd=command),
            auto_connect=False,
            club_id="c1",
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            # The rest of the live load still succeeds.
            assert app.query_one(StandingsTable).row_count == 2
            assert app.query_one(SquadTable).row_count == 2

            status = app.query_one(StatusBar)
            assert "live" in str(status.content)
            assert "error" not in str(status.content)

            bracket = app.query_one(BracketView)
            rendered = "\n".join(
                str(static.content) for static in bracket.query(Static)
            )
            assert "no Liguilla bracket" in rendered

    asyncio.run(scenario())


def test_live_error_keeps_demo_data_and_shows_status() -> None:
    async def scenario() -> None:
        command = shlex.join([sys.executable, "-u", "-c", FAKE_ERROR_SERVER])
        app = OpenGafferApp(
            data_source=LiveDataSource(server_cmd=command),
            auto_connect=False,
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            status = app.query_one(StatusBar)
            rendered = str(status.content)
            assert "error" in rendered
            assert "database is down" in rendered

            # Demo data is still mounted, so the UI stays usable.
            assert app.query_one(StandingsTable).row_count == len(
                WORLD.standings
            )
            assert app.query_one(SquadTable).row_count == 20
            assert app.query_one(TransferTable).row_count == len(
                WORLD.transfers
            )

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


def test_live_pushed_round_refreshes_the_table() -> None:
    async def scenario() -> None:
        command = shlex.join(
            [sys.executable, "-u", "-c", FAKE_LIVE_SERVER, "events"]
        )
        source = LiveDataSource(server_cmd=command)
        app = OpenGafferApp(
            data_source=source,
            auto_connect=False,
            club_id="c1",
            event_refresh_interval=0.05,
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            assert await _wait_until(lambda: app._live_world is not None)
            table = app.query_one(StandingsTable)
            assert await _wait_until(
                lambda: table.get_row_at(0)[2] == "18", timeout=5
            )
            assert table.get_row_at(0)[2] == "18"

            status = app.query_one(StatusBar)
            assert await _wait_until(
                lambda: "Round 7 played elsewhere" in str(status.content)
            )
            assert "Round 7 played elsewhere" in str(status.content)

    asyncio.run(scenario())


def test_events_for_another_world_are_ignored() -> None:
    async def scenario() -> None:
        command = shlex.join(
            [
                sys.executable,
                "-u",
                "-c",
                FAKE_LIVE_SERVER,
                "events_other",
            ]
        )
        source = CountingDataSource(server_cmd=command)
        app = OpenGafferApp(
            data_source=source,
            auto_connect=False,
            club_id="c1",
            event_refresh_interval=0.05,
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            assert await _wait_until(lambda: app._live_world is not None)
            await asyncio.sleep(0.3)

            assert source.table_calls == 1
            assert app.query_one(StandingsTable).get_row_at(0)[2] == "17"
            status = app.query_one(StatusBar)
            assert "played elsewhere" not in str(status.content)

    asyncio.run(scenario())


def test_quick_events_are_coalesced_into_one_refresh() -> None:
    async def scenario() -> None:
        command = shlex.join(
            [
                sys.executable,
                "-u",
                "-c",
                FAKE_LIVE_SERVER,
                "events_double",
            ]
        )
        source = CountingDataSource(server_cmd=command)
        app = OpenGafferApp(
            data_source=source,
            auto_connect=False,
            club_id="c1",
            event_refresh_interval=0.1,
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            assert await _wait_until(lambda: app._live_world is not None)
            assert await _wait_until(lambda: source.table_calls >= 2)
            await asyncio.sleep(0.35)
            # Initial load + exactly one coalesced refresh for two events.
            assert source.table_calls == 2

    asyncio.run(scenario())


def test_demo_mode_does_not_start_an_event_consumer() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            assert app._event_worker is None
            assert app._event_flush_task is None
            assert app._pending_events == []

    asyncio.run(scenario())


def test_unmount_cancels_the_event_consumer() -> None:
    async def scenario() -> None:
        command = shlex.join(
            [sys.executable, "-u", "-c", FAKE_LIVE_SERVER, "events"]
        )
        source = LiveDataSource(server_cmd=command)
        app = OpenGafferApp(
            data_source=source,
            auto_connect=False,
            club_id="c1",
            event_refresh_interval=0.05,
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            assert await _wait_until(lambda: app._live_world is not None)
            assert app._event_worker is not None

        assert app._event_worker is None
        assert app._event_flush_task is None
        assert app._pending_events == []

    asyncio.run(scenario())
