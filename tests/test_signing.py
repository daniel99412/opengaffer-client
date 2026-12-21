import asyncio
import html
import shlex
import sys

import pytest
from fake_server import FAKE_SIGN_SERVER
from textual.widgets import Button, Input, Static, TabbedContent

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.data_source import LiveDataSource
from opengaffer_client.session import SessionClient, SessionError
from opengaffer_client.widgets.lobby_pane import LobbyPane
from opengaffer_client.widgets.squad_table import SquadTable
from opengaffer_client.widgets.standings_table import StandingsTable
from opengaffer_client.widgets.transfer_table import TransferTable


def _sign_command(tmp_path, mode: str = "ok") -> str:
    state = tmp_path / f"sign-state-{mode}.json"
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


def test_paid_signing_updates_contracts_and_the_market(tmp_path) -> None:
    command = _sign_command(tmp_path)

    async def scenario() -> None:
        client = SessionClient(server_cmd=command)
        source = LiveDataSource(server_cmd=command)
        try:
            await client.create_session("Memo", "password123")
            seat = (await client.seats("w1"))[0]
            await client.claim("w1", seat.club_id, seat.version)

            before = await source.squad("w1", "c1")
            assert len(before.players) == 2

            result = await client.sign_transfer(
                "w1",
                "p1",
                "c1",
                1_500_000_000,
                3_400_000,
                3,
                from_club_id="c2",
                season_id="s1",
            )

            assert result.transfer.player_id == "p1"
            assert result.transfer.from_club_id == "c2"
            assert result.transfer.to_club_id == "c1"
            assert result.transfer.fee_cents == 1_500_000_000
            assert not result.transfer.is_free_agent
            assert result.buyer is not None
            assert result.buyer.club_id == "c1"
            assert result.seller is not None
            assert result.seller.club_id == "c2"
            assert result.contract.active is True
            assert result.contract.years_remaining == 3

            after = await source.squad("w1", "c1")
            names = [player.name for player in after.players]
            assert len(after.players) == 3
            assert "Luis Ramírez" in names

            transfers = await source.transfers("w1", "s1")
            assert transfers[0].player == "Luis Ramírez"
            assert transfers[0].player_id == "p1"
            assert transfers[0].to_club_id == "c1"
            assert transfers[0].fee == 15.0
        finally:
            await client.close()
            await source.close()

    asyncio.run(scenario())


def test_free_agent_signing_has_no_seller(tmp_path) -> None:
    command = _sign_command(tmp_path)

    async def scenario() -> None:
        client = SessionClient(server_cmd=command)
        source = LiveDataSource(server_cmd=command)
        try:
            await client.create_session("Memo", "password123")
            seat = (await client.seats("w1"))[0]
            await client.claim("w1", seat.club_id, seat.version)

            result = await client.sign_transfer(
                "w1",
                "p2",
                "c1",
                0,
                1_000_000,
                2,
                from_club_id=None,
            )

            assert result.transfer.is_free_agent
            assert result.transfer.from_club_id == ""
            assert result.seller is None
            assert result.transfer.fee_cents == 0

            transfers = await source.transfers("w1", "s1")
            assert transfers[0].player == "Mateo Libre"
            assert transfers[0].from_club_id == ""
        finally:
            await client.close()
            await source.close()

    asyncio.run(scenario())


def test_signing_surfaces_budget_and_authorization_errors(tmp_path) -> None:
    command = _sign_command(tmp_path)

    async def scenario() -> None:
        client = SessionClient(server_cmd=command)
        try:
            await client.create_session("Memo", "password123")
            seat = (await client.seats("w1"))[0]
            await client.claim("w1", seat.club_id, seat.version)

            with pytest.raises(SessionError) as caught:
                await client.sign_transfer(
                    "w1",
                    "p1",
                    "c1",
                    99_000_000_000,
                    3_400_000,
                    3,
                    from_club_id="c2",
                )
            assert caught.value.code == "budget_exceeded"

            # c2's seat belongs to another session and we hold no lease.
            with pytest.raises(SessionError) as caught:
                await client.sign_transfer(
                    "w1",
                    "p3",
                    "c2",
                    0,
                    1_000_000,
                    2,
                    from_club_id="c1",
                )
            assert caught.value.code == "not_your_club"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_signing_without_a_seat_or_lease_requires_the_host(tmp_path) -> None:
    command = _sign_command(tmp_path)

    async def scenario() -> None:
        client = SessionClient(server_cmd=command)
        try:
            await client.create_session("Memo", "password123")

            with pytest.raises(SessionError) as caught:
                await client.sign_transfer(
                    "w1",
                    "p2",
                    "c1",
                    0,
                    1_000_000,
                    2,
                    from_club_id=None,
                )
            assert caught.value.code == "lease_required"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_signing_surfaces_squad_limit(tmp_path) -> None:
    command = _sign_command(tmp_path, "squad_limit")

    async def scenario() -> None:
        client = SessionClient(server_cmd=command)
        try:
            await client.create_session("Memo", "password123")
            seat = (await client.seats("w1"))[0]
            await client.claim("w1", seat.club_id, seat.version)

            with pytest.raises(SessionError) as caught:
                await client.sign_transfer(
                    "w1",
                    "p1",
                    "c1",
                    0,
                    1_000_000,
                    2,
                    from_club_id="c2",
                )
            assert caught.value.code == "squad_limit"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_signing_without_a_token_is_rejected_locally(tmp_path) -> None:
    client = SessionClient(server_cmd=_sign_command(tmp_path))

    async def scenario() -> None:
        try:
            with pytest.raises(SessionError) as caught:
                await client.sign_transfer("w1", "p2", "c1", 0, 1_000_000, 2)
            assert caught.value.code == "unauthorized"
            assert "log in" in caught.value.message
        finally:
            await client.close()

    asyncio.run(scenario())


