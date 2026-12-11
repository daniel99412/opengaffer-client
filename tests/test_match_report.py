import asyncio
import html
import shlex
import sys

from fake_server import FAKE_LIVE_SERVER
from textual.widgets import Button, Input, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import (
    LiveDataSource,
    MatchEvent,
    MatchReport,
    parse_match_report,
)
from opengaffer_client.widgets.match_report import render_match_report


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


def test_match_report_renders_stats_assists_and_player_names() -> None:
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

            body = str(
                app.query_one("#match-report-body", Static).content
            )
            assert "Stats" in body
            assert "Possession 55%–45%" in body
            assert "Shots 12–8" in body
            assert "On target 6–3" in body
            assert "Corners 5–2" in body
            assert "Fouls 9–11" in body
            assert "Assists" in body
            assert "Ana Keeper" in body
            assert "Mateo Sol" in body
            assert "Half time" in body
            # Event lines show the player name, not the raw player id.
            assert "Luis Ramírez" in body
            assert "p2" not in body

    asyncio.run(scenario())


def test_render_legacy_report_without_stats_or_assists() -> None:
    report = MatchReport(
        round=1,
        leg=1,
        home_club_name="Real Volcán",
        away_club_name="Atlético Cañón",
        home_goals=2,
        away_goals=1,
        events=(
            MatchEvent(
                minute=12,
                kind="goal",
                team="Real Volcán",
                player="Luis Ramírez",
                detail="right foot",
            ),
        ),
        home_scorers=("Luis Ramírez",),
        away_scorers=("Juan Pérez",),
        cards=("Juan Pérez 34'",),
        trace_hash="deadbeefcafebabe",
    )

    body = render_match_report(report)

    assert "Real Volcán 2–1 Atlético Cañón" in body
    assert "Scorers" in body
    assert "Luis Ramírez" in body
    assert "Goal" in body
    assert "Stats" not in body
    assert "Assists" not in body


def test_parse_legacy_report_defaults_optional_fields() -> None:
    report = parse_match_report(
        {
            "round": 1,
            "report": {
                "events": [
                    {"minute": 12, "kind": "goal", "player": "p2"},
                ],
            },
        }
    )

    assert report.stats is None
    assert report.assists == ()
    assert report.events[0].player_name == ""


def test_parse_report_with_stats_assists_and_player_names() -> None:
    report = parse_match_report(
        {
            "round": 1,
            "report": {
                "stats": {
                    "possession_home": 55,
                    "possession_away": 45,
                    "shots_home": 12,
                    "shots_away": 8,
                    "shots_on_target_home": 6,
                    "shots_on_target_away": 3,
                    "corners_home": 5,
                    "corners_away": 2,
                    "fouls_home": 9,
                    "fouls_away": 11,
                },
                "assists": [
                    {
                        "player_id": "p7",
                        "player_name": "Ana Keeper",
                        "team": "Real Volcán",
                        "minute": 12,
                    },
                ],
                "events": [
                    {
                        "minute": 12,
                        "kind": "goal",
                        "player": "p2",
                        "player_name": "Luis Ramírez",
                    },
                ],
            },
        }
    )

    assert report.stats is not None
    assert report.stats.possession_home == 55
    assert report.stats.possession_away == 45
    assert report.stats.shots_on_target_home == 6
    assert report.stats.fouls_away == 11
    assert report.assists[0].player_name == "Ana Keeper"
    assert report.assists[0].minute == 12
    assert report.events[0].player_name == "Luis Ramírez"


def test_half_time_event_is_labelled_half_time() -> None:
    report = MatchReport(events=(MatchEvent(minute=45, kind="half_time"),))

    body = render_match_report(report)

    assert "Half time" in body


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
