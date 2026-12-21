"""Session persistence and host-lease auto-renewal, against the fake server."""

from __future__ import annotations

import asyncio
import shlex
import stat
import sys

from fake_server import FAKE_LIVE_SERVER, FAKE_MULTIPLAYER_SERVER
from textual.widgets import Button, Input, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource
from opengaffer_client.session import SessionClient
from opengaffer_client.state import (
    FILE_MODE,
    clear_session,
    load_preferences,
    load_session,
    save_session,
    state_file,
)
from opengaffer_client.widgets.lobby_pane import LobbyPane


def _multi_command(mode: str = "ok") -> str:
    args = [sys.executable, "-u", "-c", FAKE_MULTIPLAYER_SERVER]
    if mode != "ok":
        args.append(mode)
    return shlex.join(args)


def _live_command() -> str:
    return shlex.join([sys.executable, "-u", "-c", FAKE_LIVE_SERVER])


def _live_app(client: SessionClient) -> OpenGafferApp:
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=_live_command()),
        auto_connect=False,
        session_client=client,
    )


def _demo_app(client: SessionClient) -> OpenGafferApp:
    return OpenGafferApp(auto_connect=False, session_client=client)


async def _login(pilot, app: OpenGafferApp) -> None:
    app.query_one(TabbedContent).active = "lobby"
    await pilot.pause()
    app.query_one("#lobby-name", Input).value = "Memo"
    app.query_one("#lobby-password", Input).value = "password123"
    await pilot.click("#lobby-login")
    await app.workers.wait_for_complete()
    await pilot.pause()


async def _settle(pilot, app: OpenGafferApp) -> None:
    await pilot.pause()
    await app.workers.wait_for_complete()
    await pilot.pause()


# ── session persistence ────────────────────────────────────────────────


def test_resume_success_auto_logs_in_and_shows_status() -> None:
    async def scenario() -> None:
        save_session("tok-resume", "Resumed Player")
        client = SessionClient(server_cmd=_multi_command())
        app = _live_app(client)

        async with app.run_test(size=(100, 30)) as pilot:
            await _settle(pilot, app)

            assert client.is_authenticated
            assert client.session_id == "s-resume"
            auth = app.query_one("#lobby-auth-status", Static)
            assert "Resumed session for Resumed Player" in str(auth.content)

            # A successful resume refreshes the saved state.
            saved = load_session()
            assert saved is not None
            assert saved.token == "tok-resume"
            assert saved.display_name == "Resumed Player"

    asyncio.run(scenario())


def test_invalid_resume_clears_the_file_and_shows_login() -> None:
    async def scenario() -> None:
        save_session("tok-expired", "Ghost")
        client = SessionClient(server_cmd=_multi_command())
        app = _live_app(client)

        async with app.run_test(size=(100, 30)) as pilot:
            await _settle(pilot, app)

            assert not client.is_authenticated
            assert load_session() is None
            prefs = load_preferences()
            assert prefs is not None
            assert prefs.token == ""
            assert prefs.display_name == "Ghost"
            auth = app.query_one("#lobby-auth-status", Static)
            assert "Not logged in" in str(auth.content)
            # The login form is ready to use.
            assert app.query_one("#lobby-login", Button).disabled is False

    asyncio.run(scenario())


def test_successful_login_writes_a_0600_state_file() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_multi_command())
        app = _live_app(client)

        async with app.run_test(size=(100, 30)) as pilot:
            await _settle(pilot, app)
            await _login(pilot, app)

            assert client.is_authenticated
            saved = load_session()
            assert saved is not None
            assert saved.token == "tok-s-memo"
            assert saved.display_name == "Memo"

            path = state_file()
            assert path.exists()
            assert stat.S_IMODE(path.stat().st_mode) == FILE_MODE
            assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700

            # No password ever reaches disk.
            raw = path.read_text(encoding="utf-8")
            assert "password123" not in raw
            assert "password" not in raw

    asyncio.run(scenario())


def test_revoke_deletes_the_state_file() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_multi_command())
        app = _live_app(client)

        async with app.run_test(size=(100, 30)) as pilot:
            await _settle(pilot, app)
            await _login(pilot, app)
            assert state_file().exists()

            app.query_one(TabbedContent).active = "lobby"
            await pilot.pause()
            await pilot.click("#lobby-logout")
            await app.workers.wait_for_complete()
            await pilot.pause()

            assert not client.is_authenticated
            assert load_session() is None
            auth = app.query_one("#lobby-auth-status", Static)
            assert "Logged out" in str(auth.content)

    asyncio.run(scenario())


