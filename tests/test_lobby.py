import asyncio
import html
import shlex
import sys

import pytest
from fake_server import (
    FAKE_ADVANCE_SERVER,
    FAKE_CREATE_SERVER,
    FAKE_ERROR_SERVER,
    FAKE_MULTIPLAYER_SERVER,
)
from textual.widgets import (
    Button,
    DataTable,
    Input,
    Select,
    Static,
    TabbedContent,
)

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource
from opengaffer_client.session import SessionClient
from opengaffer_client.state import load_session, state_file
from opengaffer_client.widgets.content_panel import ContentPanel
from opengaffer_client.widgets.standings_table import StandingsTable
from opengaffer_client.widgets.status_bar import StatusBar


def _command() -> str:
    return shlex.join([sys.executable, "-u", "-c", FAKE_MULTIPLAYER_SERVER])


def _advance_command(tmp_path, mode: str = "advance") -> str:
    state = tmp_path / f"state-{mode}.json"
    return shlex.join(
        [
            sys.executable,
            "-u",
            "-c",
            FAKE_ADVANCE_SERVER,
            mode,
            str(state),
        ]
    )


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
                "Advance round",
                "Not logged in",
            ):
                assert label in screenshot

            # Demo mode has no live season or host lease: advancing is disabled.
            assert app.query_one("#lobby-advance", Button).disabled is True
            advice = str(
                app.query_one("#lobby-advance-status", Static).content
            )
            assert "live mode" in advice

            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

            auth = app.query_one("#lobby-auth-status", Static)
            assert "Not logged in. Create a session first." in str(auth.content)
            assert client.token is None

    asyncio.run(scenario())


def test_acquire_without_login_points_to_the_login_form() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "lobby"
            await pilot.pause()

            await pilot.click("#lobby-acquire")
            await pilot.pause()

            lease = str(app.query_one("#lobby-lease", Static).content)
            assert "log in first" in lease.lower()

    asyncio.run(scenario())


def _advance_app(command: str) -> OpenGafferApp:
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=command),
        auto_connect=False,
        session_client=SessionClient(server_cmd=command),
    )


async def _arm_host(pilot, app: OpenGafferApp) -> None:
    await _login(pilot, app)
    await pilot.click("#lobby-acquire")
    await app.workers.wait_for_complete()
    await pilot.pause()


def test_lobby_advance_plays_a_round_and_updates_the_view(tmp_path) -> None:
    async def scenario() -> None:
        command = _advance_command(tmp_path)
        app = _advance_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            table = app.query_one(StandingsTable)
            assert table.row_count == 2

            await _arm_host(pilot, app)
            advance = app.query_one("#lobby-advance", Button)
            assert advance.disabled is False

            await pilot.click("#lobby-advance")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#lobby-advance-results", Static).content
            )
            assert "Real Volcán" in results
            assert "Deportivo Nopal" in results
            assert "2–1" in results
            assert "digest" in results

            advance_status = str(
                app.query_one("#lobby-advance-status", Static).content
            )
            assert "Round 1 played" in advance_status

            # The status bar reports the played matchday too.
            assert "Round 1 played" in str(
                app.query_one(StatusBar).content
            )

            # The table was refreshed from the live source.
            first = table.get_row_at(0)
            assert str(first[2]) == "1"

            # The season summary was refreshed too.
            body = str(
                app.query_one("#world-summary", ContentPanel)
                .query_one(".panel-body", Static)
                .content
            )
            assert "Matches 1" in body

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Advance round" in screenshot
            assert "Real Volcán" in screenshot
            assert "2–1" in screenshot

    asyncio.run(scenario())


def test_lobby_advance_season_complete_disables_the_action(tmp_path) -> None:
    async def scenario() -> None:
        command = _advance_command(tmp_path, "season_complete")
        app = _advance_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _arm_host(pilot, app)

            advance = app.query_one("#lobby-advance", Button)
            assert advance.disabled is False

            await pilot.click("#lobby-advance")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(
                app.query_one("#lobby-advance-status", Static).content
            )
            assert "Season complete" in status
            assert app.query_one("#lobby-advance", Button).disabled is True

    asyncio.run(scenario())


