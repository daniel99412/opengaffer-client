import asyncio
import shlex
import sys

import pytest
from fake_server import (
    FAKE_ADVANCE_SERVER,
    FAKE_AI_CONTRACTS_SERVER,
    FAKE_AI_MARKET_SERVER,
    FAKE_CREATE_SERVER,
    FAKE_LIVE_SERVER,
    FAKE_MULTIPLAYER_SERVER,
    FAKE_OFFSEASON_SERVER,
    FAKE_TRAIN_SERVER,
)

from opengaffer_client.session import SessionClient, SessionError


def _command(script: str = FAKE_MULTIPLAYER_SERVER) -> str:
    return shlex.join([sys.executable, "-u", "-c", script])


def _client() -> SessionClient:
    return SessionClient(server_cmd=_command())


def test_login_stores_the_token_in_memory_only() -> None:
    async def scenario() -> None:
        client = _client()
        try:
            assert client.token is None
            assert not client.is_authenticated

            session = await client.create_session("Memo", "password123")

            assert client.token == session.token
            assert client.is_authenticated
            assert client.session_id == "s-memo"
            assert session.account.display_name == "Memo"
            # The token is a secret and never appears in a repr.
            assert session.token
            assert session.token not in repr(session)
        finally:
            await client.close()

        assert client.token is None
        assert client.session_id is None

    asyncio.run(scenario())


def test_worlds_and_seats_are_readable() -> None:
    async def scenario() -> None:
        client = _client()
        try:
            worlds = await client.worlds()
            assert [world.id for world in worlds] == ["w1", "w2"]
            assert worlds[0].name == "Liga MX"

            seats = await client.seats("w1")
            assert [seat.club_id for seat in seats] == ["c1", "c2"]
            assert seats[0].status == "open"
            assert seats[0].version == 1
            assert seats[1].manager_session_id == "s-other"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_claim_succeeds_then_conflicts_with_details() -> None:
    async def scenario() -> None:
        client = _client()
        try:
            await client.create_session("Memo", "password123")
            seat = (await client.seats("w1"))[0]

            claimed = await client.claim("w1", seat.club_id, seat.version)
            assert claimed.status == "human"
            assert claimed.manager_session_id == "s-memo"
            assert claimed.version == seat.version + 1

            with pytest.raises(SessionError) as caught:
                await client.claim("w1", seat.club_id, seat.version)

            assert caught.value.code == "conflict"
            assert caught.value.details["current_version"] == claimed.version
            assert caught.value.details["current_status"] == "human"
            assert caught.value.details["manager_session_id"] == "s-memo"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_host_lease_acquire_renew_and_release() -> None:
    async def scenario() -> None:
        client = _client()
        try:
            await client.create_session("Memo", "password123")

            lease = await client.acquire_host("w1")
            assert lease.epoch == 1
            assert lease.owner_session_id == "s-memo"
            assert lease.expires_at

            renewed = await client.renew_host("w1")
            assert renewed.epoch == lease.epoch
            assert renewed.owner_session_id == "s-memo"

            assert await client.release_host("w1") is True
            with pytest.raises(SessionError) as caught:
                await client.renew_host("w1")
            assert caught.value.code == "not_found"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_invite_requires_the_host_lease_and_shows_a_code_once() -> None:
    async def scenario() -> None:
        client = _client()
        try:
            await client.create_session("Memo", "password123")

            with pytest.raises(SessionError) as caught:
                await client.create_invite("w1")
            assert caught.value.code == "unauthorized"

            await client.acquire_host("w1")
            invite = await client.create_invite("w1")
            assert invite.code == "invite-code-1"
            assert invite.code not in repr(invite)
        finally:
            await client.close()

    asyncio.run(scenario())


def test_join_invite_logged_out_returns_and_stores_a_token() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command(FAKE_CREATE_SERVER))
        try:
            result = await client.join_invite(
                "invite-code-1", "Memo", "password123"
            )

            assert client.token == "tok-s-memo"
            assert result.token == "tok-s-memo"
            assert result.token not in repr(result)
            assert result.session_id == "s-memo"
            assert result.account.display_name == "Memo"
            assert result.world.id == "w2"
            assert result.world.name == "Copa Invitación"
            assert result.role == "manager"
            assert result.invite["code"] == "invite-code-1"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_join_invite_logged_in_keeps_the_existing_token() -> None:
    async def scenario() -> None:
        client = SessionClient(server_cmd=_command(FAKE_CREATE_SERVER))
        try:
            await client.create_session("Memo", "password123")
            result = await client.join_invite("invite-code-1")

            assert client.token == "tok-s-memo"
            # The server only returns a token for a freshly created account.
            assert result.token == ""
            assert result.world.id == "w2"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_authenticated_methods_require_a_token() -> None:
    async def scenario() -> None:
        # No transport is started because the client rejects this locally.
        client = SessionClient(server_cmd="definitely-not-a-real-binary")
        try:
            with pytest.raises(SessionError) as caught:
                await client.claim("w1", "c1", 1)
            assert caught.value.code == "unauthorized"
            assert "log in" in caught.value.message

            with pytest.raises(SessionError):
                await client.acquire_host("w1")

            with pytest.raises(SessionError):
                await client.release_host("w1")
        finally:
            await client.close()

    asyncio.run(scenario())


