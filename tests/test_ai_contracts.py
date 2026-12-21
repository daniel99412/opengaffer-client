import asyncio
import html
import shlex
import sys

from fake_server import FAKE_AI_CONTRACTS_SERVER
from textual.widgets import Button, Input, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource
from opengaffer_client.session import SessionClient
from opengaffer_client.widgets.squad_table import SquadTable
from opengaffer_client.widgets.standings_table import StandingsTable
from opengaffer_client.widgets.status_bar import StatusBar


def _command(tmp_path, mode: str = "ok") -> str:
    state = tmp_path / f"ai-contracts-{mode}.json"
    return shlex.join(
        [
            sys.executable,
            "-u",
            "-c",
            FAKE_AI_CONTRACTS_SERVER,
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


def _finances_body(app: OpenGafferApp) -> str:
    return str(app.query_one("#finances-body", Static).content)


def test_ai_contracts_runs_summarises_and_refreshes(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            # Before the run the loaded club has two contracted players and a
            # $1.6M annual wage bill.
            assert app.query_one(SquadTable).row_count == 2
            assert "$1.6M" in _finances_body(app)

            await _arm_host(pilot, app)
            button = app.query_one("#world-ai-contracts", Button)
            assert button.disabled is False

            await pilot.click("#world-ai-contracts")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-ai-results", Static).content
            )
            assert results == (
                "AI contracts · 1 renewal · 1 release · 1 club · "
                "Top: Juan Pérez $1.1M→$1.2M"
            )

            status = str(app.query_one(StatusBar).content)
            assert "AI contracts · 1 renewal" in status

            # The squad and finances views were refreshed from the new state:
            # the released player left the squad and the wage bill dropped.
            assert app.query_one(SquadTable).row_count == 1
            assert "$1.2M" in _finances_body(app)
            assert "$1.6M" not in _finances_body(app)

            screenshot = _screenshot(app)
            assert "Run AI contracts" in screenshot
            assert "AI contracts · 1 renewal" in screenshot

    asyncio.run(scenario())


def test_ai_contracts_invalid_args_is_reported_without_touching_the_lease(
    tmp_path,
) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "invalid_args"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#world-ai-contracts")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-ai-results", Static).content
            )
            assert "invalid_args" in results
            assert "max_moves" in results

            # A bad argument is not a lease problem: the lease stays owned.
            lease = str(app.query_one("#world-lease", Static).content)
            assert "owner you" in lease
            assert app.query_one("#world-ai-contracts", Button).disabled is False

    asyncio.run(scenario())


def test_ai_contracts_lease_held_refreshes_the_lease(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "lease_held"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#world-ai-contracts")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-ai-results", Static).content
            )
            assert "lease_held" in results
            assert "Lease state refreshed" in results

            lease = str(app.query_one("#world-lease", Static).content)
            assert "s-other" in lease
            assert app.query_one("#world-ai-contracts", Button).disabled is True

    asyncio.run(scenario())


def test_ai_contracts_not_found_keeps_the_app_usable(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "not_found"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#world-ai-contracts")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-ai-results", Static).content
            )
            assert "not_found" in results
            assert "Worlds refreshed" in results

            lease = str(app.query_one("#world-lease", Static).content)
            assert "world or season not found" in lease
            assert app.query_one("#world-ai-contracts", Button).disabled is True

            # The rest of the app is still mounted and populated.
            assert app.query_one(StandingsTable).row_count == 2

    asyncio.run(scenario())


def test_ai_contracts_is_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "lobby"
            await pilot.pause()

            button = app.query_one("#world-ai-contracts", Button)
            assert button.disabled is True

            results = str(
                app.query_one("#world-ai-results", Static).content
            )
            assert "live mode" in results

            screenshot = _screenshot(app)
            assert "Run AI contracts" not in screenshot
            assert "--live" in screenshot

    asyncio.run(scenario())