def test_lobby_advance_lease_held_refreshes_the_lease(tmp_path) -> None:
    async def scenario() -> None:
        command = _advance_command(tmp_path, "lease_held")
        app = _advance_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _arm_host(pilot, app)

            await pilot.click("#lobby-advance")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(
                app.query_one("#lobby-advance-status", Static).content
            )
            assert "lease_held" in status
            lease = str(app.query_one("#lobby-lease", Static).content)
            assert "s-other" in lease
            assert app.query_one("#lobby-advance", Button).disabled is True

    asyncio.run(scenario())


def test_lobby_advance_unauthorized_refreshes_the_lease(tmp_path) -> None:
    async def scenario() -> None:
        command = _advance_command(tmp_path, "unauthorized")
        app = _advance_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _arm_host(pilot, app)

            await pilot.click("#lobby-advance")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(
                app.query_one("#lobby-advance-status", Static).content
            )
            assert "unauthorized" in status
            lease = str(app.query_one("#lobby-lease", Static).content)
            assert "none (advance unauthorized" in lease
            assert app.query_one("#lobby-advance", Button).disabled is True

    asyncio.run(scenario())


def _create_command(tmp_path, mode: str = "ok") -> str:
    state = tmp_path / f"create-state-{mode}.json"
    return shlex.join(
        [
            sys.executable,
            "-u",
            "-c",
            FAKE_CREATE_SERVER,
            mode,
            str(state),
        ]
    )


def _create_app(command: str) -> OpenGafferApp:
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=command),
        auto_connect=False,
        session_client=SessionClient(server_cmd=command),
    )


async def _start_new_game(
    pilot, app: OpenGafferApp, name: str = "Liga Nueva", seed: str = "42"
) -> None:
    app.query_one("#lobby-new-name", Input).value = name
    app.query_one("#lobby-new-seed", Input).value = seed
    await pilot.click("#lobby-create")
    await app.workers.wait_for_complete()
    await pilot.pause()


def test_lobby_create_world_refreshes_selects_and_shows_the_lease(
    tmp_path,
) -> None:
    async def scenario() -> None:
        command = _create_command(tmp_path)
        app = _create_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            # Not logged in yet: the new-game control stays disabled.
            assert app.query_one("#lobby-create", Button).disabled is True

            await _login(pilot, app)
            assert app.query_one("#lobby-create", Button).disabled is False
            await _start_new_game(pilot, app)

            created = str(
                app.query_one("#lobby-create-result", Static).content
            )
            assert "Created Liga Nueva" in created
            assert "world w2" in created
            assert "season s2" in created
            assert "18 clubs" in created
            assert "360 players" in created
            assert "306 fixtures" in created
            assert "18 seats" in created
            assert "24 free agents" in created
            assert "host epoch 1" in created

            # The world list refreshed and the new world is selected.
            select = app.query_one("#lobby-world", Select)
            assert select.value == "w2"
            assert app.query_one("#lobby-seats", DataTable).row_count == 2

            # The session owns the lease granted at creation.
            lease = str(app.query_one("#lobby-lease", Static).content)
            assert "epoch 1" in lease
            assert "owner you" in lease
            assert "granted when the world was created" in lease

            # The season, table and summary were loaded for the new world.
            table = app.query_one(StandingsTable)
            assert table.row_count == 2
            assert str(table.get_row_at(0)[1]) == "Atlético Cañón"

            body = str(
                app.query_one("#world-summary", ContentPanel)
                .query_one(".panel-body", Static)
                .content
            )
            assert "Matches 0" in body

            assert "New game" in str(
                app.query_one(StatusBar).content
            )

            # The 100x30 headless render carries the control and the result.
            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "New game" in screenshot
            assert "Create world" in screenshot
            assert "306 fixtures" in screenshot

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "mode",
    [
        "invalid_args",
        "unauthorized",
        "catalog_missing",
        "catalog_invalid",
        "database",
    ],
)
def test_lobby_create_world_errors_keep_the_app_usable(
    tmp_path, mode: str
) -> None:
    async def scenario() -> None:
        command = _create_command(tmp_path, mode)
        app = _create_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)

            await _start_new_game(pilot, app)

            result = str(
                app.query_one("#lobby-create-result", Static).content
            )
            assert "Create failed" in result
            assert mode in result

            # The app stays logged in and the control is usable again.
            assert app.query_one("#lobby-create", Button).disabled is False
            assert "Logged in as Memo" in str(
                app.query_one("#lobby-auth-status", Static).content
            )
            assert app.query_one(StandingsTable).row_count == 2

    asyncio.run(scenario())


