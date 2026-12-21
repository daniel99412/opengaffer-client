import asyncio
import html
import json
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
from opengaffer_client.state import (
    load_preferences,
    load_session,
    save_session,
    state_file,
)
from opengaffer_client.widgets.content_panel import ContentPanel
from opengaffer_client.widgets.lobby_pane import LobbyPane
from opengaffer_client.widgets.world_panel import WorldPanel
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



async def _open_tab(pilot, app: OpenGafferApp, tab: str) -> None:
    targets = {
        "lobby": ("#lobby-world", "#lobby-name"),
        "world": ("#world-tools-toggle", "#world-advance"),
        "match": ("#match-report-list", "#matchday-play"),
        "fixtures": ("#fixtures-refresh",),
    }
    for selector in targets.get(tab, ()):
        try:
            app.query_one(selector).focus()
            break
        except Exception:
            continue
    app.query_one(TabbedContent).active = tab
    await pilot.pause()

async def _login(pilot, app: OpenGafferApp) -> None:
    app.query_one(TabbedContent).active = "lobby"
    await pilot.pause()
    app.query_one("#lobby-name", Input).value = "Memo"
    app.query_one("#lobby-password", Input).value = "password123"
    await pilot.click("#lobby-login")
    await app.workers.wait_for_complete()
    await pilot.pause()


def _live_multi_app(
    client: SessionClient, *, world_id: str | None = "w1"
) -> OpenGafferApp:
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=_command()),
        auto_connect=False,
        world_id=world_id,
        session_client=client,
    )


def test_lobby_login_stores_token_and_populates_seats() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = _live_multi_app(client)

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
            assert [str(cell) for cell in table.get_row_at(0)] == [
                "Atlético Cañón",
                "Free",
            ]
            assert [str(cell) for cell in table.get_row_at(1)] == [
                "Deportivo Nopal",
                "Taken",
            ]
            # The first free seat is preselected.
            assert table.cursor_row == 0

            # Auto host lease after login.
            lobby = app.query_one(LobbyPane)
            assert lobby.lease_owned is True
            assert "owner you" in str(
                app.query_one("#world-lease", Static).content
            )

        # Leaving the app clears the in-memory token.
        assert client.token is None

    asyncio.run(scenario())


def test_lobby_claim_success() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = _live_multi_app(client)

        async with app.run_test(size=(100, 30)) as pilot:
            await _login(pilot, app)

            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = app.query_one("#lobby-claim-status", Static)
            text = str(status.content)
            assert "Claimed Atlético Cañón" in text
            assert app.query_one(LobbyPane)._ui_state() == "club"
            assert app.query_one(TabbedContent).active == "world"

    asyncio.run(scenario())


def test_lobby_claim_conflict_shows_details() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = _live_multi_app(client)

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
        app = _live_multi_app(client)

        async with app.run_test(size=(100, 30)) as pilot:
            await _login(pilot, app)
            lease = app.query_one("#world-lease", Static)

            # Login auto-acquires the free lease silently.
            assert "epoch 1" in str(lease.content)
            assert "owner you" in str(lease.content)

            await _open_tab(pilot, app, "world")
            await pilot.click("#world-tools-toggle")
            await pilot.pause()
            await pilot.click("#world-release")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert "none (released)" in str(lease.content)

            await pilot.click("#world-acquire")
            await app.workers.wait_for_complete()
            await pilot.pause()
            text = str(lease.content)
            assert "epoch 1" in text
            assert "owner you" in text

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
                "Start",
                "Not logged in",
            ):
                assert label in screenshot

            # State 1 only shows the auth form; setup controls stay hidden.
            assert app.query_one("#lobby-auth-row").display is True
            assert app.query_one("#lobby-world-section").display is False
            assert app.query_one("#lobby-seats-section").display is False
            assert app.query_one("#lobby-join-toggle").display is False
            assert app.query_one("#lobby-new-world-section").display is False
            for hidden in (
                "Take this club",
                "Host lease",
                "Start matchday",
                "Host tools",
            ):
                assert hidden not in screenshot

            # Gameplay controls and host tools do not live in the Lobby.
            for removed in (
                "#lobby-advance",
                "#lobby-train",
                "#lobby-tools-toggle",
                "#lobby-tools",
                "#lobby-club-section",
                "#lobby-lease",
            ):
                assert len(app.query(removed)) == 0
            assert client.token is None

    asyncio.run(scenario())


