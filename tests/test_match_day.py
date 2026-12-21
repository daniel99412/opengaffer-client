"""Match Day: a live clock with decisions at every pause."""

import asyncio
import html
import shlex
import sys

import pytest
from fake_server import FAKE_LIVE_SERVER
from textual.app import App
from textual.widgets import Button, DataTable, Input, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import (
    LiveDataSource,
    MatchDayState,
    MatchPitch,
    PitchPlayer,
    PitchPoint,
    parse_match_day_result,
    parse_match_day_state,
)
from opengaffer_client.session import SessionClient, SessionError
from opengaffer_client.widgets.match_day import (
    MatchDayPanel,
    render_scoreboard,
)
from opengaffer_client.widgets.pitch import (
    PitchWidget,
    pitch_grid,
    pitch_text,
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
        self.squad_calls = 0
        self.finances_calls = 0
        self.summary_calls = 0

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

    async def squad(self, world_id: str, club_id: str):
        self.squad_calls += 1
        return await super().squad(world_id, club_id)

    async def clubs_finances(
        self, world_id: str, club_id: str, season_id: str | None = None
    ):
        self.finances_calls += 1
        return await super().clubs_finances(
            world_id, club_id, season_id
        )

    async def summary(self, world_id: str, season_id: str):
        self.summary_calls += 1
        return await super().summary(world_id, season_id)


def _command(mode: str | None = None, state_path=None) -> str:
    args = [sys.executable, "-u", "-c", FAKE_LIVE_SERVER]
    if mode is not None:
        args.append(mode)
    if state_path is not None:
        if mode is None:
            args.append("bracket")
        args.append(str(state_path))
    return shlex.join(args)


def _app(
    mode: str | None = None,
    *,
    counting: bool = False,
    client: SessionClient | None = None,
    state_path=None,
    event_refresh_interval: float = 0.5,
) -> OpenGafferApp:
    command = _command(mode, state_path)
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
        event_refresh_interval=event_refresh_interval,
    )


def _screenshot(app: OpenGafferApp) -> str:
    return html.unescape(app.export_screenshot()).replace("\u00a0", " ")


async def _open_match_day(pilot, app: OpenGafferApp) -> MatchDayPanel:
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

    screen = app._match_live_widget
    assert isinstance(screen, MatchDayPanel)
    assert app.query_one(TabbedContent).active == "match"
    return screen


async def _click(pilot, selector: str) -> None:
    # Space repeated clicks apart so Textual does not treat them as one chain.
    await asyncio.sleep(0.12)
    await pilot.click(selector)


async def _continue(pilot, app: OpenGafferApp, button: str) -> None:
    await _click(pilot, button)
    await app.workers.wait_for_complete()
    await pilot.pause()


def _score(screen: MatchDayPanel) -> str:
    return str(screen.query_one("#matchday-scoreboard", Static).content)


def _status(screen: MatchDayPanel) -> str:
    return str(screen.query_one("#matchday-status", Static).content)


