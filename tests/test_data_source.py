import asyncio
import shlex
import sys

import pytest
from fake_server import FAKE_ERROR_SERVER, FAKE_LIVE_SERVER

from opengaffer_client.app import _champion_id, _champion_name, select_live_world
from opengaffer_client.data_source import (
    DataSourceError,
    DemoDataSource,
    LiveDataSource,
    NotFoundError,
    SeasonInfo,
    WorldInfo,
    parse_match_report,
)
from opengaffer_client.demo_data import WORLD


def _live(script: str, mode: str | None = None) -> LiveDataSource:
    args = [sys.executable, "-u", "-c", script]
    if mode is not None:
        args.append(mode)
    command = shlex.join(args)
    return LiveDataSource(server_cmd=command)


def test_demo_data_source_serves_the_local_world() -> None:
    async def scenario() -> None:
        source = DemoDataSource()
        worlds = await source.worlds()
        assert worlds and worlds[0].id == "demo"

        seasons = await source.seasons(worlds[0].id)
        assert seasons and seasons[0].name == "2026-27"

        table = await source.table(worlds[0].id, seasons[0].id)
        assert len(table) == 18
        assert table[0].position == 1

        squad = await source.squad(worlds[0].id, "demo")
        assert len(squad.players) == 20

        transfers = await source.transfers(worlds[0].id, seasons[0].id)
        assert len(transfers) == 16

        summary = await source.summary(worlds[0].id, seasons[0].id)
        assert summary.champion is not None
        assert summary.matches_played == 153

    asyncio.run(scenario())


def test_live_data_source_reads_every_endpoint() -> None:
    async def scenario() -> None:
        source = _live(FAKE_LIVE_SERVER)
        try:
            worlds = await source.worlds()
            assert [world.id for world in worlds] == ["w1"]
            assert worlds[0].name == "Live World"

            seasons = await source.seasons("w1")
            assert seasons[0].id == "s1"
            assert seasons[0].seed == 7

            table = await source.table("w1", "s1")
            assert [row.club for row in table] == [
                "Real Volcán",
                "Atlético Cañón",
            ]
            assert table[0].goal_difference == 28
            assert table[1].club_id == "c1"

            squad = await source.squad("w1", "c1")
            assert squad.name == "Atlético Cañón"
            assert squad.players[1].name == "Luis Ramírez"
            assert squad.players[1].ability == 88
            assert squad.players[1].wage == 34
            assert squad.players[1].contract_until == "3y"
            assert squad.players[0].injured_matches == 3
            assert squad.players[0].banned_matches == 0
            assert squad.players[1].banned_matches == 1

            transfers = await source.transfers("w1", "s1")
            assert transfers[0].player == "Luis Ramírez"
            assert transfers[0].fee == pytest.approx(15.0)

            summary = await source.summary("w1", "s1")
            assert summary.champion == {"id": "c9", "name": "Real Volcán"}
            assert summary.goals == 412
            assert summary.counts["players"] == 360
        finally:
            await source.close()

    asyncio.run(scenario())


def test_live_data_source_reads_the_bracket() -> None:
    async def scenario() -> None:
        source = _live(FAKE_LIVE_SERVER)
        try:
            bracket = await source.bracket("w1", "s1")
        finally:
            await source.close()

        assert bracket.champion == "Real Volcán"
        assert bracket.digest == "4f2c1a9b7e3d5068"
        assert [round_.name for round_ in bracket.rounds] == [
            "Quarter-finals",
            "Semi-finals",
            "Final",
        ]

        first_tie = bracket.rounds[0].ties[0]
        assert first_tie.home == "Real Volcán"
        assert first_tie.aggregate_home == 3
        assert first_tie.aggregate_away == 0
        assert [(leg.home_goals, leg.away_goals) for leg in first_tie.legs] == [
            (2, 0),
            (1, 0),
        ]
        assert first_tie.winner == "Real Volcán"
        assert first_tie.decided_by == "aggregate"
        assert not first_tie.has_penalties

        shootout = bracket.rounds[0].ties[1]
        assert shootout.has_penalties
        assert (shootout.penalties_home, shootout.penalties_away) == (4, 3)
        assert shootout.decided_by == "penalties"

    asyncio.run(scenario())


def test_live_data_source_bracket_not_found_raises_not_found() -> None:
    async def scenario() -> None:
        source = _live(FAKE_LIVE_SERVER, "not_found")
        try:
            with pytest.raises(NotFoundError) as caught:
                await source.bracket("w1", "s1")
        finally:
            await source.close()

        assert caught.value.code == "not_found"
        assert isinstance(caught.value, DataSourceError)

    asyncio.run(scenario())


def test_live_data_source_tolerates_a_malformed_bracket() -> None:
    async def scenario() -> None:
        source = _live(FAKE_LIVE_SERVER, "garbage")
        try:
            bracket = await source.bracket("w1", "s1")
        finally:
            await source.close()

        assert bracket.is_empty
        assert bracket.rounds == ()
        assert bracket.champion == ""

    asyncio.run(scenario())