def test_acquire_without_login_points_to_the_login_form() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "lobby"
            await pilot.pause()

            # Host tools live in World and are collapsed by default.
            assert len(app.query("#lobby-tools-toggle")) == 0
            assert app.query_one("#world-tools").display is False

            await app.query_one(WorldPanel)._acquire()
            await pilot.pause()
            lease = str(app.query_one("#world-lease", Static).content)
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
    await pilot.click("#lobby-claim")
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
            advance = app.query_one("#world-advance", Button)
            assert advance.disabled is False

            await pilot.click("#world-advance")
            await app.workers.wait_for_complete()
            await pilot.pause()

            results = str(
                app.query_one("#world-results", Static).content
            )
            assert "Real Volcán" in results
            assert "Deportivo Nopal" in results
            assert "2–1" in results
            assert "digest" in results

            advance_status = str(
                app.query_one("#world-advance-status", Static).content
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
            assert "Start matchday" in screenshot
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

            advance = app.query_one("#world-advance", Button)
            assert advance.disabled is False

            await pilot.click("#world-advance")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(
                app.query_one("#world-advance-status", Static).content
            )
            assert "Season complete" in status
            assert app.query_one("#world-advance", Button).disabled is True

    asyncio.run(scenario())


def test_lobby_advance_lease_held_refreshes_the_lease(tmp_path) -> None:
    async def scenario() -> None:
        command = _advance_command(tmp_path, "lease_held")
        app = _advance_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _arm_host(pilot, app)

            await pilot.click("#world-advance")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(
                app.query_one("#world-advance-status", Static).content
            )
            assert "lease_held" in status
            lease = str(app.query_one("#world-lease", Static).content)
            assert "s-other" in lease
            assert app.query_one("#world-advance", Button).disabled is True

    asyncio.run(scenario())


def test_lobby_advance_unauthorized_refreshes_the_lease(tmp_path) -> None:
    async def scenario() -> None:
        command = _advance_command(tmp_path, "unauthorized")
        app = _advance_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _arm_host(pilot, app)

            await pilot.click("#world-advance")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(
                app.query_one("#world-advance-status", Static).content
            )
            assert "unauthorized" in status
            lease = str(app.query_one("#world-lease", Static).content)
            assert "none (advance unauthorized" in lease
            assert app.query_one("#world-advance", Button).disabled is True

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
            lease = str(app.query_one("#world-lease", Static).content)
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
            assert "New world" in screenshot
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

            # Demo mode hides the world/new-game controls and explains --live.
            assert app.query_one("#lobby-new-world-section").display is False
            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "--live" in screenshot
            assert "New world" not in screenshot
            assert "Create world" not in screenshot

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
    if not app.query_one("#lobby-join-section").display:
        await pilot.click("#lobby-join-toggle")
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
            await pilot.click("#lobby-join-toggle")
            await pilot.pause()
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

            # Demo mode hides the join toggle and form.
            assert app.query_one("#lobby-join-toggle").display is False
            assert app.query_one("#lobby-join-section").display is False
            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "--live" in screenshot
            assert "Join world" not in screenshot
            assert "Invite code" not in screenshot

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

            await pilot.click("#world-advance")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(
                app.query_one("#world-advance-status", Static).content
            )
            assert "Matchday R3 started" in status
            assert "your match: Real Volcán vs Deportivo Nopal" in status
            results = str(
                app.query_one("#world-results", Static).content
            )
            assert "Real Volcán vs Deportivo Nopal" in results
            # Starting the matchday switches to the live Match tab.
            assert app.query_one(TabbedContent).active == "match"
            from opengaffer_client.widgets.match_day import MatchDayPanel

            assert isinstance(app._match_live_widget, MatchDayPanel)

            app.query_one("#fixtures-play", Button).focus()
            app.query_one(TabbedContent).active = "fixtures"
            await pilot.pause()
            assert app.query_one("#fixtures-table").row_count == 3
            play = app.query_one("#fixtures-play", Button)
            assert play.disabled is False

            await pilot.click("#fixtures-play")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert app.query_one(TabbedContent).active == "match"
            assert isinstance(app._match_live_widget, MatchDayPanel)

    asyncio.run(scenario())


# ── guided lobby state machine ────────────────────────────────────────


def _advance_live_app(tmp_path, mode: str = "started") -> OpenGafferApp:
    command = _advance_command(tmp_path, mode)
    return _advance_app(command)


def test_lobby_state1_hides_world_seats_and_actions() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = _live_multi_app(client)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "lobby"
            await pilot.pause()

            assert app.query_one("#lobby-auth-row").display is True
            assert app.query_one("#lobby-world-section").display is False
            assert app.query_one("#lobby-seats-section").display is False
            assert app.query_one("#lobby-join-section").display is False
            assert app.query_one("#lobby-new-world-section").display is False
            for removed in (
                "#lobby-club-section",
                "#lobby-tools-toggle",
                "#lobby-tools",
                "#lobby-advance",
                "#lobby-train",
                "#lobby-lease",
            ):
                assert len(app.query(removed)) == 0

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            for label in ("Multiplayer lobby", "Start", "Not logged in"):
                assert label in screenshot
            for hidden in (
                "Take this club",
                "Host tools",
                "Start matchday",
                "Run AI market",
                "New world",
            ):
                assert hidden not in screenshot

    asyncio.run(scenario())


def test_lobby_state2_shows_club_names_and_auto_selects_free_seat() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = _live_multi_app(client, world_id="w1")

        async with app.run_test(size=(100, 30)) as pilot:
            await _login(pilot, app)

            lobby = app.query_one(LobbyPane)
            assert lobby._ui_state() == "world"
            assert app.query_one("#lobby-auth-row").display is False
            assert app.query_one("#lobby-world-section").display is True
            assert app.query_one("#lobby-seats-section").display is True
            assert len(app.query("#lobby-club-section")) == 0
            assert app.query_one("#lobby-join-toggle").display is True
            assert app.query_one("#lobby-join-section").display is False
            assert len(app.query("#lobby-tools-toggle")) == 0
            assert app.query_one("#lobby-new-world-section").display is True

            table = app.query_one("#lobby-seats", DataTable)
            assert list(table.columns) == ["club", "status"]
            assert [str(cell) for cell in table.get_row_at(0)] == [
                "Atlético Cañón",
                "Free",
            ]
            assert [str(cell) for cell in table.get_row_at(1)] == [
                "Deportivo Nopal",
                "Taken",
            ]
            assert table.cursor_row == 0

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            for label in (
                "Take this club",
                "Atlético Cañón",
                "Deportivo Nopal",
                "Free",
                "Taken",
                "Join with code",
                "New world",
            ):
                assert label in screenshot
            assert "Host tools" not in screenshot
            assert "Start matchday" not in screenshot
            assert "version" not in screenshot
            assert "Version" not in screenshot

    asyncio.run(scenario())


def test_lobby_take_club_claims_and_silently_acquires_lease(tmp_path) -> None:
    async def scenario() -> None:
        app = _advance_live_app(tmp_path, "started")

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)

            # Login already acquired the free lease silently.
            lease = app.query_one("#world-lease", Static)
            assert "owner you" in str(lease.content)

            # Drop the lease from World host tools, then claim in one click:
            # the claim re-acquires it.
            await _open_tab(pilot, app, "world")
            await pilot.click("#world-tools-toggle")
            await pilot.pause()
            await pilot.click("#world-release")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert "none (released)" in str(lease.content)
            await _open_tab(pilot, app, "lobby")

            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

            lobby = app.query_one(LobbyPane)
            assert lobby._ui_state() == "club"
            assert lobby.lease_owned is True
            assert lobby.lease_renewing is True
            assert "owner you" in str(lease.content)
            assert app.query_one(TabbedContent).active == "world"
            claim_status = str(
                app.query_one("#lobby-claim-status", Static).content
            )
            assert "Claimed Real Volcán" in claim_status

    asyncio.run(scenario())