def _events(screen: MatchDayPanel) -> str:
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
            expected_minute=None,
        ):
            calls.append(
                {
                    "substitutions": list(substitutions),
                    "mentality": mentality,
                    "formation": formation,
                    "minutes": minutes,
                    "expected_minute": expected_minute,
                }
            )
            return await original(
                world_id,
                fixture_id,
                substitutions,
                mentality,
                formation=formation,
                minutes=minutes,
                expected_minute=expected_minute,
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
                if app._match_live_widget is None:
                    break
                await _click(pilot, "#matchday-continue-5")
                await app.workers.wait_for_complete()
                await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()

            assert app._match_live_widget is None
            assert app.query_one(TabbedContent).active == "match"

            body = str(
                app.query_one("#match-report-body", Static).content
            )
            assert "Atlético Cañón 2–1 Real Volcán" in body
            assert "Scorers" in body
            assert "Events" in body

            status = str(app.query_one("#match-report-status", Static).content)
            assert "Round 3" in status
            from opengaffer_client.widgets.match_report import MatchPanel

            assert app.query_one(MatchPanel).current_fixture_id() == "f3"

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

            assert app._match_live_widget is screen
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

            assert app._match_live_widget is screen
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


# ── Play / Pause and live pitch ────────────────────────────────────────────


async def _wait_until(pilot, predicate, timeout: float = 12.0) -> bool:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        await pilot.pause()
        if predicate():
            return True
        await asyncio.sleep(0.02)
    await pilot.pause()
    return bool(predicate())


def test_play_advances_multiple_ticks_and_pause_stops_the_clock() -> None:
    async def scenario() -> None:
        app = _app()
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            screen._play_interval = 0.05
            await pilot.click("#matchday-play")
            await pilot.pause()

            assert screen._playing is True
            assert screen.query_one("#matchday-play", Button).label == "Pause"

            # pause_on_events=false keeps running through the 12' goal.
            reached = await _wait_until(pilot, lambda: screen._minute >= 13)
            assert reached, f"clock only reached {screen._minute}'"
            assert screen._playing is True
            assert "1–0" in _score(screen)
            assert "Goal" in _events(screen)

            await _click(pilot, "#matchday-play")
            await pilot.pause()
            assert screen._playing is False
            assert screen.query_one("#matchday-play", Button).label == "Play"
            assert screen._play_timer is None

            await app.workers.wait_for_complete()
            await pilot.pause()
            minute = screen._minute
            await asyncio.sleep(0.25)
            await pilot.pause()
            assert screen._minute == minute
            assert "Paused at" in _status(screen)

    asyncio.run(scenario())


def test_formation_change_while_playing_pauses_and_next_resume_carries_it() -> None:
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
            pause_on_events=True,
            expected_minute=None,
        ):
            calls.append(
                {
                    "formation": formation,
                    "minutes": minutes,
                    "pause_on_events": pause_on_events,
                    "substitutions": list(substitutions),
                    "expected_minute": expected_minute,
                }
            )
            return await original(
                world_id,
                fixture_id,
                substitutions,
                mentality,
                formation=formation,
                minutes=minutes,
                pause_on_events=pause_on_events,
                expected_minute=expected_minute,
            )

        client.resume_match = recording
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            screen._play_interval = 0.05
            await pilot.click("#matchday-play")
            assert await _wait_until(
                pilot, lambda: screen._minute >= 1 and not screen._busy
            )
            assert screen._playing is True
            assert calls and calls[-1]["pause_on_events"] is False

            screen.set_formation("4-3-3")
            await pilot.pause()
            assert screen._playing is False
            await app.workers.wait_for_complete()
            await pilot.pause()
            minute = screen._minute
            await asyncio.sleep(0.2)
            await pilot.pause()
            assert screen._minute == minute

            before = len(calls)
            await pilot.click("#matchday-play")
            await pilot.pause()
            assert await _wait_until(pilot, lambda: len(calls) > before)
            assert calls[-1]["formation"] == "4-3-3"
            assert calls[-1]["pause_on_events"] is False

            screen._pause_playback()
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert screen._playing is False

    asyncio.run(scenario())


def test_substitution_or_mentality_change_while_playing_pauses() -> None:
    async def scenario() -> None:
        app = _app()
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            screen._play_interval = 0.05
            await pilot.click("#matchday-play")
            assert await _wait_until(
                pilot, lambda: screen._minute >= 1 and not screen._busy
            )
            assert screen._playing is True
            screen._substitute()
            await pilot.pause()
            assert screen._playing is False
            assert screen._play_timer is None
            await app.workers.wait_for_complete()
            await pilot.pause()

            # Mentality changes also pause the clock.
            await pilot.click("#matchday-play")
            assert await _wait_until(
                pilot,
                lambda: screen._minute >= 2 and not screen._busy,
            )
            assert screen._playing is True
            screen.query_one("#matchday-mentality").value = "attacking"
            await pilot.pause()
            assert screen._playing is False
            await app.workers.wait_for_complete()
            await pilot.pause()

    asyncio.run(scenario())


