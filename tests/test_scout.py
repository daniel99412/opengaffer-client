import asyncio
import html
import shlex
import sys

from fake_server import FAKE_SEARCH_SERVER
from textual.widgets import Button, Checkbox, DataTable, Input, Select, Static
from textual.widgets import TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource
from opengaffer_client.widgets.scout_panel import ScoutPanel
from opengaffer_client.widgets.signing_panel import SigningPanel


def _command(mode: str = "ok") -> str:
    args = [sys.executable, "-u", "-c", FAKE_SEARCH_SERVER]
    if mode != "ok":
        args.append(mode)
    return shlex.join(args)


def _app(command: str) -> OpenGafferApp:
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=command),
        auto_connect=False,
        club_id="c1",
    )


async def _boot(pilot, app: OpenGafferApp) -> None:
    await pilot.pause()
    await app.workers.wait_for_complete()


async def _open_scout(pilot, app: OpenGafferApp) -> ScoutPanel:
    app.query_one(TabbedContent).active = "scout"
    await pilot.pause()
    return app.query_one(ScoutPanel)


async def _search(pilot, app: OpenGafferApp) -> None:
    # Textual ignores a click while the button's 0.2 s press animation is
    # active (``Button._on_click`` bails on the ``-active`` class). The fake
    # server answers fast enough that back-to-back searches can land inside
    # that window, silently dropping the click. Wait it out first.
    button = app.query_one("#scout-search", Button)
    while button.has_class("-active"):
        await pilot.pause(0.05)
    assert await pilot.click("#scout-search")
    await app.workers.wait_for_complete()
    await pilot.pause()


def test_live_data_source_searches_and_pages_players() -> None:
    async def scenario() -> None:
        source = LiveDataSource(server_cmd=_command())
        try:
            result = await source.search_players("w1")
            assert result.world_id == "w1"
            assert result.total == 25
            assert len(result.players) == 20

            first = result.players[0]
            assert first.player_id == "p01"
            assert first.name == "Luis Ramírez"
            assert first.position == "forward"
            assert first.ability == 91
            assert first.age == 27
            assert first.club_id == "c2"
            assert first.club_name == "Deportivo Nopal"
            assert first.asking_price_cents == 34_000_000
            assert first.free_agent is False

            by_name = await source.search_players("w1", query="Ramírez")
            assert by_name.total == 1
            assert [row.player_id for row in by_name.players] == ["p01"]

            keepers = await source.search_players("w1", position="goalkeeper")
            assert keepers.total == 5
            assert all(row.position == "goalkeeper" for row in keepers.players)

            strong = await source.search_players("w1", min_ability=85)
            assert strong.total == 3
            assert [row.player_id for row in strong.players] == [
                "p01",
                "p02",
                "p03",
            ]

            young = await source.search_players("w1", max_age=21)
            assert young.total == 4

            free = await source.search_players("w1", free_agents=True)
            assert free.total == 4
            assert all(row.free_agent for row in free.players)
            assert all(row.club_id is None for row in free.players)

            second_page = await source.search_players("w1", limit=10, offset=20)
            assert second_page.total == 25
            assert len(second_page.players) == 5
        finally:
            await source.close()

    asyncio.run(scenario())


def test_scout_renders_rows_and_total() -> None:
    async def scenario() -> None:
        app = _app(_command())
        async with app.run_test(size=(100, 30)) as pilot:
            await _boot(pilot, app)
            panel = await _open_scout(pilot, app)
            assert panel.is_available is True

            await _search(pilot, app)

            table = app.query_one("#scout-table", DataTable)
            assert panel.total == 25
            assert table.row_count == 20
            status = str(app.query_one("#scout-status", Static).content)
            assert "25 players" in status
            assert "showing 1-20" in status
            assert "page 1/2" in status

            names = [
                str(table.get_row_at(index)[0])
                for index in range(table.row_count)
            ]
            assert "Luis Ramírez" in names
            assert "Ana Keeper" in names

    asyncio.run(scenario())


def test_scout_filters_drive_the_search() -> None:
    async def scenario() -> None:
        app = _app(_command())
        async with app.run_test(size=(100, 30)) as pilot:
            await _boot(pilot, app)
            panel = await _open_scout(pilot, app)

            app.query_one("#scout-query", Input).value = "Ramírez"
            await pilot.pause()
            await _search(pilot, app)
            table = app.query_one("#scout-table", DataTable)
            assert panel.total == 1
            assert table.row_count == 1
            assert str(table.get_row_at(0)[0]) == "Luis Ramírez"

            app.query_one("#scout-query", Input).value = ""
            app.query_one("#scout-position", Select).value = "goalkeeper"
            await pilot.pause()
            await _search(pilot, app)
            assert panel.total == 5
            assert table.row_count == 5
            positions = {
                str(table.get_row_at(index)[1])
                for index in range(table.row_count)
            }
            assert positions == {"goalkeeper"}

            app.query_one("#scout-position", Select).value = "any"
            app.query_one("#scout-min-ability", Input).value = "85"
            await pilot.pause()
            await _search(pilot, app)
            assert panel.total == 3

    asyncio.run(scenario())