def test_lobby_state3_shows_next_match_and_starts_matchday(tmp_path) -> None:
    async def scenario() -> None:
        app = _advance_live_app(tmp_path, "started")

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

            lobby = app.query_one(LobbyPane)
            assert lobby._ui_state() == "club"
            # Claiming a club switches to the World tab.
            assert app.query_one(TabbedContent).active == "world"
            assert app.query_one("#world-club", Static).content == (
                "Club Real Volcán · 2026-27"
            )
            next_line = str(
                app.query_one("#world-next", Static).content
            )
            assert next_line == (
                "Next: Round 3 vs Deportivo Nopal · 2026-08-22"
            )
            primary = app.query_one("#world-advance", Button)
            assert primary.label == "Start matchday"
            assert primary.disabled is False
            assert app.query_one("#world-train", Button).disabled is False

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Start matchday" in screenshot
            assert "Train week" in screenshot
            assert "Next: Round 3 vs Deportivo Nopal" in screenshot
            assert "Take this club" not in screenshot

            await pilot.click("#world-advance")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(
                app.query_one("#world-advance-status", Static).content
            )
            assert "Matchday R3 started" in status
            assert "your match: Real Volcán vs Deportivo Nopal" in status
            assert app.query_one(TabbedContent).active == "match"
            from opengaffer_client.widgets.match_day import MatchDayPanel

            assert isinstance(app._match_live_widget, MatchDayPanel)
            assert primary.label == "Play match"
            assert primary.disabled is False
            assert lobby._ui_state() == "club"
            await _open_tab(pilot, app, "world")
            summary = str(app.query_one("#world-next", Static).content)
            assert summary.startswith(
                "Live: Real Volcán vs Deportivo Nopal · Round 3"
            )
            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Play match" in screenshot
            assert "Live: Real Volcán vs Deportivo Nopal" in screenshot

            # Tools open still fits at 100x30 and reveals the extra controls.
            await pilot.click("#world-tools-toggle")
            await pilot.pause()
            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            for label in (
                "Host lease",
                "Acquire host",
                "Renew host",
                "Release host",
                "Create invite",
                "Run AI market",
                "Run AI contracts",
                "Run offseason",
                "Play match",
                "Train week",
            ):
                assert label in screenshot
            assert "New world" not in screenshot

            # Play match switches to the inline live Match Day panel.
            await pilot.click("#world-advance")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert app.query_one(TabbedContent).active == "match"
            assert isinstance(app._match_live_widget, MatchDayPanel)

    asyncio.run(scenario())