def test_pitch_parser_tolerates_missing_block_and_clamps_coordinates() -> None:
    state = parse_match_day_state(
        {
            "home_club_name": "Atlético Cañón",
            "away_club_name": "Real Volcán",
            "pitch": {
                "minute": 10,
                "ball": {"x": 120, "y": -5},
                "possession": "away",
                "players": [
                    {
                        "player_id": "h1",
                        "team": "home",
                        "x": 20,
                        "y": 30,
                        "role": "gk",
                    },
                    {
                        "player_id": "a1",
                        "team": "away",
                        "x": "bad",
                        "y": 80,
                        "role": "fwd",
                    },
                ],
            },
        }
    )
    assert state.pitch is not None
    assert state.pitch.minute == 10
    assert state.pitch.ball.x == 100.0
    assert state.pitch.ball.y == 0.0
    assert state.pitch.possession == "away"
    assert len(state.pitch.players) == 2
    assert state.pitch.players[0].role == "gk"
    assert state.pitch.players[1].x == 50.0

    assert parse_match_day_state({}).pitch is None
    assert parse_match_day_result({}).pitch is None
    result = parse_match_day_result(
        {
            "minute": 3,
            "pitch": {
                "minute": 3,
                "ball": {"x": 50, "y": 50},
                "possession": "home",
                "players": [],
            },
        }
    )
    assert result.pitch is not None
    assert result.pitch.possession == "home"


def test_pitch_renders_both_teams_and_the_ball() -> None:
    pitch = MatchPitch(
        minute=5,
        ball=PitchPoint(x=50, y=50),
        possession="home",
        players=(
            PitchPlayer(
                player_id="h1", team="home", x=20, y=50, role="gk"
            ),
            PitchPlayer(
                player_id="a1", team="away", x=80, y=50, role="fwd"
            ),
        ),
    )
    lines = pitch_text(pitch, 60, 17)
    text = "\n".join(lines)
    assert "@" in text
    assert "G" in text
    assert "f" in text
    assert "┌" in text and "┘" in text
    assert "│" in text

    grid = pitch_grid(pitch, 60, 17)
    home_cells = [
        style
        for row in grid
        for char, style in row
        if char == "G"
    ]
    away_cells = [
        style
        for row in grid
        for char, style in row
        if char == "f"
    ]
    ball_cells = [
        style
        for row in grid
        for char, style in row
        if char == "@"
    ]
    assert home_cells and away_cells and ball_cells
    assert home_cells[0] != away_cells[0]
    assert ball_cells[0] != home_cells[0]

    missing = "\n".join(pitch_text(None, 60, 17))
    assert "No live pitch data" in missing


def test_missing_pitch_does_not_crash_match_day() -> None:
    async def scenario() -> None:
        state = MatchDayState(
            home_club_name="Atlético Cañón",
            away_club_name="Real Volcán",
        )
        screen = MatchDayPanel(state)

        class Host(App):
            def compose(self):
                yield screen

        app = Host()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            assert app.query_one(MatchDayPanel) is screen
            caption = str(
                screen.query_one("#matchday-pitch-caption", Static).content
            )
            assert "awaiting live positions" in caption
            screenshot = _screenshot(app)
            assert "No live pitch data" in screenshot
            assert "Play" in screenshot

    asyncio.run(scenario())


