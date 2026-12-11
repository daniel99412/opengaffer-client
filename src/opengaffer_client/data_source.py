"""Data sources for the OpenGaffer TUI.

The client can render either the deterministic offline world in
:mod:`opengaffer_client.demo_data` (the default) or read-only state served by
the real backend over protocol v0 (``--live``). Both implementations expose the
same small async API so the app does not care where the rows came from.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from .demo_data import SEED, WORLD
from .protocol import request
from .transport import StdioTransport, TransportError, server_command

DEFAULT_TIMEOUT = 60.0


class DataSourceError(RuntimeError):
    """Raised when a data source cannot produce data."""


@dataclass(frozen=True)
class WorldInfo:
    """A row from ``world.list``."""

    id: str
    name: str
    status: str = ""
    created_at: str = ""


@dataclass(frozen=True)
class SeasonInfo:
    """A row from ``season.list``."""

    id: str
    world_id: str = ""
    competition_id: str = ""
    edition_id: str = ""
    name: str = ""
    status: str = ""
    seed: int = 0
    starts_on: str = ""
    ends_on: str = ""


@dataclass(frozen=True)
class TableRow:
    """A row from ``league.table`` (and a :class:`Standing` view)."""

    position: int
    club: str
    club_id: str = ""
    played: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    goals_for: int = 0
    goals_against: int = 0
    points: int = 0

    @property
    def goal_difference(self) -> int:
        return self.goals_for - self.goals_against


@dataclass(frozen=True)
class SquadPlayer:
    """A player row from ``clubs.squad``."""

    name: str
    position: str
    age: int | None = None
    ability: int = 0
    potential: int = 0
    wage: int = 0
    contract_until: str | int = ""


@dataclass(frozen=True)
class Squad:
    """The club plus its squad from ``clubs.squad``."""

    id: str
    name: str
    stadium: str = ""
    players: tuple[SquadPlayer, ...] = ()


@dataclass(frozen=True)
class TransferDeal:
    """A row from ``transfers.list``; ``fee`` is in millions."""

    player: str
    from_club: str
    to_club: str
    fee: float = 0.0


@dataclass(frozen=True)
class SeasonSummary:
    """The payload from ``season.summary``."""

    season: dict[str, Any] = field(default_factory=dict)
    champion: dict[str, Any] | None = None
    matches_played: int = 0
    goals: int = 0
    counts: dict[str, Any] = field(default_factory=dict)


class DataSource(Protocol):
    """Read-only state provider shared by demo and live modes."""

    is_live: bool

    async def worlds(self) -> list[WorldInfo]: ...

    async def seasons(self, world_id: str) -> list[SeasonInfo]: ...

    async def table(
        self, world_id: str, season_id: str
    ) -> tuple[TableRow, ...]: ...

    async def squad(self, world_id: str, club_id: str) -> Squad: ...

    async def transfers(
        self, world_id: str, season_id: str
    ) -> tuple[TransferDeal, ...]: ...

    async def summary(self, world_id: str, season_id: str) -> SeasonSummary: ...

    async def close(self) -> None: ...


class DemoDataSource:
    """Serves the deterministic local world; no I/O at all."""

    is_live = False

    async def worlds(self) -> list[WorldInfo]:
        return [WorldInfo(id="demo", name="Demo World", status="active")]

    async def seasons(self, world_id: str) -> list[SeasonInfo]:
        return [
            SeasonInfo(
                id=WORLD.season,
                world_id=world_id,
                competition_id="demo-league",
                edition_id=WORLD.season,
                name=WORLD.season,
                status="finished",
                seed=SEED,
            )
        ]

    async def table(
        self, world_id: str, season_id: str
    ) -> tuple[TableRow, ...]:
        return tuple(
            TableRow(
                position=row.position,
                club=row.club,
                played=row.played,
                won=row.won,
                drawn=row.drawn,
                lost=row.lost,
                goals_for=row.goals_for,
                goals_against=row.goals_against,
                points=row.points,
            )
            for row in WORLD.standings
        )

    async def squad(self, world_id: str, club_id: str) -> Squad:
        club = WORLD.club(WORLD.champion)
        return Squad(
            id=club_id or "demo",
            name=club.name,
            stadium=club.stadium,
            players=tuple(
                SquadPlayer(
                    name=player.name,
                    position=player.position,
                    age=player.age,
                    ability=player.ability,
                    wage=player.wage,
                    contract_until=player.contract_until,
                )
                for player in club.players
            ),
        )

    async def transfers(
        self, world_id: str, season_id: str
    ) -> tuple[TransferDeal, ...]:
        return tuple(
            TransferDeal(
                player=transfer.player,
                from_club=transfer.from_club,
                to_club=transfer.to_club,
                fee=transfer.fee,
            )
            for transfer in WORLD.transfers
        )

    async def summary(self, world_id: str, season_id: str) -> SeasonSummary:
        return SeasonSummary(
            season={"id": season_id, "name": WORLD.season},
            champion={"id": "demo", "name": WORLD.champion},
            matches_played=WORLD.match_count,
            goals=WORLD.total_goals,
            counts={"clubs": len(WORLD.clubs), "players": WORLD.player_count},
        )

    async def close(self) -> None:
        return None


def _as_text(row: dict[str, Any], key: str, default: str = "") -> str:
    value = row.get(key, default)
    return default if value is None else str(value)


def _as_int(row: dict[str, Any], key: str, default: int = 0) -> int:
    value = row.get(key, default)
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


class LiveDataSource:
    """Reads state from a protocol v0 server over a JSONL child process."""

    is_live = True

    def __init__(
        self,
        server_cmd: str | None = None,
        *,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self._server_cmd = server_cmd
        self._timeout = timeout
        self._transport: StdioTransport | None = None

    @property
    def server_cmd(self) -> str | None:
        """The server command override, if the caller supplied one."""
        return self._server_cmd

    async def _ensure_transport(self) -> StdioTransport:
        if self._transport is not None:
            return self._transport

        transport = StdioTransport(
            command=server_command(self._server_cmd),
            timeout=self._timeout,
        )
        try:
            await transport.start()
        except (OSError, TransportError) as exc:
            raise DataSourceError(f"cannot reach the server: {exc}") from exc
        self._transport = transport
        return transport

    async def _call(self, name: str, args: dict[str, Any] | None = None) -> dict:
        transport = await self._ensure_transport()
        try:
            response = await transport.send(request(name, args))
        except (OSError, TransportError) as exc:
            raise DataSourceError(f"{name} failed: {exc}") from exc

        body = response.get("body", {})
        if body.get("ok") is not True:
            error = body.get("error") or {}
            code = error.get("code", "unknown")
            message = error.get("message", "unknown error")
            raise DataSourceError(f"{name} error [{code}]: {message}")
        return body.get("result") or {}

    async def worlds(self) -> list[WorldInfo]:
        result = await self._call("world.list")
        return [
            WorldInfo(
                id=_as_text(row, "id"),
                name=_as_text(row, "name"),
                status=_as_text(row, "status"),
                created_at=_as_text(row, "created_at"),
            )
            for row in result.get("worlds", [])
            if isinstance(row, dict)
        ]

    async def seasons(self, world_id: str) -> list[SeasonInfo]:
        result = await self._call("season.list", {"world_id": world_id})
        return [
            SeasonInfo(
                id=_as_text(row, "id"),
                world_id=_as_text(row, "world_id", world_id),
                competition_id=_as_text(row, "competition_id"),
                edition_id=_as_text(row, "edition_id"),
                name=_as_text(row, "name"),
                status=_as_text(row, "status"),
                seed=_as_int(row, "seed"),
                starts_on=_as_text(row, "starts_on"),
                ends_on=_as_text(row, "ends_on"),
            )
            for row in result.get("seasons", [])
            if isinstance(row, dict)
        ]

    async def table(
        self, world_id: str, season_id: str
    ) -> tuple[TableRow, ...]:
        result = await self._call(
            "league.table",
            {"world_id": world_id, "season_id": season_id},
        )
        return tuple(
            TableRow(
                position=_as_int(row, "position"),
                club=_as_text(row, "club_name"),
                club_id=_as_text(row, "club_id"),
                played=_as_int(row, "played"),
                won=_as_int(row, "won"),
                drawn=_as_int(row, "drawn"),
                lost=_as_int(row, "lost"),
                goals_for=_as_int(row, "goals_for"),
                goals_against=_as_int(row, "goals_against"),
                points=_as_int(row, "points"),
            )
            for row in result.get("rows", [])
            if isinstance(row, dict)
        )

    async def squad(self, world_id: str, club_id: str) -> Squad:
        result = await self._call(
            "clubs.squad",
            {"world_id": world_id, "club_id": club_id},
        )
        club = result.get("club") or {}
        players = tuple(
            SquadPlayer(
                name=_as_text(row, "name"),
                position=_as_text(row, "position"),
                age=_as_int(row, "age") if row.get("age") is not None else None,
                ability=_as_int(row, "ability"),
                potential=_as_int(row, "potential"),
                wage=round(_as_int(row, "wage_cents") / 100_000),
                contract_until=(
                    f"{_as_int(row, 'years_remaining')}y"
                    if row.get("years_remaining") is not None
                    else ""
                ),
            )
            for row in result.get("players", [])
            if isinstance(row, dict)
        )
        return Squad(
            id=_as_text(club, "id", club_id),
            name=_as_text(club, "name"),
            stadium=_as_text(club, "stadium"),
            players=players,
        )

    async def transfers(
        self, world_id: str, season_id: str
    ) -> tuple[TransferDeal, ...]:
        result = await self._call(
            "transfers.list",
            {"world_id": world_id, "season_id": season_id},
        )
        return tuple(
            TransferDeal(
                player=_as_text(row, "player_name"),
                from_club=_as_text(row, "from_club_name"),
                to_club=_as_text(row, "to_club_name"),
                fee=_as_int(row, "fee_cents") / 100_000_000,
            )
            for row in result.get("transfers", [])
            if isinstance(row, dict)
        )

    async def summary(self, world_id: str, season_id: str) -> SeasonSummary:
        result = await self._call(
            "season.summary",
            {"world_id": world_id, "season_id": season_id},
        )
        champion = result.get("champion")
        counts = result.get("counts")
        goals = (
            _as_int(result, "goals")
            if "goals" in result
            else _as_int(result, "total_goals")
        )
        return SeasonSummary(
            season=result.get("season") or {},
            champion=champion if isinstance(champion, dict) else None,
            matches_played=_as_int(result, "matches_played"),
            goals=goals,
            counts=counts if isinstance(counts, dict) else {},
        )

    async def close(self) -> None:
        transport = self._transport
        self._transport = None
        if transport is not None:
            await transport.close()


__all__ = [
    "DataSource",
    "DataSourceError",
    "DemoDataSource",
    "LiveDataSource",
    "SeasonInfo",
    "SeasonSummary",
    "Squad",
    "SquadPlayer",
    "TableRow",
    "TransferDeal",
    "WorldInfo",
]
