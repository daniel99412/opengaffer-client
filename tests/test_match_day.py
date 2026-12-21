"""Match Day: a live clock with decisions at every pause."""

import asyncio
import html
import shlex
import sys

import pytest
from fake_server import FAKE_LIVE_SERVER
from textual.widgets import Button, DataTable, Input, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import (
    LiveDataSource,
    MatchDayState,
)
from opengaffer_client.session import SessionClient, SessionError
from opengaffer_client.widgets.match_day import (
    MatchDayScreen,
    render_scoreboard,
)
from opengaffer_client.widgets.status_bar import StatusBar


def _command(mode: str | None = None) -> str:
    args = [sys.executable, "-u", "-c", FAKE_LIVE_SERVER]
    if mode is not None:
        args.append(mode)
    return shlex.join(args)


class CountingDataSource(LiveDataSource):
    """Count the reads Match Day must refresh at full time."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.table_calls = 0
        self.fixture_calls = 0

    async def table(self, world_id: str, season_id: str):
        self.table_calls += 1
        return await super().table(world_id, season_id)

    async def fixtures_list(
        self, world_id, season_id=None, club_id=None, status=None
    ):
        self.fixture_calls += 1
        return await super().fixtures_list(
            world_id, season_id, club_id, status
        )


def _app(
    mode: str | None = None,
    *,
    counting: bool = False,
    client: SessionClient | None = None,
) -> OpenGafferApp:
    command = _command(mode)
    source = (
        CountingDataSource(server_cmd=command)
        if counting
        else LiveDataSource(server_cmd=command)
    )
    if client is None:
        client = SessionClient(server_cmd=command)
        client._token = "tok-matchday"
    return OpenGafferApp(
        data_source=source,
        auto_connect=False,
        club_id="c1",
        session_client=client,
    )


def _screenshot(app: OpenGafferApp) -> str:
    return html.unescape(app.export_screenshot()).replace("\u00a0", " ")


async def _open_match_day(pilot, app: OpenGafferApp) -> MatchDayScreen:
    await pilot.pause()
    await app.workers.wait_for_complete()
    await pilot.pause()

    app.query_one(TabbedContent).active = "fixtures"
    await pilot.pause()
    table = app.query_one("#fixtures-table")
    table.move_cursor(row=2)
    await pilot.pause()

    play = app.query_one("#fixtures-play", Button)
    assert play.disabled is False
    await pilot.click("#fixtures-play")
    await app.workers.wait_for_complete()
    await pilot.pause()

    screen = app.screen
    assert isinstance(screen, MatchDayScreen)
    return screen


async def _click(pilot, selector: str) -> None:
    # Space repeated clicks apart so Textual does not treat them as one chain.
    await asyncio.sleep(0.12)
    await pilot.click(selector)


async def _continue(pilot, app: OpenGafferApp, button: str) -> None:
    await _click(pilot, button)
    await app.workers.wait_for_complete()
    await pilot.pause()


def _score(screen: MatchDayScreen) -> str:
    return str(screen.query_one("#matchday-scoreboard", Static).content)


def _status(screen: MatchDayScreen) -> str:
    return str(screen.query_one("#matchday-status", Static).content)


def _events(screen: MatchDayScreen) -> str:
    return str(screen.query_one("#matchday-events", Static).content)


def test_play_match_opens_at_kickoff() -> None:
    async def scenario() -> None:
        app = _app()
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)

            score = _score(screen)
            assert "0'" in score
            assert "Atlético Cañón" in score
            assert "Real Volcán" in score
            assert "0–0" in score

            assert screen.query_one("#matchday-xi", DataTable).row_count == 11
            assert (
                screen.query_one("#matchday-bench", DataTable).row_count == 5
            )
            assert "4-4-2" in str(
                screen.query_one("#matchday-header", Static).content
            )
            assert "balanced" in str(
                screen.query_one("#matchday-header", Static).content
            )

    asyncio.run(scenario())


def test_continue_advances_the_clock_and_a_goal_pauses_early() -> None:
    async def scenario() -> None:
        app = _app()
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)

            await _continue(pilot, app, "#matchday-continue-5")
            assert "5'" in _score(screen)
            assert "0–0" in _score(screen)

            await _continue(pilot, app, "#matchday-continue-5")
            assert "10'" in _score(screen)
            assert "0–0" in _score(screen)

            # The 12' goal auto-pauses before the requested 15'.
            await _continue(pilot, app, "#matchday-continue-5")
            score = _score(screen)
            assert "12'" in score
            assert "1–0" in score
            assert "Goal" in _events(screen)
            assert "Goal!" in _status(screen)

    asyncio.run(scenario())


def test_formation_change_mid_match_is_sent_with_the_next_segment() -> None:
    async def scenario() -> None:
        app = _app()
        client = app.session_client
        calls: list[dict] = []
        original = client.resume_match

        async def recording(
            world_id,
            fixture_id,
            substitutions,
            mentality,
            *,
            formation=None,
            minutes=5,
        ):
            calls.append(
                {
                    "substitutions": list(substitutions),
                    "mentality": mentality,
                    "formation": formation,
                    "minutes": minutes,
                }
            )
            return await original(
                world_id,
                fixture_id,
                substitutions,
                mentality,
                formation=formation,
                minutes=minutes,
            )

        client.resume_match = recording
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            await _continue(pilot, app, "#matchday-continue-5")
            assert calls and calls[-1]["formation"] == "4-4-2"

            screen.set_formation("4-3-3")
            await pilot.pause()
            await _continue(pilot, app, "#matchday-continue-5")

            assert calls[-1]["formation"] == "4-3-3"
            assert calls[-1]["minutes"] == 5
            assert calls[-1]["substitutions"] == []
            assert "4-3-3" in str(
                screen.query_one("#matchday-header", Static).content
            )

    asyncio.run(scenario())


def test_substitutions_at_a_mid_match_pause_and_four_subs_blocked() -> None:
    async def scenario() -> None:
        app = _app()
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            await _continue(pilot, app, "#matchday-continue-5")
            assert "5'" in _score(screen)

            for _ in range(3):
                await _click(pilot, "#matchday-sub")
                await pilot.pause()

            pending = str(
                screen.query_one("#matchday-pending", Static).content
            )
            assert "3/3" in pending
            assert screen.query_one("#matchday-bench", DataTable).row_count == 2

            await _click(pilot, "#matchday-sub")
            await pilot.pause()
            assert "No substitutions left" in _status(screen)
            assert screen.query_one("#matchday-bench", DataTable).row_count == 2

            # The queued subs reach the server on the next segment.
            await _continue(pilot, app, "#matchday-continue-5")
            assert screen._subs_left == 0
            header = str(
                screen.query_one("#matchday-header", Static).content
            )
            assert "Subs left 0" in header
            assert "none" in str(
                screen.query_one("#matchday-pending", Static).content
            )

    asyncio.run(scenario())


def test_reaching_90_closes_and_shows_the_final_report_and_refreshes() -> None:
    async def scenario() -> None:
        app = _app(counting=True)
        source = app._source
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            before_table = source.table_calls
            before_fixtures = source.fixture_calls

            for _ in range(40):
                if not isinstance(app.screen, MatchDayScreen):
                    break
                await _click(pilot, "#matchday-continue-5")
                await app.workers.wait_for_complete()
                await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()

            assert not isinstance(app.screen, MatchDayScreen)
            assert app.query_one(TabbedContent).active == "match"

            body = str(
                app.query_one("#match-report-body", Static).content
            )
            assert "Atlético Cañón 2–1 Real Volcán" in body
            assert "Scorers" in body
            assert "Events" in body

            status = str(app.query_one("#match-report-status", Static).content)
            assert "Round 3" in status
            assert app.query_one("#match-fixture", Input).value == "f3"

            assert source.table_calls > before_table
            assert source.fixture_calls > before_fixtures
            assert "Full time" in str(app.query_one(StatusBar).content)

    asyncio.run(scenario())


def test_protocol_error_keeps_the_screen_usable() -> None:
    async def scenario() -> None:
        app = _app("match_lease")
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            await _continue(pilot, app, "#matchday-continue-5")

            assert isinstance(app.screen, MatchDayScreen)
            assert "lease_required" in _status(screen)
            assert screen.query_one("#matchday-continue-5", Button).disabled is False

    asyncio.run(scenario())


def test_invalid_formation_is_rejected_locally() -> None:
    async def scenario() -> None:
        app = _app()
        client = app.session_client
        calls: list[dict] = []
        original = client.resume_match

        async def recording(*args, **kwargs):
            calls.append(kwargs)
            return await original(*args, **kwargs)

        client.resume_match = recording
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            screen.set_formation("9-9-9")
            await pilot.pause()
            await _continue(pilot, app, "#matchday-continue-5")

            assert isinstance(app.screen, MatchDayScreen)
            assert "Invalid formation" in _status(screen)
            assert calls == []

    asyncio.run(scenario())


def test_play_match_is_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "fixtures"
            await pilot.pause()
            assert app.query_one("#fixtures-play", Button).disabled is True

    asyncio.run(scenario())


def test_headless_render_shows_the_clock_score_and_controls() -> None:
    async def scenario() -> None:
        app = _app()
        async with app.run_test(size=(100, 30)) as pilot:
            await _open_match_day(pilot, app)
            screenshot = _screenshot(app)
            assert "0'" in screenshot
            assert "Atlético Cañón" in screenshot
            assert "Real Volcán" in screenshot
            assert "Your XI" in screenshot
            assert "Bench" in screenshot
            assert "Continue 1'" in screenshot
            assert "Continue 5'" in screenshot
            assert "To half time" in screenshot

    asyncio.run(scenario())


def test_session_client_parses_segments_and_rejects_bad_subs() -> None:
    async def scenario() -> None:
        command = _command()
        client = SessionClient(server_cmd=command)
        try:
            await client.resume_session("tok-matchday")
            state = await client.start_match("w1", "f3")
            assert state.status == "in_play"
            assert state.minute == 0
            assert (state.home_goals, state.away_goals) == (0, 0)
            assert len(state.home_lineup) == 11
            assert len(state.bench) == 5
            assert state.subs_left == 3

            segment = await client.resume_match("w1", "f3", minutes=5)
            assert segment.status == "in_play"
            assert segment.minute == 5
            assert segment.new_events == ()

            with pytest.raises(SessionError) as caught:
                await client.resume_match(
                    "w1",
                    "f3",
                    [{"out_player_id": "missing", "in_player_id": "missing"}],
                    minutes=5,
                )
            assert caught.value.code == "invalid_args"

            with pytest.raises(SessionError) as caught:
                await client.resume_match(
                    "w1", "f3", formation="9-9-9", minutes=5
                )
            assert caught.value.code == "invalid_args"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_render_scoreboard_tolerates_a_non_45_pause() -> None:
    state = MatchDayState(
        minute=67,
        home_club_name="Atlético Cañón",
        away_club_name="Real Volcán",
        home_goals=2,
        away_goals=1,
    )
    rendered = render_scoreboard(state)
    assert "67'" in rendered
    assert "2–1" in rendered