def test_revoke_clears_the_token() -> None:
    async def scenario() -> None:
        client = _client()
        try:
            await client.create_session("Memo", "password123")
            assert client.is_authenticated

            assert await client.revoke_session() is True
            assert client.token is None
            assert client.session_id is None
        finally:
            await client.close()

    asyncio.run(scenario())


def _advance_client(tmp_path, mode: str = "advance") -> SessionClient:
    state = tmp_path / f"state-{mode}.json"
    command = shlex.join(
        [
            sys.executable,
            "-u",
            "-c",
            FAKE_ADVANCE_SERVER,
            mode,
            str(state),
        ]
    )
    return SessionClient(server_cmd=command)


def test_advance_requires_the_host_lease_and_parses_results(tmp_path) -> None:
    async def scenario() -> None:
        client = _advance_client(tmp_path)
        try:
            await client.create_session("Memo", "password123")

            with pytest.raises(SessionError) as caught:
                await client.advance("w1", "s1")
            assert caught.value.code == "unauthorized"

            await client.acquire_host("w1")
            result = await client.advance("w1", "s1")

            assert result.world_id == "w1"
            assert result.season_id == "s1"
            assert result.rounds == (1,)
            assert len(result.results) == 1
            match = result.results[0]
            assert match.home_club == "Real Volcán"
            assert match.away_club == "Deportivo Nopal"
            assert (match.home_goals, match.away_goals) == (2, 1)
            assert len(match.digest) == 64
            assert result.standings
            assert result.standings[0].club == "Real Volcán"
            assert result.standings[0].played == 1
        finally:
            await client.close()

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("mode", "code"),
    [("lease_held", "lease_held"), ("season_complete", "season_complete")],
)
def test_advance_surfaces_lease_and_season_errors(tmp_path, mode, code) -> None:
    async def scenario() -> None:
        client = _advance_client(tmp_path, mode)
        try:
            await client.create_session("Memo", "password123")
            await client.acquire_host("w1")

            with pytest.raises(SessionError) as caught:
                await client.advance("w1", "s1")

            assert caught.value.code == code
        finally:
            await client.close()

    asyncio.run(scenario())


def _live_client() -> SessionClient:
    return SessionClient(
        server_cmd=shlex.join([sys.executable, "-u", "-c", FAKE_LIVE_SERVER])
    )


def test_match_report_is_read_only_and_parses_the_document() -> None:
    async def scenario() -> None:
        client = _live_client()
        try:
            # No session token is needed to inspect a played fixture.
            assert not client.is_authenticated

            report = await client.match_report("w1", "f1")

            assert report.world_id == "w1"
            assert report.fixture_id == "f1"
            assert report.home_club_name == "Real Volcán"
            assert report.away_club_name == "Atlético Cañón"
            assert (report.home_goals, report.away_goals) == (2, 1)
            assert report.home_scorers == ("Luis Ramírez",)
            assert report.away_scorers == ("Juan Pérez",)
            assert report.events[0].minute == 12
            assert report.events[0].kind == "goal"
            assert report.events[-1].kind == "full_time"
            assert report.trace_hash == "deadbeefcafebabe"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_match_report_surfaces_not_found() -> None:
    async def scenario() -> None:
        client = _live_client()
        try:
            with pytest.raises(SessionError) as caught:
                await client.match_report("w1", "missing")
            assert caught.value.code == "not_found"
        finally:
            await client.close()

    asyncio.run(scenario())


def _ai_market_client(tmp_path, mode: str = "ok") -> SessionClient:
    state = tmp_path / f"ai-state-{mode}.json"
    command = shlex.join(
        [
            sys.executable,
            "-u",
            "-c",
            FAKE_AI_MARKET_SERVER,
            mode,
            str(state),
        ]
    )
    return SessionClient(server_cmd=command)


