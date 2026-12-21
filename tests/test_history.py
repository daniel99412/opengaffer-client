import asyncio
import html
import shlex
import sys

from fake_server import FAKE_HISTORY_SERVER, FAKE_OFFSEASON_SERVER
from rich.text import Text
from textual.widgets import DataTable, Input, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource
from opengaffer_client.history import History, load_history
from opengaffer_client.session import SessionClient
from opengaffer_client.widgets.history_panel import HistoryPanel
from opengaffer_client.widgets.standings_table import StandingsTable


def _history_command(mode: str = "ok") -> str:
    return shlex.join(
        [sys.executable, "-u", "-c", FAKE_HISTORY_SERVER, mode]
    )


def _history_app(command: str) -> OpenGafferApp:
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=command),
        auto_connect=False,
        club_id="c1",
    )


def _screenshot(app: OpenGafferApp) -> str:
    return html.unescape(app.export_screenshot()).replace("\u00a0", " ")


def _cell(row, index: int) -> str:
    value = row[index]
    return value.plain if isinstance(value, Text) else str(value)


def _season_table(app: OpenGafferApp) -> DataTable:
    return app.query_one("#history-seasons", DataTable)


def _titles_table(app: OpenGafferApp) -> DataTable:
    return app.query_one("#history-titles", DataTable)


def _scorers_table(app: OpenGafferApp) -> DataTable:
    return app.query_one("#history-scorers", DataTable)


def _assists_table(app: OpenGafferApp) -> DataTable:
    return app.query_one("#history-assists", DataTable)


def _awards_summary(app: OpenGafferApp) -> str:
    return str(app.query_one("#history-awards-summary", Static).content)


def _status(app: OpenGafferApp) -> str:
    return str(app.query_one("#history-status", Static).content)


async def _open_history(pilot, app: OpenGafferApp) -> None:
    app.query_one(TabbedContent).active = "history"
    await pilot.pause()


def test_history_renders_seasons_and_a_palmares() -> None:
    async def scenario() -> None:
        app = _history_app(_history_command())
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_history(pilot, app)

            seasons = _season_table(app)
            assert seasons.row_count == 4

            # Newest first, and the running season is the highlighted one.
            current = seasons.get_row_at(0)
            assert _cell(current, 0) == "2029-30"
            assert "reverse" in str(current[0].style)
            assert _cell(current, 1) == "in progress"
            assert _cell(current, 2) == "In progress"

            first_finished = seasons.get_row_at(1)
            assert _cell(first_finished, 0) == "2028-29"
            assert _cell(first_finished, 1) == "finished"
            assert _cell(first_finished, 2) == "Real Volcán"
            assert _cell(first_finished, 3) == "153"
            assert _cell(first_finished, 4) == "401"

            titles = _titles_table(app)
            assert titles.row_count == 2
            top = titles.get_row_at(0)
            assert _cell(top, 0) == "Real Volcán"
            assert _cell(top, 1) == "2"
            runner_up = titles.get_row_at(1)
            assert _cell(runner_up, 0) == "Atlético Cañón"
            assert _cell(runner_up, 1) == "1"

            assert "4 seasons" in _status(app)
            assert "3 finished" in _status(app)

    asyncio.run(scenario())


def test_history_headless_render_has_the_tab_and_a_champion() -> None:
    async def scenario() -> None:
        app = _history_app(_history_command())
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_history(pilot, app)

            screenshot = _screenshot(app)
            assert "History" in screenshot
            assert "Real Volcán" in screenshot
            assert "Titles" in screenshot

    asyncio.run(scenario())


def test_history_renders_awards_for_the_newest_finished_season() -> None:
    async def scenario() -> None:
        app = _history_app(_history_command())
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_history(pilot, app)

            # The cursor lands on the newest finished season (2028-29).
            seasons = _season_table(app)
            assert seasons.cursor_row == 1

            scorers = _scorers_table(app)
            assert scorers.row_count == 5
            top = scorers.get_row_at(0)
            assert _cell(top, 0) == "Luis Ramírez"
            assert _cell(top, 1) == "Real Volcán"
            assert _cell(top, 2) == "27"
            # Only the top five are shown.
            assert "Sexto Goleador" not in [
                _cell(scorers.get_row_at(row), 0)
                for row in range(scorers.row_count)
            ]

            assists = _assists_table(app)
            assert assists.row_count == 5
            top_assist = assists.get_row_at(0)
            assert _cell(top_assist, 0) == "Ana Keeper"
            assert _cell(top_assist, 1) == "Real Volcán"
            assert _cell(top_assist, 2) == "18"

            summary = _awards_summary(app)
            for token in ("MVP", "Luis Ramírez", "(Real Volcán)", "27 G", "9 A"):
                assert token in summary
            assert "148.5" in summary

    asyncio.run(scenario())


def test_history_awards_follow_the_highlighted_season() -> None:
    async def scenario() -> None:
        app = _history_app(_history_command())
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_history(pilot, app)

            # 2027-28 (s2) has a different, smaller awards block.
            _season_table(app).move_cursor(row=2)
            await pilot.pause()

            assert _scorers_table(app).row_count == 1
            assert _cell(_scorers_table(app).get_row_at(0), 0) == "Veterano Nopal"
            assert _assists_table(app).row_count == 0
            assert "MVP · —" in _awards_summary(app)

            # Back to the newest finished season.
            _season_table(app).move_cursor(row=1)
            await pilot.pause()
            assert _scorers_table(app).row_count == 5
            assert "Luis Ramírez" in _awards_summary(app)

    asyncio.run(scenario())