def test_demo_mode_never_reads_or_writes_the_state_file() -> None:
    async def scenario() -> None:
        save_session("tok-resume", "Resumed Player")
        before = state_file().read_text(encoding="utf-8")

        client = SessionClient(server_cmd=_multi_command())
        app = _demo_app(client)

        async with app.run_test(size=(100, 30)) as pilot:
            await _settle(pilot, app)
            # Demo mode did not resume the saved token.
            assert client.token is None

            await _login(pilot, app)
            assert client.is_authenticated
            # The login did not overwrite the pre-existing file.
            assert state_file().read_text(encoding="utf-8") == before

            app.query_one(TabbedContent).active = "lobby"
            await pilot.pause()
            await pilot.click("#lobby-logout")
            await app.workers.wait_for_complete()
            await pilot.pause()
            # Logout did not delete the pre-existing file either.
            assert state_file().exists()
            assert state_file().read_text(encoding="utf-8") == before

    asyncio.run(scenario())


# ── lease auto-renewal ─────────────────────────────────────────────────


async def _arm_host(pilot, app: OpenGafferApp) -> LobbyPane:
    await _login(pilot, app)
    await pilot.click("#lobby-claim")
    await app.workers.wait_for_complete()
    await pilot.pause()
    return app.query_one(LobbyPane)


def test_lease_auto_renew_success_updates_the_status() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_multi_command())
        app = _live_app(client)

        async with app.run_test(size=(100, 30)) as pilot:
            lobby = await _arm_host(pilot, app)
            assert lobby.lease_owned is True
            assert lobby.lease_renewing is True

            await lobby.renew_lease()

            lease = app.query_one("#lobby-lease", Static)
            text = str(lease.content)
            assert "epoch 1" in text
            assert "owner you" in text
            assert "auto-renewed" in text
            assert lobby.lease_owned is True
            assert lobby.lease_renewing is True

            if not app.query_one("#lobby-tools").display:
                await pilot.click("#lobby-tools-toggle")
                await pilot.pause()
            await pilot.click("#lobby-release")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert lobby.lease_owned is False
            assert lobby.lease_renewing is False
            assert "released" in str(lease.content)

    asyncio.run(scenario())


def test_lease_renewal_failure_clears_the_lease() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_multi_command("renew_fail"))
        app = _live_app(client)

        async with app.run_test(size=(100, 30)) as pilot:
            lobby = await _arm_host(pilot, app)
            assert lobby.lease_owned is True
            assert app.query_one("#lobby-advance", Button).disabled is False

            await lobby.renew_lease()

            assert lobby.lease_owned is False
            assert lobby.lease_renewing is False
            lease = str(app.query_one("#lobby-lease", Static).content)
            assert "Auto-renew failed" in lease
            assert "lease_held" in lease
            assert app.query_one("#lobby-advance", Button).disabled is True

    asyncio.run(scenario())


def test_lease_renewal_unauthorized_clears_the_lease() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_multi_command("renew_unauthorized"))
        app = _live_app(client)

        async with app.run_test(size=(100, 30)) as pilot:
            lobby = await _arm_host(pilot, app)
            await lobby.renew_lease()

            assert lobby.lease_owned is False
            assert lobby.lease_renewing is False
            lease = str(app.query_one("#lobby-lease", Static).content)
            assert "Auto-renew failed" in lease
            assert "unauthorized" in lease

    asyncio.run(scenario())


def test_clear_session_is_idempotent() -> None:
    save_session("tok", "Name")
    assert clear_session() is True
    assert clear_session() is False
    assert load_session() is None


def test_state_keeps_world_club_preferences_and_cleared_token() -> None:
    save_session(
        "tok-1",
        "Memo",
        world_id="w2",
        club_id="c9",
    )
    saved = load_session()
    assert saved is not None
    assert saved.token == "tok-1"
    assert saved.world_id == "w2"
    assert saved.club_id == "c9"

    save_session("", "Memo", world_id="w2", club_id="c9")
    assert load_session() is None
    prefs = load_preferences()
    assert prefs is not None
    assert prefs.token == ""
    assert prefs.display_name == "Memo"
    assert prefs.world_id == "w2"
    assert prefs.club_id == "c9"