def test_demo_data_source_serves_a_wire_shaped_bracket() -> None:
    async def scenario() -> None:
        source = DemoDataSource()
        bracket = await source.bracket("demo", "demo")
        assert bracket.champion == WORLD.champion
        assert [round_.name for round_ in bracket.rounds] == [
            "Quarter-finals",
            "Semi-finals",
            "Final",
        ]
        assert len(bracket.rounds[0].ties) == 4
        assert bracket.rounds[2].ties[0].winner == bracket.champion

    asyncio.run(scenario())


def test_live_data_source_reads_a_match_report() -> None:
    async def scenario() -> None:
        source = _live(FAKE_LIVE_SERVER)
        try:
            report = await source.match_report("w1", "f1")
        finally:
            await source.close()

        assert report.world_id == "w1"
        assert report.fixture_id == "f1"
        assert report.round == 1
        assert (report.home_goals, report.away_goals) == (2, 1)
        assert report.home_club_name == "Real Volcán"
        assert report.away_club_name == "Atlético Cañón"
        assert report.home_scorers == ("Luis Ramírez",)
        assert report.away_scorers == ("Juan Pérez",)
        assert [event.kind for event in report.events] == [
            "goal",
            "yellow_card",
            "half_time",
            "injury",
            "goal",
            "red_card",
            "goal",
            "full_time",
        ]
        assert report.events[0].minute == 12
        assert report.events[0].player == "p2"
        assert report.events[0].player_name == "Luis Ramírez"
        assert report.events[0].detail == "right foot"
        assert report.injuries == ("Ana Keeper 45' · knock",)
        assert report.trace_hash == "deadbeefcafebabe"
        assert len(report.digest) == 64
        assert report.stats is not None
        assert report.stats.possession_home == 55
        assert report.stats.possession_away == 45
        assert report.stats.shots_home == 12
        assert report.stats.shots_on_target_away == 3
        assert report.stats.corners_away == 2
        assert [assist.player_name for assist in report.assists] == [
            "Ana Keeper",
            "Mateo Sol",
        ]

    asyncio.run(scenario())


def test_parse_match_report_accepts_flat_and_empty_stats() -> None:
    base = {
        "world_id": "w1",
        "fixture_id": "f1",
        "home_goals": 1,
        "away_goals": 0,
        "report": {},
    }
    flat = dict(base)
    flat["report"] = {
        "stats": {
            "possession_home": 60,
            "possession_away": 40,
            "shots_home": 9,
            "shots_away": 4,
            "shots_on_target_home": 5,
            "shots_on_target_away": 1,
            "corners_home": 3,
            "corners_away": 2,
            "fouls_home": 7,
            "fouls_away": 8,
        }
    }
    parsed = parse_match_report(flat)
    assert parsed.stats is not None
    assert parsed.stats.possession_home == 60
    assert parsed.stats.fouls_away == 8

    empty = dict(base)
    empty["report"] = {
        "stats": {
            "home": {"possession": 0, "shots": 0, "shots_on_target": 0, "corners": 0, "fouls": 0},
            "away": {"possession": 0, "shots": 0, "shots_on_target": 0, "corners": 0, "fouls": 0},
        }
    }
    assert parse_match_report(empty).stats is None


def test_live_data_source_match_report_not_found() -> None:
    async def scenario() -> None:
        source = _live(FAKE_LIVE_SERVER)
        try:
            with pytest.raises(NotFoundError) as caught:
                await source.match_report("w1", "missing")
        finally:
            await source.close()

        assert caught.value.code == "not_found"

    asyncio.run(scenario())


def test_live_data_source_raises_on_server_error() -> None:
    async def scenario() -> None:
        source = _live(FAKE_ERROR_SERVER)
        try:
            with pytest.raises(DataSourceError) as caught:
                await source.worlds()
        finally:
            await source.close()

        message = str(caught.value)
        assert "unavailable" in message
        assert "database is down" in message

    asyncio.run(scenario())


def test_champion_shape_from_standings_row() -> None:
    champion = {
        "club_id": "c1",
        "club_name": "Atlético Volcanes",
        "position": 1,
        "points": 12,
    }
    assert _champion_id(champion) == "c1"
    assert _champion_name(champion) == "Atlético Volcanes"
    assert _champion_id(None) is None
    assert _champion_name(None) == "—"


def test_select_live_world_skips_worlds_without_seasons() -> None:
    class FakeSource:
        def __init__(self) -> None:
            self.seasons_by_world = {
                "empty": [],
                "older": [SeasonInfo(id="s1", name="Older")],
                "newer": [SeasonInfo(id="s2", name="Newer")],
            }

        async def seasons(self, world_id: str) -> list[SeasonInfo]:
            return self.seasons_by_world.get(world_id, [])

    async def scenario() -> None:
        source = FakeSource()
        world, season = await select_live_world(
            source,
            [
                WorldInfo(id="empty", name="Empty"),
                WorldInfo(id="older", name="Older"),
                WorldInfo(id="newer", name="Newer"),
            ],
        )
        assert world.id == "newer"
        assert season.id == "s2"

    asyncio.run(scenario())


def test_live_data_source_raises_when_server_cannot_start() -> None:
    async def scenario() -> None:
        source = LiveDataSource(server_cmd="definitely-not-a-real-binary --stdio")
        try:
            with pytest.raises(DataSourceError):
                await source.worlds()
        finally:
            await source.close()

    asyncio.run(scenario())
