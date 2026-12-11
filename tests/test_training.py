import asyncio
import html
import shlex
import sys

from fake_server import FAKE_TRAIN_SERVER
from textual.widgets import Button, Input, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource
from opengaffer_client.session import SessionClient
from opengaffer_client.widgets.squad_table import SquadTable
from opengaffer_client.widgets.status_bar import StatusBar


def _command(tmp_path, mode: str = "ok") -> str:
    state = tmp_path / f"training-{mode}.json"
    return shlex.join(
        [
            sys.executable,
            "-u",
            "-c",
            FAKE_TRAIN_SERVER,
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
    await pilot.click("#lobby-acquire")
    await app.workers.wait_for_complete()
    await pilot.pause()


def _screenshot(app: OpenGafferApp) -> str:
    return html.unescape(app.export_screenshot()).replace("\u00a0", " ")


def _abilities(app: OpenGafferApp) -> list[str]:
    table = app.query_one(SquadTable)
    return [
        str(table.get_row_at(index)[3]) for index in range(table.row_count)
    ]


def test_train_week_shows_the_summary_and_refreshes_the_squad(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            assert "80" in _abilities(app)

            await _arm_host(pilot, app)
            button = app.query_one("#lobby-train", Button)
            assert button.disabled is False

            await pilot.click("#lobby-train")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#lobby-advance-results", Static).content
            )
            for token in (
                "Training week 3",
                "2 players",
                "1 improved",
                "0 declined",
                "Top: Juan Pérez 80→83",
            ):
                assert token in results

            status = str(app.query_one(StatusBar).content)
            assert "Training week 3" in status
            assert "1 improved" in status
            assert "0 declined" in status
            assert "80→83" in status

            # The squad read is refreshed after a successful cycle.
            abilities = _abilities(app)
            assert "83" in abilities
            assert "80" not in abilities
            assert button.disabled is False

            # The 100x30 headless render includes the control and summary.
            screenshot = _screenshot(app)
            assert "Train week" in screenshot
            assert "Training week 3" in screenshot
            assert "Juan Pérez" in screenshot
            assert "80→83" in screenshot

    asyncio.run(scenario())


def test_train_week_reports_an_already_trained_week(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "conflict"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#lobby-train")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#lobby-advance-results", Static).content
            )
            assert "already trained" in results
            assert "Training week 3" in results

            # A conflict is not a lease problem: the app stays usable.
            lease = str(app.query_one("#lobby-lease", Static).content)
            assert "owner you" in lease
            assert app.query_one("#lobby-train", Button).disabled is False

    asyncio.run(scenario())


def test_train_week_needs_a_played_round(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "no_rounds"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#lobby-train")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#lobby-advance-results", Static).content
            )
            assert "at least one played round" in results
            assert "Advance round" in results

            # invalid_args is not a lease problem: the app stays usable.
            lease = str(app.query_one("#lobby-lease", Static).content)
            assert "owner you" in lease
            assert app.query_one("#lobby-train", Button).disabled is False

    asyncio.run(scenario())


def test_train_week_lease_held_refreshes_the_lease(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "lease_held"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#lobby-train")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#lobby-advance-results", Static).content
            )
            assert "lease_held" in results
            assert "Lease state refreshed" in results

            lease = str(app.query_one("#lobby-lease", Static).content)
            assert "s-other" in lease
            assert app.query_one("#lobby-train", Button).disabled is True

    asyncio.run(scenario())


def test_train_week_unauthorized_refreshes_the_lease(tmp_path) -> None:
    async def scenario() -> None:
        app = _app(_command(tmp_path, "unauthorized"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            await _arm_host(pilot, app)
            await pilot.click("#lobby-train")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#lobby-advance-results", Static).content
            )
            assert "unauthorized" in results

            lease = str(app.query_one("#lobby-lease", Static).content)
            assert "none (training unauthorized" in lease
            assert app.query_one("#lobby-train", Button).disabled is True

    asyncio.run(scenario())


def test_train_week_is_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "lobby"
            await pilot.pause()

            button = app.query_one("#lobby-train", Button)
            assert button.disabled is True

            results = str(
                app.query_one("#lobby-advance-results", Static).content
            )
            assert "live mode" in results

            screenshot = _screenshot(app)
            assert "Train week" in screenshot
            assert "live mode" in screenshot

    asyncio.run(scenario())