def test_lobby_lease_held_by_another_shows_message_and_refuses_actions(
    tmp_path,
) -> None:
    async def scenario() -> None:
        app = _advance_live_app(tmp_path, "lease_taken")

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)

            lease = app.query_one("#world-lease", Static)
            assert "Host: another manager" in str(lease.content)

            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

            lobby = app.query_one(LobbyPane)
            assert lobby._ui_state() == "club"
            assert lobby.lease_owned is False
            assert "Host: another manager" in str(
                app.query_one("#world-lease", Static).content
            )
            assert "Claimed Real Volcán" in str(
                app.query_one("#lobby-claim-status", Static).content
            )

            primary = app.query_one("#world-advance", Button)
            assert primary.label == "Start matchday"
            assert primary.disabled is False

            await pilot.click("#world-advance")
            await app.workers.wait_for_complete()
            await pilot.pause()

            advance_status = str(
                app.query_one("#world-advance-status", Static).content
            )
            assert "Host: another manager" in advance_status
            assert "Matchday" not in advance_status

            await pilot.click("#world-train")
            await app.workers.wait_for_complete()
            await pilot.pause()
            train_status = str(
                app.query_one("#world-train-results", Static).content
            )
            assert "Host: another manager" in train_status

    asyncio.run(scenario())


