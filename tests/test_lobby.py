import asyncio
import html
import shlex
import sys

from fake_server import FAKE_ERROR_SERVER, FAKE_MULTIPLAYER_SERVER
from textual.widgets import DataTable, Input, Select, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.session import SessionClient
from opengaffer_client.widgets.standings_table import StandingsTable


def _command() -> str:
    return shlex.join([sys.executable, "-u", "-c", FAKE_MULTIPLAYER_SERVER])


async def _login(pilot, app: OpenGafferApp) -> None:
    app.query_one(TabbedContent).active = "lobby"
    await pilot.pause()
    app.query_one("#lobby-name", Input).value = "Memo"
    app.query_one("#lobby-password", Input).value = "password123"
    await pilot.click("#lobby-login")
    await app.workers.wait_for_complete()
    await pilot.pause()


def test_lobby_login_stores_token_and_populates_seats() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = OpenGafferApp(auto_connect=False, session_client=client)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()

            auth = app.query_one("#lobby-auth-status", Static)
            assert "Not logged in" in str(auth.content)

            await _login(pilot, app)

            assert client.is_authenticated
            assert client.token is not None
            assert client.session_id == "s-memo"
            assert "Logged in as Memo" in str(auth.content)

            select = app.query_one("#lobby-world", Select)
            assert select.value == "w1"

            table = app.query_one("#lobby-seats", DataTable)
            assert table.row_count == 2

        # Leaving the app clears the in-memory token.
        assert client.token is None

    asyncio.run(scenario())


def test_lobby_claim_success() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = OpenGafferApp(auto_connect=False, session_client=client)

        async with app.run_test(size=(100, 30)) as pilot:
            await _login(pilot, app)

            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = app.query_one("#lobby-claim-status", Static)
            assert "Claimed c1" in str(status.content)
            assert "version 2" in str(status.content)
            assert "human" in str(status.content)

    asyncio.run(scenario())


def test_lobby_claim_conflict_shows_details() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = OpenGafferApp(auto_connect=False, session_client=client)

        async with app.run_test(size=(100, 30)) as pilot:
            await _login(pilot, app)

            # Row 1 is already managed by another session on the fake server.
            app.query_one("#lobby-seats", DataTable).move_cursor(row=1)
            await pilot.pause()
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

            conflict = str(
                app.query_one("#lobby-claim-status", Static).content
            )
            assert "Claim conflicted" in conflict
            assert "version 2" in conflict
            assert "s-other" in conflict

    asyncio.run(scenario())


def test_lobby_host_acquire_and_release() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = OpenGafferApp(auto_connect=False, session_client=client)

        async with app.run_test(size=(100, 30)) as pilot:
            await _login(pilot, app)
            lease = app.query_one("#lobby-lease", Static)

            await pilot.click("#lobby-acquire")
            await app.workers.wait_for_complete()
            await pilot.pause()
            text = str(lease.content)
            assert "epoch 1" in text
            assert "owner you" in text

            await pilot.click("#lobby-release")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert "none (released)" in str(lease.content)

    asyncio.run(scenario())


def test_lobby_server_error_keeps_the_app_usable() -> None:
    async def scenario() -> None:
        command = shlex.join([sys.executable, "-u", "-c", FAKE_ERROR_SERVER])
        client = SessionClient(server_cmd=command)
        app = OpenGafferApp(auto_connect=False, session_client=client)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "lobby"
            await pilot.pause()
            app.query_one("#lobby-name", Input).value = "Memo"
            app.query_one("#lobby-password", Input).value = "password123"

            await pilot.click("#lobby-login")
            await app.workers.wait_for_complete()
            await pilot.pause()

            auth = app.query_one("#lobby-auth-status", Static)
            rendered = str(auth.content)
            assert "Login failed" in rendered
            assert "unavailable" in rendered
            assert "database is down" in rendered
            assert client.token is None

            # The demo tabs are still mounted and usable.
            assert app.query_one(StandingsTable).row_count == 18

    asyncio.run(scenario())


def test_lobby_requires_login_and_renders_its_labels() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = OpenGafferApp(auto_connect=False, session_client=client)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "lobby"
            await pilot.pause()

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            for label in (
                "Lobby",
                "Multiplayer lobby",
                "Create session",
                "Claim selected seat",
                "Host lease",
                "Not logged in",
            ):
                assert label in screenshot

            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

            auth = app.query_one("#lobby-auth-status", Static)
            assert "Not logged in. Create a session first." in str(auth.content)
            assert client.token is None

    asyncio.run(scenario())
