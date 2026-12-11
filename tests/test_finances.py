import asyncio
import html
import shlex
import sys

from fake_server import FAKE_LIVE_SERVER
from textual.widgets import Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource
from opengaffer_client.widgets.finances_panel import (
    NO_ENTRIES_NOTICE,
    FinancesPanel,
    format_money,
)
from opengaffer_client.widgets.squad_table import SquadTable
from opengaffer_client.widgets.standings_table import StandingsTable


def _finances_command(tmp_path, mode: str | None = None) -> str:
    args = [sys.executable, "-u", "-c", FAKE_LIVE_SERVER]
    if mode is not None:
        args.append(mode)
    return shlex.join(args)


def _finances_app(command: str, club_id: str | None = "c1") -> OpenGafferApp:
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=command),
        auto_connect=False,
        club_id=club_id,
    )


async def _open_finances(pilot, app: OpenGafferApp) -> None:
    app.query_one(TabbedContent).active = "finances"
    await pilot.pause()


def _status_text(app: OpenGafferApp) -> str:
    return str(app.query_one("#finances-status", Static).content)


def _body_text(app: OpenGafferApp) -> str:
    return str(app.query_one("#finances-body", Static).content)


def test_format_money_renders_compact_signed_pesos() -> None:
    assert format_money(0) == "$0"
    assert format_money(137_000_000) == "$1.37M"
    assert format_money(-890_000_000) == "-$8.9M"
    assert format_money(260_954_382_36) == "$260.95M"
    assert format_money(101_588_800_000) == "$1.02B"
    assert format_money(13_650_000) == "$136.5K"


def test_live_data_source_reads_club_finances(tmp_path) -> None:
    command = _finances_command(tmp_path)

    async def scenario() -> None:
        source = LiveDataSource(server_cmd=command)
        try:
            finances = await source.clubs_finances("w1", "c1", "s1")
        finally:
            await source.close()

        assert finances.world_id == "w1"
        assert finances.club_id == "c1"
        assert finances.season_id == "s1"
        assert finances.budget_cents == 26_095_438_236
        assert finances.wage_budget_cents == 57_800_000_000
        assert finances.annual_wage_cents == 101_588_800_000
        assert finances.totals.matchday == 1_365_000_000
        assert finances.totals.wages == -5_975_811_764
        assert finances.totals.net == -4_610_811_764
        assert len(finances.entries) == 2

        wages = finances.entries[0]
        assert wages.entry_kind == "wages"
        assert wages.amount_cents == -5_975_811_764
        assert wages.fixture_id is None
        assert wages.description == "Wages (round 3)"

        matchday = finances.entries[1]
        assert matchday.entry_kind == "matchday"
        assert matchday.amount_cents == 1_365_000_000
        assert matchday.fixture_id == "f1"

    asyncio.run(scenario())


def test_finances_tab_renders_budget_totals_and_entries(tmp_path) -> None:
    command = _finances_command(tmp_path)

    async def scenario() -> None:
        app = _finances_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_finances(pilot, app)

            title = str(app.query_one("#finances-title", Static).content)
            assert "Finances" in title
            assert "Atlético Cañón" in title

            body = _body_text(app)
            assert "$260.95M" in body  # budget
            assert "$578M" in body  # wage budget
            assert "$1.02B" in body  # annual wages
            assert "Wages -$59.76M" in body  # season total
            assert "Net -$46.11M" in body
            assert "Wages (round 3)" in body  # ledger entry
            assert "Away gate (round 3)" in body
            assert _status_text(app) == ""

    asyncio.run(scenario())


def test_finances_unknown_club_shows_not_found_and_keeps_app_usable(
    tmp_path,
) -> None:
    command = _finances_command(tmp_path)

    async def scenario() -> None:
        app = _finances_app(command, club_id="missing")
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_finances(pilot, app)

            status = _status_text(app)
            assert "Not found" in status
            assert "not_found" in status

            # The rest of the live view still rendered.
            assert app.query_one(StandingsTable).row_count == 2
            assert app.query_one(SquadTable).row_count == 2

    asyncio.run(scenario())


def test_finances_database_error_is_reported_without_breaking_the_app(
    tmp_path,
) -> None:
    command = _finances_command(tmp_path, "finances_db_down")

    async def scenario() -> None:
        app = _finances_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_finances(pilot, app)

            status = _status_text(app)
            assert "Database unavailable" in status
            assert "database_unavailable" in status

            assert app.query_one(StandingsTable).row_count == 2
            assert app.query_one(SquadTable).row_count == 2

    asyncio.run(scenario())


def test_finances_empty_ledger_shows_a_clear_notice(tmp_path) -> None:
    command = _finances_command(tmp_path, "empty_ledger")

    async def scenario() -> None:
        app = _finances_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_finances(pilot, app)

            body = _body_text(app)
            assert NO_ENTRIES_NOTICE in body
            assert "$260.95M" in body

    asyncio.run(scenario())


def test_finances_without_a_club_shows_the_empty_state(tmp_path) -> None:
    command = _finances_command(tmp_path, "no_clubs")

    async def scenario() -> None:
        app = _finances_app(command, club_id=None)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_finances(pilot, app)

            assert "Select a club" in _status_text(app)
            assert app.query_one("#finances-panel", FinancesPanel)

    asyncio.run(scenario())


def test_finances_is_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await _open_finances(pilot, app)

            status = _status_text(app)
            assert "Demo mode" in status
            assert "--live" in status

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Finances" in screenshot
            assert "Demo mode" in screenshot

    asyncio.run(scenario())


def test_finances_headless_render_shows_budget_and_a_ledger_entry(
    tmp_path,
) -> None:
    command = _finances_command(tmp_path)

    async def scenario() -> None:
        app = _finances_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _open_finances(pilot, app)

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "$260.95M" in screenshot
            assert "Wages (round 3)" in screenshot
            assert "Recent entries" in screenshot

            panel = app.query_one("#finances-panel", FinancesPanel)
            assert panel.region.right <= app.size.width
            assert panel.region.bottom <= app.size.height

    asyncio.run(scenario())