def test_scout_pages_with_previous_and_next() -> None:
    async def scenario() -> None:
        app = _app(_command())
        async with app.run_test(size=(100, 30)) as pilot:
            await _boot(pilot, app)
            panel = await _open_scout(pilot, app)
            table = app.query_one("#scout-table", DataTable)

            await _search(pilot, app)
            assert panel.offset == 0
            assert app.query_one("#scout-prev", Button).disabled is True
            assert app.query_one("#scout-next", Button).disabled is False

            await pilot.click("#scout-next")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert panel.offset == 20
            assert panel.total == 25
            assert table.row_count == 5
            status = str(app.query_one("#scout-status", Static).content)
            assert "showing 21-25" in status
            assert "page 2/2" in status
            assert app.query_one("#scout-next", Button).disabled is True
            assert app.query_one("#scout-prev", Button).disabled is False

            await pilot.click("#scout-prev")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert panel.offset == 0
            assert table.row_count == 20

    asyncio.run(scenario())


def test_scout_use_in_signing_prefills_the_transfer_form() -> None:
    async def scenario() -> None:
        app = _app(_command())
        async with app.run_test(size=(100, 30)) as pilot:
            await _boot(pilot, app)
            await _open_scout(pilot, app)
            await _search(pilot, app)

            await pilot.click("#scout-use")
            await pilot.pause()

            assert app.query_one(TabbedContent).active == "transfers"
            assert app.query_one("#sign-player", Input).value == "p01"
            assert app.query_one("#sign-from", Input).value == "c2"
            assert app.query_one("#sign-to", Input).value == "c1"
            assert app.query_one("#sign-fee", Input).value == "0.34"
            assert app.query_one("#sign-wage", Input).value == "34"

            status = str(app.query_one("#sign-status", Static).content)
            assert "Luis Ramírez" in status
            assert "Deportivo Nopal" in status

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Sign a player" in screenshot
            assert "Luis Ramírez" in screenshot

    asyncio.run(scenario())


def test_scout_free_agent_toggle_filters_the_market() -> None:
    async def scenario() -> None:
        app = _app(_command())
        async with app.run_test(size=(100, 30)) as pilot:
            await _boot(pilot, app)
            panel = await _open_scout(pilot, app)
            table = app.query_one("#scout-table", DataTable)

            checkbox = app.query_one("#scout-free-agents", Checkbox)
            checkbox.value = True
            await pilot.pause()
            await _search(pilot, app)

            assert panel.total == 4
            assert table.row_count == 4
            clubs = {
                str(table.get_row_at(index)[5])
                for index in range(table.row_count)
            }
            assert clubs == {"Free agent"}

            # A free agent has no origin club, so the signing form stays blank.
            await pilot.click("#scout-use")
            await pilot.pause()
            assert app.query_one("#sign-player", Input).value == "p04"
            assert app.query_one("#sign-from", Input).value == ""
            assert str(
                app.query_one("#sign-status", Static).content
            ).endswith("Free agent")

    asyncio.run(scenario())


def test_scout_search_errors_keep_the_app_usable() -> None:
    async def scenario(mode: str, expected: str) -> None:
        app = _app(_command(mode))
        async with app.run_test(size=(100, 30)) as pilot:
            await _boot(pilot, app)
            await _open_scout(pilot, app)
            await _search(pilot, app)

            status = str(app.query_one("#scout-status", Static).content)
            assert expected in status
            # The rest of the app still loaded and can be used.
            assert app.query_one(ScoutPanel).is_available is True
            app.query_one(TabbedContent).active = "transfers"
            await pilot.pause()
            assert app.query_one(SigningPanel).is_enabled is False

    asyncio.run(scenario("db_down", "Database unavailable [database_unavailable]"))
    asyncio.run(scenario("invalid_args", "Invalid filters [invalid_args]"))
    asyncio.run(scenario("not_found", "Not found [not_found]"))


def test_scout_is_visible_but_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "scout"
            await pilot.pause()

            assert app.query_one("#scout-query", Input).disabled is True
            assert app.query_one("#scout-search", Button).disabled is True
            assert app.query_one("#scout-use", Button).disabled is True
            status = str(app.query_one("#scout-status", Static).content)
            assert "Demo mode" in status
            assert "--live" in status

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Scout" in screenshot
            assert "Demo mode" in screenshot

    asyncio.run(scenario())


def test_scout_renders_at_100x30_without_clipping() -> None:
    async def scenario() -> None:
        app = _app(_command())
        async with app.run_test(size=(100, 30)) as pilot:
            await _boot(pilot, app)
            await _open_scout(pilot, app)
            await _search(pilot, app)

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            for label in (
                "Scout",
                "Name",
                "Min ability",
                "Max age",
                "Free agents",
                "Search",
                "Luis Ramírez",
            ):
                assert label in screenshot

            table = app.query_one("#scout-table", DataTable)
            assert table.region.height > 0
            assert table.region.bottom <= 30

    asyncio.run(scenario())