def test_finishing_while_playing_closes_and_refreshes() -> None:
    async def scenario() -> None:
        app = _app(counting=True)
        source = app._source
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            before_table = source.table_calls
            before_fixtures = source.fixture_calls

            screen._play_interval = 0.02
            screen._play_minutes = 15
            await pilot.click("#matchday-play")
            await pilot.pause()
            finished = await _wait_until(
                pilot,
                lambda: app._match_live_widget is None,
            )
            assert finished
            await app.workers.wait_for_complete()
            await pilot.pause()

            assert screen._playing is False
            assert screen._play_timer is None
            assert app._match_live_widget is None
            assert app.query_one(TabbedContent).active == "match"
            body = str(
                app.query_one("#match-report-body", Static).content
            )
            assert "Atlético Cañón 2–1 Real Volcán" in body
            assert "Scorers" in body
            assert source.table_calls > before_table
            assert source.fixture_calls > before_fixtures
            assert "Full time" in str(app.query_one(StatusBar).content)

    asyncio.run(scenario())


def test_session_client_sends_pause_on_events_only_when_false() -> None:
    async def scenario() -> None:
        command = _command()
        client = SessionClient(server_cmd=command)
        try:
            await client.resume_session("tok-matchday")
            await client.start_match("w1", "f3")
            segment = await client.resume_match(
                "w1", "f3", minutes=15, pause_on_events=False
            )
            # Runs through the 12' goal to the full requested 15 minutes.
            assert segment.minute == 15
            assert segment.home_goals == 1
            assert segment.status == "in_play"
            assert segment.pitch is not None
            assert len(segment.pitch.players) == 22

            await client.start_match("w1", "f3")
            segment = await client.resume_match("w1", "f3", minutes=15)
            # Default pause_on_events=true auto-pauses at the 12' goal.
            assert segment.minute == 12
            assert segment.status == "in_play"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_headless_render_includes_pitch_and_play_controls_without_clipping() -> None:
    async def scenario() -> None:
        app = _app()
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            screenshot = _screenshot(app)
            assert "Play" in screenshot
            assert "Possession" in screenshot
            assert "@" in screenshot
            assert "Continue 1'" in screenshot
            assert "Continue 5'" in screenshot
            assert "To half time" in screenshot
            assert "Your XI" in screenshot
            assert "Bench" in screenshot

            pitch = screen.query_one("#matchday-pitch", PitchWidget)
            assert pitch.region.width == 60
            assert pitch.region.height == 17
            assert pitch.region.right <= 100
            assert pitch.region.bottom <= 30
            pitch_lines = [
                pitch.render_line(y).text
                for y in range(pitch.content_region.height)
            ]
            pitch_text_rendered = "\n".join(pitch_lines)
            assert "@" in pitch_text_rendered
            assert any(
                glyph in pitch_text_rendered
                for glyph in ("G", "D", "M", "F")
            )
            assert any(
                glyph in pitch_text_rendered
                for glyph in ("g", "d", "m", "f")
            )

            play = screen.query_one("#matchday-play", Button)
            assert play.region.width > 0 and play.region.height > 0
            assert play.region.right <= 100
            assert play.region.bottom <= 30
            assert pitch.region.y < play.region.y
            dialog = screen.query_one("#matchday-dialog")
            assert dialog.region.bottom <= 30
            assert dialog.region.right <= 100

    asyncio.run(scenario())


# ── shared world matchday ──────────────────────────────────────────────────