async def _login(pilot, app: OpenGafferApp) -> None:
    app.query_one(TabbedContent).active = "lobby"
    await pilot.pause()
    app.query_one("#lobby-name", Input).value = "Memo"
    app.query_one("#lobby-password", Input).value = "password123"
    await pilot.click("#lobby-login")
    await app.workers.wait_for_complete()
    await pilot.pause()


def _sign_app(command: str) -> OpenGafferApp:
    return OpenGafferApp(
        data_source=LiveDataSource(server_cmd=command),
        auto_connect=False,
        club_id="c1",
        session_client=SessionClient(server_cmd=command),
    )


def test_signing_panel_signs_and_refreshes_transfers_squad_and_table(
    tmp_path,
) -> None:
    command = _sign_command(tmp_path)

    async def scenario() -> None:
        app = _sign_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            assert app.query_one(SquadTable).row_count == 2
            initial_transfers = app.query_one(TransferTable).row_count

            await _login(pilot, app)
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

            app.query_one(TabbedContent).active = "transfers"
            await pilot.pause()

            button = app.query_one("#sign-submit", Button)
            assert button.disabled is False

            app.query_one("#sign-player", Input).value = "p1"
            app.query_one("#sign-from", Input).value = "c2"
            app.query_one("#sign-to", Input).value = "c1"
            app.query_one("#sign-fee", Input).value = "15"
            app.query_one("#sign-wage", Input).value = "34"
            app.query_one("#sign-years", Input).value = "3"

            await pilot.click("#sign-submit")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(app.query_one("#sign-status", Static).content)
            assert "Signed" in status
            assert "Luis Ramírez" in status
            assert "Deportivo Nopal" in status
            assert "Atlético Cañón" in status
            assert "$15M" in status

            assert app.query_one(SquadTable).row_count == 3
            table = app.query_one(TransferTable)
            assert table.row_count == initial_transfers + 1
            names = [
                str(table.get_row_at(index)[0])
                for index in range(table.row_count)
            ]
            assert "Luis Ramírez" in names
            # The standings view was refreshed too, still two clubs.
            assert app.query_one(StandingsTable).row_count == 2

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            for label in ("Sign a player", "Sign", "Luis Ramírez"):
                assert label in screenshot

    asyncio.run(scenario())


def test_signing_panel_shows_budget_and_club_errors(tmp_path) -> None:
    command = _sign_command(tmp_path)

    async def scenario() -> None:
        app = _sign_app(command)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await _login(pilot, app)
            await pilot.click("#lobby-claim")
            await app.workers.wait_for_complete()
            await pilot.pause()

            # Drop the auto-acquired host lease so the second signing hits
            # the club-ownership check instead of the host-lease bypass.
            from opengaffer_client.widgets.world_panel import WorldPanel

            await app.query_one(WorldPanel)._release()
            await app.workers.wait_for_complete()
            await pilot.pause()

            app.query_one(TabbedContent).active = "transfers"
            await pilot.pause()

            app.query_one("#sign-player", Input).value = "p1"
            app.query_one("#sign-from", Input).value = "c2"
            app.query_one("#sign-to", Input).value = "c1"
            app.query_one("#sign-fee", Input).value = "999"
            app.query_one("#sign-wage", Input).value = "34"
            app.query_one("#sign-years", Input).value = "3"
            await pilot.click("#sign-submit")
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(app.query_one("#sign-status", Static).content)
            assert "Budget exceeded" in status
            assert "budget_exceeded" in status

            app.query_one("#sign-player", Input).value = "p3"
            app.query_one("#sign-from", Input).value = "c1"
            app.query_one("#sign-to", Input).value = "c2"
            app.query_one("#sign-fee", Input).value = "0"
            app.query_one("#sign-submit", Button).press()
            await app.workers.wait_for_complete()
            await pilot.pause()

            status = str(app.query_one("#sign-status", Static).content)
            assert "Not your club" in status
            assert "not_your_club" in status

    asyncio.run(scenario())


def test_signing_panel_is_disabled_in_demo_mode() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            app.query_one(TabbedContent).active = "transfers"
            await pilot.pause()

            assert app.query_one("#sign-submit", Button).disabled is True
            hint = str(app.query_one("#sign-hint", Static).content)
            assert "Demo mode" in hint

            screenshot = html.unescape(app.export_screenshot()).replace(
                "\u00a0", " "
            )
            assert "Sign a player" in screenshot
            assert "Demo mode" in screenshot

    asyncio.run(scenario())