def test_ai_market_requires_the_host_lease_and_parses_moves(tmp_path) -> None:
    async def scenario() -> None:
        client = _ai_market_client(tmp_path)
        try:
            await client.create_session("Memo", "password123")

            with pytest.raises(SessionError) as caught:
                await client.ai_market("w1", "s1")
            assert caught.value.code == "unauthorized"

            await client.acquire_host("w1")
            result = await client.ai_market("w1", "s1", max_moves=2)

            assert result.move_count == 1
            assert result.clubs_changed == 1
            move = result.moves[0]
            assert move.club_id == "c1"
            assert move.club_name == "Atlético Cañón"
            assert move.player_id == "p5"
            assert move.player_name == "Ana Keeper"
            assert move.from_club_id == ""
            assert move.is_free_agent is True
            assert move.fee_cents == 0
            assert move.reason == "goalkeeper shortage"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_ai_contracts_requires_the_host_lease_and_parses_rows(tmp_path) -> None:
    async def scenario() -> None:
        state = tmp_path / "ai-contracts-client.json"
        command = shlex.join(
            [
                sys.executable,
                "-u",
                "-c",
                FAKE_AI_CONTRACTS_SERVER,
                "ok",
                str(state),
            ]
        )
        client = SessionClient(server_cmd=command)
        try:
            await client.create_session("Memo", "password123")

            with pytest.raises(SessionError) as caught:
                await client.ai_contracts("w1", "s1")
            assert caught.value.code == "unauthorized"

            await client.acquire_host("w1")
            result = await client.ai_contracts("w1", "s1")

            assert result.renewal_count == 1
            assert result.release_count == 1
            assert result.clubs_changed == 1

            renewal = result.top_renewal
            assert renewal is not None
            assert renewal.club_id == "c1"
            assert renewal.club_name == "Atlético Cañón"
            assert renewal.player_id == "p1"
            assert renewal.player_name == "Juan Pérez"
            assert renewal.old_wage_cents == 110000000
            assert renewal.new_wage_cents == 120000000
            assert renewal.old_years_remaining == 2
            assert renewal.new_years_remaining == 4

            release = result.releases[0]
            assert release.club_id == "c1"
            assert release.player_name == "Diego Cruz"
            assert release.reason == "aging veteran"
            # The protocol example carries these extra fields on releases.
            assert release.old_wage_cents == 50000000
            assert release.old_years_remaining == 1
        finally:
            await client.close()

    asyncio.run(scenario())


def _offseason_client(tmp_path, mode: str = "ok") -> SessionClient:
    state = tmp_path / f"offseason-state-{mode}.json"
    command = shlex.join(
        [
            sys.executable,
            "-u",
            "-c",
            FAKE_OFFSEASON_SERVER,
            mode,
            str(state),
        ]
    )
    return SessionClient(server_cmd=command)


def test_offseason_requires_the_host_lease_and_parses_the_result(
    tmp_path,
) -> None:
    async def scenario() -> None:
        client = _offseason_client(tmp_path)
        try:
            await client.create_session("Memo", "password123")

            with pytest.raises(SessionError) as caught:
                await client.offseason("w1", "s1")
            assert caught.value.code == "unauthorized"

            await client.acquire_host("w1")
            result = await client.offseason("w1", "s1")

            assert result.world_id == "w1"
            assert result.season_id == "s1"
            assert result.finished is True
            assert result.champion_name == "Real Volcán"
            assert result.expired_count == 1
            assert result.expired[0].player_name == "Luis Ramírez"
            assert result.renewed_count == 1
            assert result.renewed[0].years == 2
            assert result.youth_count == 1
            assert result.youth[0].potential == 80
            assert result.best_improver is not None
            assert result.best_improver.before == 80
            assert result.best_improver.after == 83
            assert result.best_improver.delta == 3
            assert result.next_season is not None
            assert result.next_season.id == "s2"
            assert result.next_season.name == "2027-28"
            assert result.next_season.fixtures == 28
            assert result.fixtures_created == 28
            assert result.fixtures == 28
            assert result.digest
        finally:
            await client.close()

    asyncio.run(scenario())


def _create_client(tmp_path, mode: str = "ok") -> SessionClient:
    state = tmp_path / f"create-state-{mode}.json"
    command = shlex.join(
        [
            sys.executable,
            "-u",
            "-c",
            FAKE_CREATE_SERVER,
            mode,
            str(state),
        ]
    )
    return SessionClient(server_cmd=command)


def test_create_world_requires_login_and_parses_the_result(tmp_path) -> None:
    async def scenario() -> None:
        client = _create_client(tmp_path)
        try:
            with pytest.raises(SessionError) as caught:
                await client.create_world("Liga Nueva", seed=42)
            assert caught.value.code == "unauthorized"

            await client.create_session("Memo", "password123")
            result = await client.create_world("Liga Nueva", seed=42)

            assert result.world_id == "w2"
            assert result.season_id == "s2"
            assert result.name == "Liga Nueva"
            assert result.clubs == 18
            assert result.players == 360
            assert result.fixtures == 306
            assert result.seats == 18
            assert result.free_agents == 24
            assert result.host_epoch == 1
        finally:
            await client.close()

    asyncio.run(scenario())