def test_lobby_tools_toggle_reveals_tools_and_invite_works() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = _live_multi_app(client, world_id="w1")

        async with app.run_test(size=(100, 30)) as pilot:
            await _login(pilot, app)
            await _open_tab(pilot, app, "world")

            assert app.query_one("#world-tools").display is False
            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Run AI market" not in screenshot
            assert "Create invite" not in screenshot

            await pilot.click("#world-tools-toggle")
            await pilot.pause()
            assert app.query_one("#world-tools").display is True
            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            for label in (
                "Host lease",
                "Acquire host",
                "Renew host",
                "Release host",
                "Create invite",
                "Run AI market",
                "Run AI contracts",
                "Run offseason",
            ):
                assert label in screenshot

            await pilot.click("#world-invite")
            await app.workers.wait_for_complete()
            await pilot.pause()
            code = str(
                app.query_one("#world-invite-code", Static).content
            )
            assert "invite-code-1" in code

            await pilot.click("#world-tools-toggle")
            await pilot.pause()
            assert app.query_one("#world-tools").display is False

    asyncio.run(scenario())


def test_lobby_world_switch_recomputes_state() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = _live_multi_app(client, world_id="w1")

        async with app.run_test(size=(100, 30)) as pilot:
            await _login(pilot, app)
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

            lobby = app.query_one(LobbyPane)
            assert lobby._ui_state() == "club"
            assert app.query_one(TabbedContent).active == "world"
            assert "Atlético Cañón" in str(
                app.query_one("#world-club", Static).content
            )

            select = app.query_one("#lobby-world", Select)
            select.value = "w2"
            await app.workers.wait_for_complete()
            await pilot.pause()

            assert lobby._ui_state() == "world"
            assert app.query_one("#lobby-seats-section").display is True
            assert len(app.query("#lobby-club-section")) == 0
            table = app.query_one("#lobby-seats", DataTable)
            assert [str(cell) for cell in table.get_row_at(0)] == [
                "Real Volcán",
                "Free",
            ]
            assert "owner you" in str(
                app.query_one("#world-lease", Static).content
            )

            await _open_tab(pilot, app, "lobby")
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert lobby._ui_state() == "club"
            assert "Real Volcán" in str(
                app.query_one("#world-club", Static).content
            )

            select.value = "w1"
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert lobby._ui_state() == "club"
            assert "Atlético Cañón" in str(
                app.query_one("#world-club", Static).content
            )

    asyncio.run(scenario())


def test_lobby_world_picker_lists_newest_first() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command())
        app = _live_multi_app(client, world_id=None)

        async with app.run_test(size=(100, 30)) as pilot:
            await _login(pilot, app)
            select = app.query_one("#lobby-world", Select)
            # Fake server lists w1 then w2; the lobby reverses that list.
            assert select.value == "w2"

    asyncio.run(scenario())


# ── account membership / one-time club pick ────────────────────────────


def _state_command(tmp_path) -> tuple[str, object]:
    server_state = tmp_path / "multiplayer-account-state.json"
    command = shlex.join(
        [
            sys.executable,
            "-u",
            "-c",
            FAKE_MULTIPLAYER_SERVER,
            "ok",
            str(server_state),
        ]
    )
    return command, server_state


def _state_app(command: str) -> OpenGafferApp:
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=command),
        auto_connect=False,
        world_id=None,
        session_client=SessionClient(server_cmd=command),
    )


def _claim_calls(server_state) -> int:
    if not server_state.exists():
        return 0
    data = json.loads(server_state.read_text(encoding="utf-8"))
    return int(data.get("claim_calls", 0))


def test_lobby_claim_once_then_logout_start_relogin_auto_lands(tmp_path) -> None:
    async def scenario() -> None:
        command, server_state = _state_command(tmp_path)
        app = _state_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)

            lobby = app.query_one(LobbyPane)
            assert lobby._ui_state() == "world"
            assert app.query_one("#lobby-seats-section").display is True

            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert lobby._ui_state() == "club"
            assert app.query_one(TabbedContent).active == "world"
            assert _claim_calls(server_state) == 1
            saved = load_session()
            assert saved is not None
            assert saved.world_id == "w2"
            assert saved.club_id == "c9"

            # Logout clears the token but keeps the display/world preference.
            await _open_tab(pilot, app, "lobby")
            await pilot.click("#lobby-logout")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert not app.session_client.is_authenticated
            assert load_session() is None
            assert state_file().exists()
            prefs = load_preferences()
            assert prefs is not None
            assert prefs.token == ""
            assert prefs.display_name == "Memo"
            assert prefs.world_id == "w2"
            assert prefs.club_id == "c9"
            assert app.query_one("#lobby-auth-row").display is True

            # Next Start logs into the same account and auto-lands; no claim.
            await _login(pilot, app)
            assert lobby._ui_state() == "club"
            assert app.query_one(TabbedContent).active == "world"
            assert len(app.query("#lobby-club-section")) == 0
            assert app.query_one("#lobby-world", Select).value == "w2"
            summary = str(
                app.query_one("#world-club", Static).content
            )
            assert "Real Volcán" in summary
            assert _claim_calls(server_state) == 1
            assert app.session_client.account_id == "a-memo"

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Take this club" not in screenshot
            assert "Real Volcán" in screenshot

    asyncio.run(scenario())