def test_history_empty_awards_shows_a_message() -> None:
    async def scenario() -> None:
        app = _history_app(_history_command("empty_awards"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_history(pilot, app)

            assert _scorers_table(app).row_count == 0
            assert _assists_table(app).row_count == 0
            summary = _awards_summary(app)
            assert "No awards recorded for this season" in summary
            assert "2028-29" in summary

    asyncio.run(scenario())


def test_history_100x30_render_includes_the_awards_section() -> None:
    async def scenario() -> None:
        app = _history_app(_history_command())
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_history(pilot, app)

            screenshot = _screenshot(app)
            for token in (
                "Awards",
                "Top scorers",
                "Top assists",
                "Luis Ramírez",
                "Ana Keeper",
                # The fifth row of each table proves nothing is clipped.
                "Raúl Volcán",
                "Tavo Volcán",
                "MVP",
                "148.5",
            ):
                assert token in screenshot
            # Only the top five are rendered.
            assert "Sexto Goleador" not in screenshot

    asyncio.run(scenario())


def test_empty_history_returns_no_rows() -> None:
    async def scenario() -> None:
        source = LiveDataSource(server_cmd=_history_command("empty"))
        try:
            history = await load_history(source, "w1")
        finally:
            await source.close()

        assert history.is_empty
        assert history.seasons == ()
        assert history.titles == ()

    asyncio.run(scenario())


def test_history_not_found_for_a_deleted_season_keeps_the_rest() -> None:
    async def scenario() -> None:
        app = _history_app(_history_command("not_found"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_history(pilot, app)

            seasons = _season_table(app)
            assert seasons.row_count == 4

            deleted = seasons.get_row_at(2)  # s2, the season.summary 404
            assert _cell(deleted, 0) == "2027-28"
            assert _cell(deleted, 1) == "finished"
            assert _cell(deleted, 2) == "—"
            assert _cell(deleted, 3) == "—"

            # The other champions still render and count.
            assert _cell(seasons.get_row_at(1), 2) == "Real Volcán"
            assert _cell(seasons.get_row_at(3), 2) == "Real Volcán"
            titles = _titles_table(app)
            assert titles.row_count == 1
            assert _cell(titles.get_row_at(0), 0) == "Real Volcán"
            assert _cell(titles.get_row_at(0), 1) == "2"

            assert "unavailable" in _status(app)
            assert app.query_one(StandingsTable).row_count == 2

    asyncio.run(scenario())


def test_history_generic_error_does_not_break_other_tabs() -> None:
    async def scenario() -> None:
        app = _history_app(_history_command("db_down"))
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_history(pilot, app)

            seasons = _season_table(app)
            assert seasons.row_count == 4
            failed = seasons.get_row_at(1)  # s3, database_unavailable
            assert _cell(failed, 2) == "—"
            assert "unavailable" in _status(app)

            # Every other tab still loaded from the server.
            assert app.query_one(StandingsTable).row_count == 2
            assert app.query_one("#lobby-pane") is not None

    asyncio.run(scenario())


def test_history_is_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await _open_history(pilot, app)

            panel = app.query_one("#history-panel", HistoryPanel)
            assert "needs --live" in _status(app)
            assert _season_table(app).row_count == 0
            assert _titles_table(app).row_count == 0
            assert panel is not None

            screenshot = _screenshot(app)
            assert "History" in screenshot
            assert "needs --live" in screenshot

    asyncio.run(scenario())


def _offseason_command(tmp_path) -> str:
    state = tmp_path / "history-offseason.json"
    return shlex.join(
        [sys.executable, "-u", "-c", FAKE_OFFSEASON_SERVER, "ok", str(state)]
    )


async def _login(pilot, app: OpenGafferApp) -> None:
    app.query_one(TabbedContent).active = "lobby"
    await pilot.pause()
    app.query_one("#lobby-name", Input).value = "Memo"
    app.query_one("#lobby-password", Input).value = "password123"
    await pilot.click("#lobby-login")
    await app.workers.wait_for_complete()
    await pilot.pause()


def test_history_refreshes_after_the_offseason(tmp_path) -> None:
    async def scenario() -> None:
        command = _offseason_command(tmp_path)
        app = OpenGafferApp(
            data_source=LiveDataSource(server_cmd=command),
            auto_connect=False,
            club_id="c1",
            session_client=SessionClient(server_cmd=command),
        )
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            seasons = _season_table(app)
            assert seasons.row_count == 1
            assert _cell(seasons.get_row_at(0), 0) == "2026-27"
            assert _cell(seasons.get_row_at(0), 2) == "Real Volcán"

            await _login(pilot, app)
            app.query_one(TabbedContent).active = "world"
            await pilot.pause()
            if not app.query_one("#world-tools").display:
                await pilot.click("#world-tools-toggle")
                await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()

            await pilot.click("#world-offseason")
            await app.workers.wait_for_complete()
            await pilot.pause()

            seasons = _season_table(app)
            assert seasons.row_count == 2
            newest = seasons.get_row_at(0)
            assert _cell(newest, 0) == "2027-28"
            assert _cell(newest, 2) == "In progress"
            assert "reverse" in str(newest[0].style)
            previous = seasons.get_row_at(1)
            assert _cell(previous, 0) == "2026-27"
            assert _cell(previous, 2) == "Real Volcán"

            titles = _titles_table(app)
            assert titles.row_count == 1
            assert _cell(titles.get_row_at(0), 0) == "Real Volcán"
            assert _cell(titles.get_row_at(0), 1) == "1"

            assert app.query_one("#history-panel", HistoryPanel).is_mounted

    asyncio.run(scenario())


def test_history_panel_renders_an_empty_world_message() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            panel = app.query_one("#history-panel", HistoryPanel)
            panel.show_history(History(world_id="w1"))
            await pilot.pause()

            assert "No season history" in _status(app)
            assert _season_table(app).row_count == 0

    asyncio.run(scenario())