def test_create_world_surfaces_server_errors(tmp_path) -> None:
    async def scenario() -> None:
        client = _create_client(tmp_path, "catalog_missing")
        try:
            await client.create_session("Memo", "password123")
            with pytest.raises(SessionError) as caught:
                await client.create_world("Liga Nueva")
            assert caught.value.code == "catalog_missing"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_train_requires_the_host_lease_and_parses_the_result(tmp_path) -> None:
    async def scenario() -> None:
        state = tmp_path / "training-client-state.json"
        command = shlex.join(
            [
                sys.executable,
                "-u",
                "-c",
                FAKE_TRAIN_SERVER,
                "ok",
                str(state),
            ]
        )
        client = SessionClient(server_cmd=command)
        try:
            with pytest.raises(SessionError) as caught:
                await client.train("w1", "s1")
            assert caught.value.code == "unauthorized"

            await client.create_session("Memo", "password123")
            await client.acquire_host("w1")

            result = await client.train("w1", "s1")
            assert result.world_id == "w1"
            assert result.season_id == "s1"
            assert result.week == 3
            assert result.players == 2
            assert result.improved == 1
            assert result.declined == 0
            assert result.unchanged == 1
            assert result.clubs_changed == 1
            assert result.change_count == 1

            change = result.changes[0]
            assert change.player_name == "Juan Pérez"
            assert change.old_ability == 80
            assert change.new_ability == 83
            assert change.old_potential == 85
            assert change.new_potential == 85
            assert change.delta == 3

            assert result.top_improver is not None
            assert result.top_improver.delta == 3
            assert result.top_decliners == ()

            with pytest.raises(SessionError) as caught:
                await client.train("w1", "s1")
            assert caught.value.code == "conflict"
            assert caught.value.details["week"] == 3
        finally:
            await client.close()

    asyncio.run(scenario())


def test_matchday_parses_completed_and_started(tmp_path) -> None:
    async def scenario() -> None:
        completed_client = _advance_client(tmp_path)
        try:
            await completed_client.create_session("Memo", "password123")
            await completed_client.acquire_host("w1")
            completed = await completed_client.matchday("w1", "s1")
            assert completed.status == "completed"
            assert completed.round == 1
            assert len(completed.results) == 1
            assert completed.results[0].home_club == "Real Volcán"
            assert completed.results[0].home_goals == 2
            assert completed.standings
            assert completed.standings[0].club == "Real Volcán"
        finally:
            await completed_client.close()

        started_client = _advance_client(tmp_path, "matchday")
        try:
            await started_client.create_session("Memo", "password123")
            await started_client.acquire_host("w1")
            started = await started_client.matchday("w1", "s1")
            assert started.status == "matchday"
            assert started.round == 3
            assert len(started.live_fixtures) == 1
            fixture = started.live_fixtures[0]
            assert fixture.fixture_id == "f3"
            assert fixture.home_club_name == "Real Volcán"
            assert fixture.away_club_name == "Deportivo Nopal"
            assert fixture.label == "Real Volcán vs Deportivo Nopal"
            assert fixture.involves("c1") is True
            assert fixture.involves("c9") is False
        finally:
            await started_client.close()

    asyncio.run(scenario())


def test_session_login_and_world_list_your_clubs() -> None:
    async def scenario() -> None:
        client = _client()
        try:
            created = await client.create_session("Memo", "password123")
            assert created.account.id == "a-memo"

            # Duplicate display names are rejected by session.create.
            with pytest.raises(SessionError) as conflict:
                await client.create_session("Memo", "password123")
            assert conflict.value.code == "conflict"

            seat = (await client.seats("w1"))[0]
            claimed = await client.claim("w1", seat.club_id, seat.version)
            assert claimed.manager_account_id == "a-memo"
            assert claimed.manager_session_id == "s-memo"

            worlds = await client.worlds()
            w1 = next(world for world in worlds if world.id == "w1")
            assert [club.club_id for club in w1.your_clubs] == ["c1"]
            assert w1.your_clubs[0].club_name == "Atlético Cañón"
            w2 = next(world for world in worlds if world.id == "w2")
            assert w2.your_clubs == ()

            # A new session for the same account still owns the club.
            issued = await client.login("Memo", "password123")
            assert issued.account.id == "a-memo"
            assert issued.session_id != "s-memo"
            worlds = await client.worlds()
            w1 = next(world for world in worlds if world.id == "w1")
            assert [club.club_id for club in w1.your_clubs] == ["c1"]

            with pytest.raises(SessionError) as wrong:
                await client.login("Memo", "badpassword")
            assert wrong.value.code == "unauthorized"

            with pytest.raises(SessionError) as missing:
                await client.login("Nadie", "password123")
            assert missing.value.code == "not_found"
        finally:
            await client.close()

    asyncio.run(scenario())