def test_lobby_resume_auto_lands_and_honors_saved_preference(tmp_path) -> None:
    async def scenario() -> None:
        command, server_state = _state_command(tmp_path)
        app = _state_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            lobby = app.query_one(LobbyPane)

            # Claim in the default newest world (w2), then also in w1.
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()
            select = app.query_one("#lobby-world", Select)
            select.value = "w1"
            await app.workers.wait_for_complete()
            await pilot.pause()
            await _open_tab(pilot, app, "lobby")
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert lobby._ui_state() == "club"
            assert _claim_calls(server_state) == 2
            saved = load_session()
            assert saved is not None
            assert saved.world_id == "w1"
            assert saved.club_id == "c1"

        # Relaunch: the saved token resumes and lands on w1/c1 even though
        # w2 is the newest world that also has an owned club.
        relaunched = _state_app(command)
        async with relaunched.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await relaunched.workers.wait_for_complete()
            await pilot.pause()

            lobby = relaunched.query_one(LobbyPane)
            assert relaunched.session_client.is_authenticated
            assert lobby._ui_state() == "club"
            assert relaunched.query_one(TabbedContent).active == "world"
            assert relaunched.query_one("#lobby-world", Select).value == "w1"
            summary = str(
                relaunched.query_one("#world-club", Static).content
            )
            assert "Atlético Cañón" in summary
            assert _claim_calls(server_state) == 2

    asyncio.run(scenario())


def test_lobby_without_saved_preference_lands_on_newest_owned(tmp_path) -> None:
    async def scenario() -> None:
        command, server_state = _state_command(tmp_path)
        app = _state_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()
            select = app.query_one("#lobby-world", Select)
            select.value = "w1"
            await app.workers.wait_for_complete()
            await pilot.pause()
            await _open_tab(pilot, app, "lobby")
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

        saved = load_session()
        assert saved is not None
        # Drop the saved world/club preference but keep the token.
        save_session(
            saved.token,
            saved.display_name,
            world_id="",
            club_id="",
        )

        relaunched = _state_app(command)
        async with relaunched.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await relaunched.workers.wait_for_complete()
            await pilot.pause()

            lobby = relaunched.query_one(LobbyPane)
            assert lobby._ui_state() == "club"
            assert relaunched.query_one(TabbedContent).active == "world"
            # w2 is newest in the reversed world picker.
            assert relaunched.query_one("#lobby-world", Select).value == "w2"
            summary = str(
                relaunched.query_one("#world-club", Static).content
            )
            assert "Real Volcán" in summary
            assert _claim_calls(server_state) == 2

    asyncio.run(scenario())


def test_lobby_expired_session_clears_and_relogin_auto_lands(tmp_path) -> None:
    async def scenario() -> None:
        command, server_state = _state_command(tmp_path)
        app = _state_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert _claim_calls(server_state) == 1
            # Expire the session server-side; the saved token stays on disk.
            await app.session_client.revoke_session()

        expired = _state_app(command)
        async with expired.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await expired.workers.wait_for_complete()
            await pilot.pause()

            assert not expired.session_client.is_authenticated
            assert load_session() is None
            assert expired.query_one("#lobby-auth-row").display is True
            auth = str(
                expired.query_one("#lobby-auth-status", Static).content
            )
            assert "Not logged in" in auth

            await _login(pilot, expired)
            lobby = expired.query_one(LobbyPane)
            assert lobby._ui_state() == "club"
            assert expired.query_one("#lobby-world", Select).value == "w2"
            assert _claim_calls(server_state) == 1

    asyncio.run(scenario())


