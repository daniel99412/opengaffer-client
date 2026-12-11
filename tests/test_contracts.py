import asyncio
import html
import shlex
import sys

from fake_server import FAKE_SIGN_SERVER
from textual.widgets import Button, Input, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource
from opengaffer_client.session import SessionClient
from opengaffer_client.widgets.squad_table import SquadTable
from opengaffer_client.widgets.transfer_table import TransferTable


def _contract_command(tmp_path, mode: str = "ok") -> str:
    state = tmp_path / f"contract-state-{mode}.json"
    return shlex.join(
        [
            sys.executable,
            "-u",
            "-c",
            FAKE_SIGN_SERVER,
            mode,
            str(state),
        ]
    )


def _contract_app(command: str) -> OpenGafferApp:
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=command),
        auto_connect=False,
        club_id="c1",
        session_client=SessionClient(server_cmd=command),
    )


async def _login(pilot, app: OpenGafferApp) -> None:
    app.query_one(TabbedContent).active = "lobby"
    await pilot.pause()
    app.query_one("#lobby-name", Input).value = "Memo"
    app.query_one("#lobby-password", Input).value = "password123"
    await pilot.click("#lobby-login")
    await app.workers.wait_for_complete()
    await pilot.pause()


async def _claim_and_open_squad(pilot, app: OpenGafferApp) -> None:
    await pilot.click("#lobby-claim")
    await app.workers.wait_for_complete()
    await pilot.pause()
    app.query_one(TabbedContent).active = "squad"
    await pilot.pause()
    table = app.query_one(SquadTable)
    table.move_cursor(row=0)
    await pilot.pause()


def _finances_text(app: OpenGafferApp) -> str:
    return str(app.query_one("#finances-body", Static).content)


def test_renew_contract_updates_squad_and_finances(tmp_path) -> None:
    command = _contract_command(tmp_path)

    async def scenario() -> None:
        app = _contract_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            await _claim_and_open_squad(pilot, app)

            assert app.query_one(SquadTable).row_count == 2
            assert "$20K" in _finances_text(app)

            info = str(app.query_one("#contract-info", Static).content)
            assert "Juan Pérez" in info
            assert "$12k" in info

            app.query_one("#contract-wage", Input).value = "50"
            app.query_one("#contract-years", Input).value = "2"
            await pilot.click("#contract-renew")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(app.query_one("#contract-status", Static).content)
            assert "Renewed" in status
            assert "Juan Pérez" in status
            assert "$50k" in status

            table = app.query_one(SquadTable)
            assert str(table.get_row_at(0)[4]) == "$50k"
            assert app.query_one(SquadTable).row_count == 2

            # The finances panel reloaded with the new annual payroll.
            assert "$58K" in _finances_text(app)

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            for label in ("Contract", "Renew", "Release", "Juan Pérez"):
                assert label in screenshot

    asyncio.run(scenario())


def test_renew_contract_surfaces_budget_exceeded(tmp_path) -> None:
    command = _contract_command(tmp_path, "budget")

    async def scenario() -> None:
        app = _contract_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            await _claim_and_open_squad(pilot, app)

            app.query_one("#contract-wage", Input).value = "999999"
            app.query_one("#contract-years", Input).value = "2"
            await pilot.click("#contract-renew")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(app.query_one("#contract-status", Static).content)
            assert "Budget exceeded" in status
            assert "budget_exceeded" in status

            # The app stays usable: the controls remain enabled and the club
            # squad is unchanged.
            assert app.query_one("#contract-renew", Button).disabled is False
            assert app.query_one(SquadTable).row_count == 2
            assert str(app.query_one(SquadTable).get_row_at(0)[4]) == "$12k"

    asyncio.run(scenario())


def test_release_contract_removes_the_player_and_refreshes(tmp_path) -> None:
    command = _contract_command(tmp_path)

    async def scenario() -> None:
        app = _contract_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            await _claim_and_open_squad(pilot, app)

            await pilot.click("#contract-release")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(app.query_one("#contract-status", Static).content)
            assert "Released" in status
            assert "Juan Pérez" in status
            assert "squad 1" in status

            assert app.query_one(SquadTable).row_count == 1
            assert "$8K" in _finances_text(app)

    asyncio.run(scenario())


def test_release_contract_surfaces_squad_limit(tmp_path) -> None:
    command = _contract_command(tmp_path, "squad_limit")

    async def scenario() -> None:
        app = _contract_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            await _claim_and_open_squad(pilot, app)

            await pilot.click("#contract-release")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(app.query_one("#contract-status", Static).content)
            assert "Squad limit" in status
            assert "squad_limit" in status

            assert app.query_one("#contract-release", Button).disabled is False
            assert app.query_one(SquadTable).row_count == 2

    asyncio.run(scenario())


def test_contract_actions_surface_not_your_club(tmp_path) -> None:
    command = _contract_command(tmp_path, "not_your_club")

    async def scenario() -> None:
        app = _contract_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            await _claim_and_open_squad(pilot, app)

            app.query_one("#contract-wage", Input).value = "40"
            app.query_one("#contract-years", Input).value = "2"
            await pilot.click("#contract-renew")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(app.query_one("#contract-status", Static).content)
            assert "Not your club" in status
            assert "not_your_club" in status

            await pilot.click("#contract-release")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(app.query_one("#contract-status", Static).content)
            assert "Not your club" in status
            assert "not_your_club" in status

    asyncio.run(scenario())


def test_contract_controls_are_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "squad"
            await pilot.pause()

            assert app.query_one("#contract-renew", Button).disabled is True
            assert app.query_one("#contract-release", Button).disabled is True
            note = str(app.query_one("#contract-note", Static).content)
            assert "Demo mode" in note

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            for label in ("Contract", "Renew", "Release", "Demo mode"):
                assert label in screenshot

    asyncio.run(scenario())


def test_money_renders_in_mexican_pesos() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()

            squad = app.query_one(SquadTable)
            wage = str(squad.get_row_at(0)[4])
            assert wage.startswith("$")
            assert wage.endswith("k")

            transfer = app.query_one(TransferTable)
            fee = str(transfer.get_row_at(0)[3])
            assert fee.startswith("$")
            assert fee.endswith("M")

            fee_input = app.query_one("#sign-fee", Input)
            wage_input = app.query_one("#sign-wage", Input)
            assert fee_input.placeholder == "Fee (M$)"
            assert wage_input.placeholder == "Wage (k$)"

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "€" not in screenshot

    asyncio.run(scenario())
