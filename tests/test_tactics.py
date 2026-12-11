import asyncio
import html
import shlex
import sys

from fake_server import FAKE_TACTICS_SERVER
from textual.widgets import Button, Input, Select, Static, TabbedContent
from textual.widgets import SelectionList

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource
from opengaffer_client.session import SessionClient
from opengaffer_client.widgets.tactics_panel import TacticsPanel


def _tactics_command(tmp_path, mode: str = "ok") -> str:
    state = tmp_path / f"tactics-state-{mode}.json"
    return shlex.join(
        [sys.executable, "-u", "-c", FAKE_TACTICS_SERVER, mode, str(state)]
    )


def _tactics_app(command: str) -> OpenGafferApp:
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


async def _open_tactics(pilot, app: OpenGafferApp) -> None:
    app.query_one(TabbedContent).active = "tactics"
    await pilot.pause()


def test_tactics_get_returns_defaults_and_preselects_a_best_xi(tmp_path) -> None:
    command = _tactics_command(tmp_path)

    async def scenario() -> None:
        source = LiveDataSource(server_cmd=command)
        try:
            tactics = await source.tactics_get("w1", "c1")
            assert tactics.formation == "4-4-2"
            assert tactics.lineup == ()
            assert tactics.updated_at is None
            assert tactics.is_stored is False
        finally:
            await source.close()

        app = _tactics_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_tactics(pilot, app)

            assert app.query_one("#tactics-formation", Select).value == "4-4-2"
            selected = app.query_one("#tactics-players", SelectionList).selected
            assert len(selected) == 11

            summary = str(app.query_one("#tactics-summary", Static).content)
            assert "11/11" in summary
            assert "goalkeeper" in summary
            assert "Unsaved" in summary

            status = str(app.query_one("#tactics-status", Static).content)
            assert "No saved lineup" in status

            assert app.query_one("#tactics-load", Button).disabled is False
            assert app.query_one("#tactics-save", Button).disabled is False
            assert app.query_one(TacticsPanel).is_valid is True

    asyncio.run(scenario())


def test_tactics_save_persists_the_lineup_and_refreshes_from_the_response(
    tmp_path,
) -> None:
    command = _tactics_command(tmp_path)

    async def scenario() -> None:
        app = _tactics_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

            await _open_tactics(pilot, app)
            chosen = list(
                app.query_one("#tactics-players", SelectionList).selected
            )
            assert len(chosen) == 11

            app.query_one("#tactics-formation", Select).value = "4-3-3"
            await pilot.click("#tactics-save")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(app.query_one("#tactics-status", Static).content)
            assert "Saved" in status
            assert "4-3-3" in status
            assert "11 starters" in status

            panel = app.query_one(TacticsPanel)
            assert panel.is_dirty is False
            assert set(panel.selected_ids()) == set(chosen)

            # A fresh Load round-trips through the server's persisted lineup.
            await pilot.click("#tactics-load")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(app.query_one("#tactics-status", Static).content)
            assert "Loaded saved lineup" in status
            assert "4-3-3" in status
            assert app.query_one("#tactics-formation", Select).value == "4-3-3"
            assert set(panel.selected_ids()) == set(chosen)

    asyncio.run(scenario())


def test_tactics_wrong_starter_count_is_blocked_locally(tmp_path) -> None:
    command = _tactics_command(tmp_path)

    async def scenario() -> None:
        app = _tactics_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_tactics(pilot, app)

            widget = app.query_one("#tactics-players", SelectionList)
            selected = list(widget.selected)
            drop = next(player_id for player_id in selected if player_id != "t01")
            widget.deselect(drop)
            await pilot.pause()

            assert len(widget.selected) == 10
            assert app.query_one("#tactics-save", Button).disabled is True

            summary = str(app.query_one("#tactics-summary", Static).content)
            assert "10/11" in summary

            # Pressing the disabled button must not reach the server.
            app.query_one("#tactics-save", Button).press()
            await app.workers.wait_for_complete()
            await pilot.pause()
            status = str(app.query_one("#tactics-status", Static).content)
            assert "Saved" not in status

    asyncio.run(scenario())


def test_tactics_not_your_club_error_keeps_the_app_usable(tmp_path) -> None:
    command = _tactics_command(tmp_path, "not_your_club")

    async def scenario() -> None:
        app = _tactics_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

            await _open_tactics(pilot, app)
            await pilot.click("#tactics-save")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(app.query_one("#tactics-status", Static).content)
            assert "Not your club" in status
            assert "not_your_club" in status

            # The editor keeps its selection and remains usable.
            assert app.query_one("#tactics-save", Button).disabled is False
            assert len(
                app.query_one("#tactics-players", SelectionList).selected
            ) == 11

    asyncio.run(scenario())


def test_tactics_is_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await _open_tactics(pilot, app)

            assert app.query_one("#tactics-load", Button).disabled is True
            assert app.query_one("#tactics-save", Button).disabled is True
            assert app.query_one("#tactics-formation", Select).disabled is True
            assert (
                app.query_one("#tactics-players", SelectionList).disabled
                is True
            )

            status = str(app.query_one("#tactics-status", Static).content)
            assert "Demo mode" in status
            assert "--live" in status

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Tactics" in screenshot
            assert "Demo mode" in screenshot

    asyncio.run(scenario())


def test_tactics_headless_render_shows_formation_and_save(tmp_path) -> None:
    command = _tactics_command(tmp_path)

    async def scenario() -> None:
        app = _tactics_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_tactics(pilot, app)

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "4-4-2" in screenshot
            assert "Formation" in screenshot or "4-4-2" in screenshot
            assert "Save" in screenshot
            assert "Load" in screenshot

            button = app.query_one("#tactics-save", Button)
            assert button.region.right <= app.size.width
            assert button.region.bottom <= app.size.height

    asyncio.run(scenario())