def test_lobby_wrong_password_and_unknown_name_flow(tmp_path) -> None:
    async def scenario() -> None:
        command, server_state = _state_command(tmp_path)
        app = _state_app(command)

        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            assert app.session_client.is_authenticated
            await pilot.click("#lobby-logout")
            await app.workers.wait_for_complete()
            await pilot.pause()

            # Existing account + wrong password: no session, clear message.
            app.query_one("#lobby-name", Input).value = "Memo"
            app.query_one("#lobby-password", Input).value = "badpassword"
            await pilot.pause()
            app.query_one("#lobby-login", Button).press()
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert not app.session_client.is_authenticated
            auth = str(
                app.query_one("#lobby-auth-status", Static).content
            )
            assert "Wrong password" in auth
            assert _claim_calls(server_state) == 0

            # Unknown name -> session.login not_found -> create account.
            app.query_one("#lobby-name", Input).value = "Nuevo"
            app.query_one("#lobby-password", Input).value = "password123"
            await pilot.pause()
            app.query_one("#lobby-login", Button).press()
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert app.session_client.is_authenticated
            assert app.session_client.account_id == "a-nuevo"
            assert app.query_one(LobbyPane)._ui_state() == "world"
            assert app.query_one("#lobby-seats-section").display is True

    asyncio.run(scenario())


def test_lobby_relogin_auto_lands_with_next_match_and_views(tmp_path) -> None:
    async def scenario() -> None:
        app = _advance_live_app(tmp_path, "started")
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()
            first_session = app.session_client.session_id
            assert first_session == "s-memo"

            await _open_tab(pilot, app, "lobby")
            await pilot.click("#lobby-logout")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert app.query_one("#lobby-name", Input).value == "Memo"

            # Only the password is needed next time; login lands on the club.
            app.query_one("#lobby-password", Input).value = "password123"
            await pilot.click("#lobby-login")
            await app.workers.wait_for_complete()
            await pilot.pause()

            lobby = app.query_one(LobbyPane)
            assert lobby._ui_state() == "club"
            assert app.query_one(TabbedContent).active == "world"
            assert len(app.query("#lobby-club-section")) == 0
            assert app.query_one("#lobby-world", Select).value == "w1"
            assert app.session_client.session_id != first_session
            assert app.session_client.account_id == "a-memo"
            summary = str(
                app.query_one("#world-next", Static).content
            )
            assert "Next: Round 3 vs Deportivo Nopal" in summary
            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Take this club" not in screenshot
            assert "Start matchday" in screenshot

    asyncio.run(scenario())


def test_lobby_next_launch_after_logout_prefills_and_auto_lands(tmp_path) -> None:
    async def scenario() -> None:
        command, server_state = _state_command(tmp_path)
        first = _state_app(command)
        async with first.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await first.workers.wait_for_complete()
            await _login(pilot, first)
            await pilot.click("#lobby-claim")
            await first.workers.wait_for_complete()
            await pilot.pause()
            await _open_tab(pilot, first, "lobby")
            await pilot.click("#lobby-logout")
            await first.workers.wait_for_complete()
            await pilot.pause()
            assert _claim_calls(server_state) == 1

        second = _state_app(command)
        async with second.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await second.workers.wait_for_complete()
            await pilot.pause()

            second.query_one(TabbedContent).active = "lobby"
            await pilot.pause()
            assert second.query_one("#lobby-auth-row").display is True
            assert second.query_one("#lobby-name", Input).value == "Memo"
            second.query_one("#lobby-password", Input).value = "password123"
            await pilot.click("#lobby-login")
            await second.workers.wait_for_complete()
            await pilot.pause()

            lobby = second.query_one(LobbyPane)
            assert lobby._ui_state() == "club"
            assert second.query_one(TabbedContent).active == "world"
            assert second.query_one("#lobby-world", Select).value == "w2"
            assert _claim_calls(server_state) == 1

    asyncio.run(scenario())