def test_lobby_new_game_is_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = OpenGafferApp(auto_connect=False, session_client=client)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "lobby"
            await pilot.pause()

            assert app.query_one("#lobby-create", Button).disabled is True
            status = str(
                app.query_one("#lobby-create-status", Static).content
            )
            assert "live mode" in status

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "New game" in screenshot
            assert "Create world" in screenshot

    asyncio.run(scenario())


# ── join with an invite ────────────────────────────────────────────────


def _join_command(tmp_path, mode: str = "ok") -> str:
    state = tmp_path / f"join-state-{mode}.json"
    return shlex.join(
        [
            sys.executable,
            "-u",
            "-c",
            FAKE_CREATE_SERVER,
            mode,
            str(state),
        ]
    )


def _join_app(command: str) -> OpenGafferApp:
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=command),
        auto_connect=False,
        session_client=SessionClient(server_cmd=command),
    )


async def _settle(pilot, app: OpenGafferApp) -> None:
    await pilot.pause()
    await app.workers.wait_for_complete()
    await pilot.pause()


async def _fill_join(
    pilot,
    app: OpenGafferApp,
    code: str = "invite-code-1",
    name: str = "Memo",
    password: str = "password123",
) -> None:
    app.query_one(TabbedContent).active = "lobby"
    await pilot.pause()
    app.query_one("#lobby-invite-input", Input).value = code
    app.query_one("#lobby-join-name", Input).value = name
    app.query_one("#lobby-join-password", Input).value = password
    await pilot.click("#lobby-join")
    await app.workers.wait_for_complete()
    await pilot.pause()


