import asyncio
import html
import shlex
import sys

from fake_server import FAKE_AI_MARKET_SERVER
from textual.widgets import Button, Input, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource
from opengaffer_client.session import SessionClient
from opengaffer_client.widgets.squad_table import SquadTable
from opengaffer_client.widgets.standings_table import StandingsTable
from opengaffer_client.widgets.status_bar import StatusBar
from opengaffer_client.widgets.transfer_table import TransferTable


def _command(tmp_path, mode: str = "ok") -> str:
    state = tmp_path / f"ai-market-{mode}.json"
    return shlex.join(
        [
            sys.executable,
            "-u",
            "-c",
            FAKE_AI_MARKET_SERVER,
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


def test_ai_market_runs_and_refreshes_the_views(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            assert app.query_one(SquadTable).row_count == 1
            assert app.query_one(TransferTable).row_count == 1

            await _arm_host(pilot, app)
            button = app.query_one("#world-ai-market", Button)
            assert button.disabled is False

            await pilot.click("#world-ai-market")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-ai-results", Static).content
            )
            assert "1 AI move" in results
            assert "Atlético Cañón" in results
            assert "Ana Keeper" in results
            assert "free agent" in results
            assert "goalkeeper shortage" in results
            assert "$0M" in results

            status = str(app.query_one(StatusBar).content)
            assert "1 AI move" in status

            # The signing refreshes the squad, market and table reads.
            assert app.query_one(SquadTable).row_count == 2
            assert app.query_one(TransferTable).row_count == 2
            assert app.query_one(StandingsTable).row_count == 2

            screenshot = _screenshot(app)
            assert "Run AI market" in screenshot
            assert "Ana Keeper" in screenshot

    asyncio.run(scenario())


def test_ai_market_reports_when_there_are_no_moves(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "empty"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#world-ai-market")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-ai-results", Static).content
            )
            assert "no moves" in results
            assert "no moves" in str(app.query_one(StatusBar).content)

            # Nothing changed, so the views keep their row counts.
            assert app.query_one(SquadTable).row_count == 1
            assert app.query_one(TransferTable).row_count == 1

    asyncio.run(scenario())


def test_ai_market_lease_held_refreshes_the_lease(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "lease_held"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#world-ai-market")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-ai-results", Static).content
            )
            assert "lease_held" in results
            assert "Lease state refreshed" in results

            lease = str(app.query_one("#world-lease", Static).content)
            assert "s-other" in lease
            assert app.query_one("#world-ai-market", Button).disabled is True

    asyncio.run(scenario())


def test_ai_market_unauthorized_refreshes_the_lease(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "unauthorized"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#world-ai-market")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-ai-results", Static).content
            )
            assert "unauthorized" in results

            lease = str(app.query_one("#world-lease", Static).content)
            assert "none (AI market unauthorized" in lease
            assert app.query_one("#world-ai-market", Button).disabled is True

    asyncio.run(scenario())


def test_ai_market_invalid_args_is_reported_without_touching_the_lease(
    tmp_path,
) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "invalid_args"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#world-ai-market")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-ai-results", Static).content
            )
            assert "invalid_args" in results
            assert "max_moves" in results

            # invalid_args is not a lease problem: the lease stays owned.
            lease = str(app.query_one("#world-lease", Static).content)
            assert "owner you" in lease
            assert app.query_one("#world-ai-market", Button).disabled is False

    asyncio.run(scenario())


def test_ai_market_is_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "lobby"
            await pilot.pause()

            button = app.query_one("#world-ai-market", Button)
            assert button.disabled is True

            results = str(
                app.query_one("#world-ai-results", Static).content
            )
            assert "live mode" in results

            screenshot = _screenshot(app)
            assert "Run AI market" not in screenshot
            assert "--live" in screenshot

    asyncio.run(scenario())
