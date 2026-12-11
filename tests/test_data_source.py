import asyncio
import shlex
import sys

import pytest
from fake_server import FAKE_ERROR_SERVER, FAKE_LIVE_SERVER

from opengaffer_client.data_source import (
    DataSourceError,
    DemoDataSource,
    LiveDataSource,
)


def _live(script: str) -> LiveDataSource:
    command = shlex.join([sys.executable, "-u", "-c", script])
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


def test_live_data_source_raises_when_server_cannot_start() -> None:
    async def scenario() -> None:
        source = LiveDataSource(server_cmd="definitely-not-a-real-binary --stdio")
        try:
            with pytest.raises(DataSourceError):
                await source.worlds()
        finally:
            await source.close()

    asyncio.run(scenario())