def test_lobby_join_logged_out_persists_token_and_loads_the_world(
    tmp_path,
) -> None:
    async def scenario() -> None:
        command = _join_command(tmp_path)
        client = SessionClient(server_cmd=command)
        app = OpenGafferApp(
            data_source=LiveDataSource(server_cmd=command),
            auto_connect=False,
            session_client=client,
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await _settle(pilot, app)

            await _fill_join(pilot, app)

            assert client.is_authenticated
            assert client.token == "tok-s-memo"
            assert client.session_id == "s-memo"

            saved = load_session()
            assert saved is not None
            assert saved.token == "tok-s-memo"
            assert saved.display_name == "Memo"
            assert state_file().exists()

            status = str(
                app.query_one("#lobby-join-status", Static).content
            )
            assert "Joined Copa Invitación" in status
            assert "manager" in status

            auth = str(app.query_one("#lobby-auth-status", Static).content)
            assert "Logged in as Memo" in auth

            # The joined world is selected and its seats refreshed.
            assert app.query_one("#lobby-world", Select).value == "w2"
            assert app.query_one("#lobby-seats", DataTable).row_count == 2

            # Its views were loaded (the new world has no played matches).
            body = str(
                app.query_one("#world-summary", ContentPanel)
                .query_one(".panel-body", Static)
                .content
            )
            assert "Matches 0" in body
            assert "Joined Copa Invitación" in str(
                app.query_one(StatusBar).content
            )

            # 100x30 render keeps the join controls and their status visible.
            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Join world" in screenshot
            assert "invite-code-1" in screenshot
            assert "Joined Copa Invitación" in screenshot

    asyncio.run(scenario())


def test_lobby_join_logged_in_adds_the_world_without_a_new_token(
    tmp_path,
) -> None:
    async def scenario() -> None:
        command = _join_command(tmp_path)
        client = SessionClient(server_cmd=command)
        app = OpenGafferApp(
            data_source=LiveDataSource(server_cmd=command),
            auto_connect=False,
            session_client=client,
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await _settle(pilot, app)
            await _login(pilot, app)
            assert client.token == "tok-s-memo"

            # Only the invite code is required when already logged in.
            app.query_one("#lobby-invite-input", Input).value = "invite-code-1"
            await pilot.click("#lobby-join")
            await app.workers.wait_for_complete()
            await pilot.pause()

            assert client.token == "tok-s-memo"
            saved = load_session()
            assert saved is not None and saved.token == "tok-s-memo"
            assert app.query_one("#lobby-world", Select).value == "w2"
            assert "Joined Copa Invitación" in str(
                app.query_one("#lobby-join-status", Static).content
            )

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        ("invite_expired", "Invite expired"),
        ("invite_exhausted", "Invite exhausted"),
        ("join_unauthorized", "unauthorized"),
        ("join_conflict", "Join conflicted"),
        ("join_invalid_args", "invalid_args"),
    ],
)
def test_lobby_join_invite_errors_keep_the_app_usable(
    tmp_path, mode: str, expected: str
) -> None:
    async def scenario() -> None:
        command = _join_command(tmp_path, mode)
        client = SessionClient(server_cmd=command)
        app = OpenGafferApp(
            data_source=LiveDataSource(server_cmd=command),
            auto_connect=False,
            session_client=client,
        )

        async with app.run_test(size=(100, 30)) as pilot:
            await _settle(pilot, app)
            await _fill_join(pilot, app)

            status = str(
                app.query_one("#lobby-join-status", Static).content
            )
            assert expected in status
            assert client.token is None
            assert load_session() is None

            # The button stays usable and the live tabs keep working.
            assert app.query_one("#lobby-join", Button).disabled is False
            assert app.query_one(StandingsTable).row_count == 2

    asyncio.run(scenario())


def test_lobby_join_is_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = OpenGafferApp(auto_connect=False, session_client=client)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "lobby"
            await pilot.pause()

            assert app.query_one("#lobby-join", Button).disabled is True
            status = str(
                app.query_one("#lobby-join-status", Static).content
            )
            assert "live mode" in status

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Join world" in screenshot
            assert "Invite code" in screenshot

    asyncio.run(scenario())


def test_lobby_matchday_started_shows_message_and_enables_play_match(
    tmp_path,
) -> None:
    async def scenario() -> None:
        command = _advance_command(tmp_path, "matchday")
        app = _advance_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _arm_host(pilot, app)

            await pilot.click("#lobby-advance")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(
                app.query_one("#lobby-advance-status", Static).content
            )
            assert "Matchday R3 started" in status
            assert "your match: Real Volcán vs Deportivo Nopal" in status
            results = str(
                app.query_one("#lobby-advance-results", Static).content
            )
            assert "Real Volcán vs Deportivo Nopal" in results

            app.query_one("#fixtures-play", Button).focus()
            app.query_one(TabbedContent).active = "fixtures"
            await pilot.pause()
            assert app.query_one("#fixtures-table").row_count == 3
            play = app.query_one("#fixtures-play", Button)
            assert play.disabled is False

            await pilot.click("#fixtures-play")
            await app.workers.wait_for_complete()
            await pilot.pause()
            from opengaffer_client.widgets.match_day import MatchDayScreen

            assert isinstance(app.screen, MatchDayScreen)

    asyncio.run(scenario())
