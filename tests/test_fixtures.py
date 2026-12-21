import asyncio
import html
import shlex
import sys

from fake_server import FAKE_LIVE_SERVER
from textual.widgets import Button, Input, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import FixtureList, LiveDataSource
from opengaffer_client.widgets.fixtures_panel import FixturesPanel


def _live_app(mode: str | None = None, club_id: str = "c1") -> OpenGafferApp:
    args = [sys.executable, "-u", "-c", FAKE_LIVE_SERVER]
    if mode is not None:
        args.append(mode)
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=shlex.join(args)),
        auto_connect=False,
        club_id=club_id,
    )


def _screenshot(app: OpenGafferApp) -> str:
    return html.unescape(app.export_screenshot()).replace("\u00a0", " ")


def test_fixtures_tab_shows_next_match_and_scores() -> None:
    async def scenario() -> None:
        app = _live_app()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()

            app.query_one(TabbedContent).active = "fixtures"
            await pilot.pause()

            next_line = str(
                app.query_one("#fixtures-next", Static).content
            )
            assert "Next match" in next_line
            assert "Round 3" in next_line
            assert "2026-08-22" in next_line
            assert "Real Volcán" in next_line
            assert "Home" in next_line

            table = app.query_one("#fixtures-table")
            assert table.row_count == 4
            assert "2–1" in str(table.get_row_at(0)[4])
            assert "0–1" in str(table.get_row_at(1)[4])
            assert "—" in str(table.get_row_at(2)[4])

    asyncio.run(scenario())


def test_scheduled_fixture_disables_view_match() -> None:
    async def scenario() -> None:
        app = _live_app()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()

            app.query_one(TabbedContent).active = "fixtures"
            await pilot.pause()

            table = app.query_one("#fixtures-table")
            view = app.query_one("#fixtures-view", Button)

            # Row 2 is the first scheduled fixture.
            table.move_cursor(row=2)
            await pilot.pause()
            assert view.disabled is True
            status = str(
                app.query_one("#fixtures-status", Static).content
            )
            assert "Not played yet" in status

            # Row 0 is a played fixture: the action becomes available.
            table.move_cursor(row=0)
            await pilot.pause()
            assert view.disabled is False

    asyncio.run(scenario())


def test_view_match_switches_to_the_match_tab() -> None:
    async def scenario() -> None:
        app = _live_app()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()

            tabs = app.query_one(TabbedContent)
            tabs.active = "fixtures"
            await pilot.pause()

            app.query_one("#fixtures-table").move_cursor(row=0)
            await pilot.pause()
            await pilot.click("#fixtures-view")
            await app.workers.wait_for_complete()
            await pilot.pause()

            assert tabs.active == "match"
            from opengaffer_client.widgets.match_report import MatchPanel

            assert app.query_one(MatchPanel).current_fixture_id() == "f1"
            body = str(
                app.query_one("#match-report-body", Static).content
            )
            assert "Real Volcán 2–1 Atlético Cañón" in body
            assert "Scorers" in body

    asyncio.run(scenario())


def test_match_tab_auto_loads_the_most_recent_result() -> None:
    async def scenario() -> None:
        app = _live_app()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()

            app.query_one(TabbedContent).active = "match"
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()

            from opengaffer_client.widgets.match_report import MatchPanel

            # f2 (round 2) is the club's most recent played fixture.
            assert app.query_one(MatchPanel).current_fixture_id() == "f2"
            status = str(
                app.query_one("#match-report-status", Static).content
            )
            assert "Round 1" in status
            body = str(
                app.query_one("#match-report-body", Static).content
            )
            assert "Scorers" in body
            assert len(app.query("#match-fixture")) == 0

    asyncio.run(scenario())


def test_match_tab_offers_the_played_fixture_selector() -> None:
    async def scenario() -> None:
        app = _live_app()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()

            app.query_one(TabbedContent).active = "match"
            await pilot.pause()

            table = app.query_one("#match-report-list")
            assert table.row_count == 2

    asyncio.run(scenario())


def test_empty_fixtures_show_a_clear_state() -> None:
    async def scenario() -> None:
        app = _live_app("fixtures_empty")
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()

            app.query_one(TabbedContent).active = "fixtures"
            await pilot.pause()

            assert app.query_one("#fixtures-table").row_count == 0
            assert app.query_one("#fixtures-view", Button).disabled is True
            next_line = str(
                app.query_one("#fixtures-next", Static).content
            )
            assert "No scheduled fixtures left" in next_line
            status = str(
                app.query_one("#fixtures-status", Static).content
            )
            assert "No fixtures for this club" in status

    asyncio.run(scenario())


def test_fixtures_not_found_error_is_rendered() -> None:
    async def scenario() -> None:
        app = _live_app(club_id="missing")
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()

            app.query_one(TabbedContent).active = "fixtures"
            await pilot.pause()

            status = str(
                app.query_one("#fixtures-status", Static).content
            )
            assert "not_found" in status
            assert app.query_one("#fixtures-table").row_count == 0

    asyncio.run(scenario())


def test_no_club_state_explains_the_fix() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()

            panel = app.query_one("#fixtures-panel", FixturesPanel)
            panel.set_enabled(True)
            panel.show_fixtures(FixtureList())

            status = str(
                app.query_one("#fixtures-status", Static).content
            )
            assert "Select a club" in status
            assert app.query_one("#fixtures-view", Button).disabled is True

    asyncio.run(scenario())


def test_fixtures_tab_is_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()

            app.query_one(TabbedContent).active = "fixtures"
            await pilot.pause()

            assert app.query_one("#fixtures-view", Button).disabled is True
            assert app.query_one("#fixtures-refresh", Button).disabled is True
            status = str(
                app.query_one("#fixtures-status", Static).content
            )
            assert "live mode" in status or "--live" in status

    asyncio.run(scenario())


def test_headless_render_includes_fixtures_and_next_match() -> None:
    async def scenario() -> None:
        app = _live_app()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()

            app.query_one(TabbedContent).active = "fixtures"
            await pilot.pause()

            screenshot = _screenshot(app)
            assert "Fixtures" in screenshot
            assert "Next match" in screenshot
            assert "Round 3" in screenshot
            assert "Real Volcán" in screenshot
            # The banner is not clipped at 100x30: the venue label survives.
            assert "(Home)" in screenshot

    asyncio.run(scenario())