def test_match_day_away_side_shows_away_lineup_bench_and_own_changes() -> None:
    async def scenario() -> None:
        app = _app("away")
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
            pause_on_events=True,
            expected_minute=None,
        ):
            calls.append(
                {
                    "formation": formation,
                    "mentality": mentality,
                    "minutes": minutes,
                    "expected_minute": expected_minute,
                }
            )
            return await original(
                world_id,
                fixture_id,
                substitutions,
                mentality,
                formation=formation,
                minutes=minutes,
                pause_on_events=pause_on_events,
                expected_minute=expected_minute,
            )

        client.resume_match = recording
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            assert screen.controlled_side == "away"
            assert screen._club_id == "c9"
            assert screen._xi and all(
                player.player_name.startswith("C9")
                for player in screen._xi
            )
            assert screen._bench and all(
                player.player_name.startswith("C9")
                for player in screen._bench
            )
            header = str(
                screen.query_one("#matchday-header", Static).content
            )
            assert "(Away)" in header
            assert "Formation 4-3-3" in header
            assert "Mentality attacking" in header
            assert "Home 4-4-2/balanced" in header
            assert "Away 4-3-3/attacking" in header

            screen.set_formation("3-5-2")
            screen.query_one("#matchday-mentality").value = "defensive"
            await pilot.pause()
            await _continue(pilot, app, "#matchday-continue-5")

            assert calls and calls[-1]["formation"] == "3-5-2"
            assert calls[-1]["mentality"] == "defensive"
            assert calls[-1]["expected_minute"] == 0
            assert screen._home_formation == "4-4-2"
            assert screen._away_formation == "3-5-2"
            assert screen._home_mentality == "balanced"
            assert screen._away_mentality == "defensive"
            header = str(
                screen.query_one("#matchday-header", Static).content
            )
            assert "Formation 3-5-2" in header
            assert "Mentality defensive" in header
            assert "Home 4-4-2/balanced" in header
            assert "Away 3-5-2/defensive" in header

    asyncio.run(scenario())


def test_expected_minute_conflict_resyncs_and_stays_usable() -> None:
    async def scenario() -> None:
        app = _app("expected_conflict")
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            assert screen._minute == 0

            await _continue(pilot, app, "#matchday-continue-5")

            assert app._match_live_widget is screen
            assert screen._minute == 30
            assert "1–0" in _score(screen)
            assert "Resynced" in _status(screen)
            assert (
                screen.query_one("#matchday-continue-5", Button).disabled
                is False
            )

            await _continue(pilot, app, "#matchday-continue-5")
            assert app._match_live_widget is screen
            assert screen._minute == 35

    asyncio.run(scenario())


def test_pushed_match_updated_advances_the_open_screen(tmp_path) -> None:
    async def scenario() -> None:
        state = tmp_path / "match-state.json"
        app = _app(
            "push",
            state_path=state,
            event_refresh_interval=0.05,
        )
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            assert screen._minute == 0
            source = app._source

            # An event for another fixture is ignored.
            await source._call(
                "test.emit",
                {
                    "events": [
                        {
                            "name": "match.updated",
                            "data": {
                                "fixture_id": "f4",
                                "minute": 50,
                                "home_goals": 3,
                                "away_goals": 0,
                                "status": "in_play",
                            },
                        }
                    ]
                },
            )
            await asyncio.sleep(0.2)
            await pilot.pause()
            assert screen._minute == 0

            await source._call(
                "test.emit",
                {
                    "events": [
                        {
                            "name": "match.updated",
                            "data": {
                                "fixture_id": "f3",
                                "minute": 20,
                                "home_goals": 1,
                                "away_goals": 0,
                                "status": "in_play",
                            },
                            "mutate": "update",
                        }
                    ]
                },
            )
            reached = await _wait_until(
                pilot, lambda: screen._minute == 20
            )
            assert reached
            assert "1–0" in _score(screen)
            assert "Goal" in _events(screen)
            assert screen._pitch is not None
            assert screen._pitch.minute == 20
            assert app._match_live_widget is screen

    asyncio.run(scenario())


def test_pushed_match_updated_while_match_tab_inactive_updates_live_view(
    tmp_path,
) -> None:
    async def scenario() -> None:
        state = tmp_path / "match-state.json"
        app = _app(
            "push",
            state_path=state,
            event_refresh_interval=0.05,
        )
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            # Leave the Match tab; the inline live panel stays mounted.
            app.query_one(TabbedContent).active = "world"
            await pilot.pause()
            source = app._source
            await source._call(
                "test.emit",
                {
                    "events": [
                        {
                            "name": "match.updated",
                            "data": {
                                "fixture_id": "f3",
                                "minute": 20,
                                "home_goals": 1,
                                "away_goals": 0,
                                "status": "in_play",
                            },
                            "mutate": "update",
                        }
                    ]
                },
            )
            reached = await _wait_until(
                pilot, lambda: screen._minute == 20
            )
            assert reached
            assert app._match_live_widget is screen
            # Switching back to Match shows the pushed state immediately.
            app.query_one("#matchday-play", Button).focus()
            app.query_one(TabbedContent).active = "match"
            await pilot.pause()
            assert app.query_one(TabbedContent).active == "match"
            assert "1–0" in _score(screen)
            assert "Goal" in _events(screen)

    asyncio.run(scenario())


