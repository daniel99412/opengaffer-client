import asyncio
import html
import shlex
import sys

from fake_server import FAKE_OFFSEASON_SERVER
from textual.widgets import Button, Input, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource
from opengaffer_client.session import SessionClient
from opengaffer_client.widgets.content_panel import ContentPanel
from opengaffer_client.widgets.standings_table import StandingsTable
from opengaffer_client.widgets.status_bar import StatusBar


def _command(tmp_path, mode: str = "ok") -> str:
    state = tmp_path / f"offseason-{mode}.json"
    return shlex.join(
        [
            sys.executable,
            "-u",
            "-c",
            FAKE_OFFSEASON_SERVER,
            mode,
            str(state),
        ]
    )


def _app(command: str) -> OpenGafferApp:
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=command),
        auto_connect=False,
        club_id="c1",
        session_client=SessionClient(server_cmd=command),
    )


async def _login(pilot, app: OpenGafferApp) -> None:
    app.query_one(TabbedContent).active = "lobby"
    await pilot.pause()
    app.query_one("#lobby-name", Input).value = "Memo"
    app.query_one("#lobby-password", Input).value = "password123"
    await pilot.click("#lobby-login")
    await app.workers.wait_for_complete()
    await pilot.pause()


async def _arm_host(pilot, app: OpenGafferApp) -> None:
    await _login(pilot, app)
    app.query_one(TabbedContent).active = "world"
    await pilot.pause()
    if not app.query_one("#world-tools").display:
        await pilot.click("#world-tools-toggle")
        await pilot.pause()
    await app.workers.wait_for_complete()
    await pilot.pause()


def _screenshot(app: OpenGafferApp) -> str:
    return html.unescape(app.export_screenshot()).replace("\u00a0", " ")


def _panel_title(app: OpenGafferApp) -> str:
    return str(
        app.query_one("#world-summary", ContentPanel)
        .query_one(".panel-title", Static)
        .content
    )


def _panel_body(app: OpenGafferApp) -> str:
    return str(
        app.query_one("#world-summary", ContentPanel)
        .query_one(".panel-body", Static)
        .content
    )


def test_offseason_rolls_into_the_next_season(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            # Login auto-acquires the free host lease, arming the button.
            await _login(pilot, app)
            app.query_one(TabbedContent).active = "world"
            await pilot.pause()
            button = app.query_one("#world-offseason", Button)
            assert button.disabled is False
            if not app.query_one("#world-tools").display:
                await pilot.click("#world-tools-toggle")
                await pilot.pause()

            await pilot.click("#world-offseason")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-offseason-results", Static).content
            )
            for token in (
                "Offseason complete",
                "2027-28",
                "28 fixtures",
                "Real Volcán",
                "1 expired",
                "1 renewed",
                "1 youth",
                "Juan Pérez",
                "80→83",
                "+3",
            ):
                assert token in results

            status = str(app.query_one(StatusBar).content)
            assert "Offseason complete" in status
            assert "Real Volcán" in status
            assert "2027-28" in status

            # The app reloaded the season list and selected the new season.
            assert app._season_id == "s2"
            assert "2027-28" in _panel_title(app)
            assert "Matches 0" in _panel_body(app)

            table = app.query_one(StandingsTable)
            assert table.row_count == 2
            assert str(table.get_row_at(0)[2]) == "0"

            screenshot = _screenshot(app)
            assert "Run offseason" in screenshot
            assert "Offseason complete" in screenshot
            assert "2027-28" in screenshot

    asyncio.run(scenario())


def test_world_board_line_refreshes_after_offseason(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            board = str(app.query_one("#world-board", Static).content)
            assert (
                board
                == "Board: survive · target 8th · confidence 40 · pending"
            )
            assert "Board: survive · target 8th" in _screenshot(app)

            await _arm_host(pilot, app)
            await pilot.click("#world-offseason")
            await app.workers.wait_for_complete()
            await pilot.pause()

            board = str(app.query_one("#world-board", Static).content)
            assert (
                board
                == "Board: title · target 1st · confidence 75 · pending"
            )

    asyncio.run(scenario())


def test_offseason_reports_a_season_that_is_not_finished(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "season_not_finished"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#world-offseason")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-offseason-results", Static).content
            )
            assert "Season not finished" in results
            assert "Start matchday" in results

            # The failure is not a lease problem: everything stays armed.
            lease = str(app.query_one("#world-lease", Static).content)
            assert "owner you" in lease
            assert app.query_one("#world-offseason", Button).disabled is False

            assert "Season not finished" in _screenshot(app)

    asyncio.run(scenario())


def test_offseason_lease_held_refreshes_the_lease(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "lease_held"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#world-offseason")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-offseason-results", Static).content
            )
            assert "lease_held" in results
            assert "Lease state refreshed" in results

            lease = str(app.query_one("#world-lease", Static).content)
            assert "s-other" in lease
            assert app.query_one("#world-offseason", Button).disabled is True

    asyncio.run(scenario())


def test_offseason_unauthorized_refreshes_the_lease(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "unauthorized"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#world-offseason")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-offseason-results", Static).content
            )
            assert "unauthorized" in results

            lease = str(app.query_one("#world-lease", Static).content)
            assert "none (offseason unauthorized" in lease
            assert app.query_one("#world-offseason", Button).disabled is True

    asyncio.run(scenario())


def test_offseason_not_found_refreshes_the_lease(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "not_found"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#world-offseason")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-offseason-results", Static).content
            )
            assert "not_found" in results
            assert "Worlds refreshed" in results

            lease = str(app.query_one("#world-lease", Static).content)
            assert "none (offseason unauthorized" in lease
            assert app.query_one("#world-offseason", Button).disabled is True

    asyncio.run(scenario())


def test_offseason_is_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "lobby"
            await pilot.pause()

            button = app.query_one("#world-offseason", Button)
            assert button.disabled is True

            results = str(
                app.query_one("#world-offseason-results", Static).content
            )
            assert "live mode" in results

            screenshot = _screenshot(app)
            assert "Run offseason" not in screenshot
            assert "--live" in screenshot

    asyncio.run(scenario())
