import asyncio
import html
import shlex
import sys

from fake_server import FAKE_LIVE_SERVER
from textual.widgets import Button, Input, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource


def _live_app() -> OpenGafferApp:
    command = shlex.join([sys.executable, "-u", "-c", FAKE_LIVE_SERVER])
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=command),
        auto_connect=False,
        club_id="c1",
    )


def _demo_app() -> OpenGafferApp:
    return OpenGafferApp(auto_connect=False)


def test_match_report_renders_score_scorers_and_events() -> None:
    async def scenario() -> None:
        app = _live_app()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            app.query_one(TabbedContent).active = "match"
            await pilot.pause()
            app.query_one("#match-fixture", Input).value = "f1"
            await pilot.click("#match-load")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(
                app.query_one("#match-report-status", Static).content
            )
            assert "Round 1" in status

            body = str(
                app.query_one("#match-report-body", Static).content
            )
            assert "Real Volcán 2–1 Atlético Cañón" in body
            assert "Scorers" in body
            assert "Luis Ramírez" in body
            assert "Juan Pérez" in body
            assert "12'" in body
            assert "Goal" in body
            assert "Yellow card" in body
            assert "Red card" in body
            assert "Injury" in body
            assert "Full time" in body
            assert "Cards" in body
            assert "Injuries" in body

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Match report" in screenshot
            assert "Real Volcán 2–1 Atlético Cañón" in screenshot
            assert "12'" in screenshot
            assert "Goal" in screenshot

    asyncio.run(scenario())


def test_match_report_not_found_shows_a_clear_message() -> None:
    async def scenario() -> None:
        app = _live_app()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            app.query_one(TabbedContent).active = "match"
            await pilot.pause()
            app.query_one("#match-fixture", Input).value = "missing"
            await pilot.click("#match-load")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(
                app.query_one("#match-report-status", Static).content
            )
            assert "Match missing not found" in status
            assert str(
                app.query_one("#match-report-body", Static).content
            ) == ""

    asyncio.run(scenario())


def test_match_report_requires_a_fixture_id() -> None:
    async def scenario() -> None:
        app = _live_app()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            app.query_one(TabbedContent).active = "match"
            await pilot.pause()
            await pilot.click("#match-load")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(
                app.query_one("#match-report-status", Static).content
            )
            assert "Enter a fixture id" in status

    asyncio.run(scenario())


def test_match_report_is_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        app = _demo_app()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()

            app.query_one(TabbedContent).active = "match"
            await pilot.pause()

            assert app.query_one("#match-fixture", Input).disabled is True
            assert app.query_one("#match-load", Button).disabled is True
            status = str(
                app.query_one("#match-report-status", Static).content
            )
            assert "live mode" in status

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Match report" in screenshot
            assert "live mode" in screenshot

    asyncio.run(scenario())