def test_pushed_match_finished_closes_and_refreshes_matchday(
    tmp_path,
) -> None:
    async def scenario() -> None:
        state = tmp_path / "match-state.json"
        app = _app(
            "push",
            counting=True,
            state_path=state,
            event_refresh_interval=0.05,
        )
        source = app._source
        async with app.run_test(size=(100, 30)) as pilot:
            await _open_match_day(pilot, app)
            before = (
                source.table_calls,
                source.fixture_calls,
                source.squad_calls,
                source.finances_calls,
                source.summary_calls,
            )
            await source._call(
                "test.emit",
                {
                    "events": [
                        {
                            "name": "match.finished",
                            "data": {
                                "fixture_id": "f3",
                                "minute": 90,
                                "home_goals": 2,
                                "away_goals": 1,
                                "status": "finished",
                                "matchday_finished": True,
                            },
                            "mutate": "finish",
                        }
                    ]
                },
            )
            finished = await _wait_until(
                pilot, lambda: app._match_live_widget is None
            )
            assert finished
            await app.workers.wait_for_complete()
            await pilot.pause()

            assert app._match_live_widget is None
            assert app.query_one(TabbedContent).active == "match"
            body = str(
                app.query_one("#match-report-body", Static).content
            )
            assert "Atlético Cañón 2–1 Real Volcán" in body
            assert source.table_calls > before[0]
            assert source.fixture_calls > before[1]
            assert source.squad_calls > before[2]
            assert source.finances_calls > before[3]
            assert source.summary_calls > before[4]

    asyncio.run(scenario())


def test_match_day_open_mid_match_resyncs_via_match_state() -> None:
    async def scenario() -> None:
        app = _app("midmatch")
        async with app.run_test(size=(100, 30)) as pilot:
            screen = await _open_match_day(pilot, app)
            assert isinstance(screen, MatchDayPanel)
            assert screen._minute == 20
            assert "1–0" in _score(screen)
            assert "Goal" in _events(screen)
            assert screen._pitch is not None
            assert screen._pitch.minute == 20
            assert screen.query_one("#matchday-xi", DataTable).row_count == 11

    asyncio.run(scenario())


def test_two_clients_control_their_own_side(tmp_path) -> None:
    async def scenario() -> None:
        state = tmp_path / "multi-state.json"
        command = _command("push", state)
        home = SessionClient(server_cmd=command)
        away = SessionClient(server_cmd=command)
        home._token = "tok-home"
        away._token = "tok-away"
        try:
            started = await home.start_match("w1", "f3")
            assert started.controlled_side == "home"

            seen = await away.match_state("w1", "f3")
            assert seen.status == "in_play"
            assert seen.controlled_side == "away"
            assert seen.controlled_club_id == "c9"
            assert seen.bench and all(
                row.player_id.startswith("c9-") for row in seen.bench
            )

            changed = await away.resume_match(
                "w1",
                "f3",
                formation="3-5-2",
                mentality="defensive",
                minutes=5,
                expected_minute=0,
            )
            assert changed.controlled_side == "away"
            assert changed.formation == "3-5-2"
            assert changed.mentality == "defensive"
            assert changed.home_formation == "4-4-2"
            assert changed.away_formation == "3-5-2"

            home_state = await home.match_state("w1", "f3")
            assert home_state.controlled_side == "home"
            assert home_state.home_formation == "4-4-2"
            assert home_state.away_formation == "3-5-2"
        finally:
            await home.close()
            await away.close()

    asyncio.run(scenario())
