"""Data sources for the OpenGaffer TUI.

The client can render either the deterministic offline world in
:mod:`opengaffer_client.demo_data` (the default) or read-only state served by
the real backend over protocol v0 (``--live``). Both implementations expose the
same small async API so the app does not care where the rows came from.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Protocol

from .demo_data import SEED, WORLD, Tie
from .protocol import request
from .transport import StdioTransport, TransportError, server_command

DEFAULT_TIMEOUT = 60.0


class DataSourceError(RuntimeError):
    """Raised when a data source cannot produce data."""

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


class NotFoundError(DataSourceError):
    """Raised when the server answers ``not_found`` for a data request."""


@dataclass(frozen=True)
class OwnedClub:
    """One ``your_clubs`` entry returned by ``world.list`` for a token."""

    club_id: str = ""
    club_name: str = ""
    club_short_name: str = ""


@dataclass(frozen=True)
class WorldInfo:
    """A row from ``world.list``."""

    id: str
    name: str
    status: str = ""
    created_at: str = ""
    your_clubs: tuple[OwnedClub, ...] = ()


@dataclass(frozen=True)
class WorldEvent:
    """One row from ``world.events`` (or one pushed ``event`` body)."""

    seq: int = 0
    event_id: str = ""
    name: str = ""
    data: dict[str, Any] = field(default_factory=dict)
    created_at: str = ""
    world_id: str = ""


@dataclass(frozen=True)
class WorldEvents:
    """The payload from ``world.events``."""

    world_id: str = ""
    latest_seq: int = 0
    events: tuple[WorldEvent, ...] = ()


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
    player_id: str = ""
    injured_matches: int = 0
    banned_matches: int = 0


@dataclass(frozen=True)
class Squad:
    """The club plus its squad from ``clubs.squad``."""

    id: str
    name: str
    stadium: str = ""
    players: tuple[SquadPlayer, ...] = ()


@dataclass(frozen=True)
class TacticsPlayer:
    """One starter row from ``tactics.get`` / ``tactics.set``."""

    player_id: str = ""
    player_name: str = ""
    position: str = ""


@dataclass(frozen=True)
class Tactics:
    """The stored tactics payload from ``tactics.get`` / ``tactics.set``.

    ``updated_at`` is ``None`` until the club saves a lineup for the first
    time; in that case the server answers the default ``4-4-2`` formation with
    an empty lineup.
    """

    world_id: str = ""
    club_id: str = ""
    formation: str = "4-4-2"
    lineup: tuple[TacticsPlayer, ...] = ()
    updated_at: str | None = None

    @property
    def is_stored(self) -> bool:
        """True when a lineup has actually been saved server-side."""
        return bool(self.lineup) and self.updated_at is not None


@dataclass(frozen=True)
class LedgerEntry:
    """One row from ``clubs.finances``' ``entries`` array.

    ``amount_cents`` is signed: positive is income, negative is an expense.
    """

    id: str = ""
    entry_kind: str = ""
    amount_cents: int = 0
    fixture_id: str | None = None
    description: str = ""
    created_at: str = ""


@dataclass(frozen=True)
class LedgerTotals:
    """The season totals from ``clubs.finances``, all in cents."""

    matchday: int = 0
    wages: int = 0
    transfer: int = 0
    prize: int = 0
    other: int = 0
    net: int = 0


@dataclass(frozen=True)
class ClubFinances:
    """The payload from ``clubs.finances`` (read-only, token-free).

    ``season_id`` is the season the totals describe and is ``None`` when the
    world has no seasons. Contracts carry no season label, so
    ``annual_wage_cents`` is the same regardless of the requested season.
    """

    world_id: str = ""
    club_id: str = ""
    season_id: str | None = None
    budget_cents: int = 0
    wage_budget_cents: int = 0
    annual_wage_cents: int = 0
    entries: tuple[LedgerEntry, ...] = ()
    totals: LedgerTotals = field(default_factory=LedgerTotals)


@dataclass(frozen=True)
class TransferDeal:
    """A row from ``transfers.list``; ``fee`` is in millions.

    The id fields are optional and let the UI correlate a freshly signed
    transfer with the refreshed market list.
    """

    player: str
    from_club: str
    to_club: str
    fee: float = 0.0
    player_id: str = ""
    from_club_id: str = ""
    to_club_id: str = ""


@dataclass(frozen=True)
class PlayerSearchRow:
    """One player row from ``players.search``.

    ``club_id``/``club_name`` are ``None`` for free agents, and the wage and
    contract length are optional because the server reports ``null`` for a
    player without an active contract.
    """

    player_id: str = ""
    name: str = ""
    position: str = ""
    ability: int = 0
    potential: int = 0
    age: int | None = None
    club_id: str | None = None
    club_name: str | None = None
    wage_cents: int | None = None
    years_remaining: int | None = None
    asking_price_cents: int = 0
    free_agent: bool = False

    @property
    def club_label(self) -> str:
        """A display label for the player's current club."""
        if self.free_agent or not self.club_id:
            return "Free agent"
        return self.club_name or self.club_id


@dataclass(frozen=True)
class PlayerSearchResult:
    """The payload from ``players.search`` (one page plus the total count)."""

    world_id: str = ""
    total: int = 0
    players: tuple[PlayerSearchRow, ...] = ()


@dataclass(frozen=True)
class AwardPlayer:
    """One player row from ``season.summary``'s ``awards`` block.

    The same shape backs the top-scorer, top-assist and MVP lists, so every
    stat is optional: a scorer row may carry only ``goals`` and an assist row
    only ``assists``. ``score`` is the MVP score and is ``None`` elsewhere.
    """

    player_id: str = ""
    player_name: str = ""
    club_id: str = ""
    club_name: str = ""
    goals: int = 0
    assists: int = 0
    score: float | None = None

    @property
    def club_label(self) -> str:
        return self.club_name or self.club_id or "—"

    @property
    def score_label(self) -> str:
        if self.score is None:
            return "—"
        return f"{self.score:g}"


@dataclass(frozen=True)
class SeasonAwards:
    """The optional ``awards`` block of ``season.summary``.

    Older servers omit it entirely, so both the lists default to empty and
    ``mvp`` defaults to ``None``.
    """

    top_scorers: tuple[AwardPlayer, ...] = ()
    top_assists: tuple[AwardPlayer, ...] = ()
    mvp: AwardPlayer | None = None

    @property
    def is_empty(self) -> bool:
        return not self.top_scorers and not self.top_assists and self.mvp is None


@dataclass(frozen=True)
class SeasonSummary:
    """The payload from ``season.summary``."""

    season: dict[str, Any] = field(default_factory=dict)
    champion: dict[str, Any] | None = None
    matches_played: int = 0
    goals: int = 0
    counts: dict[str, Any] = field(default_factory=dict)
    awards: SeasonAwards = field(default_factory=SeasonAwards)


@dataclass(frozen=True)
class BoardObjective:
    """A club board objective from ``clubs.board``.

    ``expectation`` is ``title``/``top4``/``top8``/``survive``, ``status`` is
    ``pending``/``met``/``failed`` and ``target_position`` is the league place
    the board asked for. Rows from ``history`` also carry their ``season_id``.
    """

    expectation: str = ""
    target_position: int = 0
    confidence: int = 0
    status: str = ""
    updated_at: str = ""
    season_id: str = ""


@dataclass(frozen=True)
class ClubBoard:
    """The payload from ``clubs.board`` (read-only, token-free).

    ``objective`` is ``None`` until the board has set one for the season (or
    when an older server omits it); ``history`` keeps the past objectives.
    """

    world_id: str = ""
    club_id: str = ""
    club_name: str = ""
    season_id: str | None = None
    objective: BoardObjective | None = None
    history: tuple[BoardObjective, ...] = ()


@dataclass(frozen=True)
class MatchResult:
    """One row from ``world.advance``'s ``results`` array."""

    fixture_id: str = ""
    round: int = 0
    leg: int = 0
    home_club_id: str = ""
    away_club_id: str = ""
    home_club: str = ""
    away_club: str = ""
    home_goals: int = 0
    away_goals: int = 0
    digest: str = ""
    home_scorers: tuple[str, ...] = ()
    away_scorers: tuple[str, ...] = ()


@dataclass(frozen=True)
class MatchEvent:
    """One row from a match report's ``report.events`` array."""

    minute: int = 0
    kind: str = ""
    team: str = ""
    player: str = ""
    player_name: str = ""
    detail: str = ""


@dataclass(frozen=True)
class MatchStats:
    """The optional ``report.stats`` block of a match report."""

    possession_home: int = 0
    possession_away: int = 0
    shots_home: int = 0
    shots_away: int = 0
    shots_on_target_home: int = 0
    shots_on_target_away: int = 0
    corners_home: int = 0
    corners_away: int = 0
    fouls_home: int = 0
    fouls_away: int = 0


@dataclass(frozen=True)
class MatchAssist:
    """One row from a match report's optional ``report.assists`` array."""

    player_id: str = ""
    player_name: str = ""
    team: str = ""
    minute: int = 0


@dataclass(frozen=True)
class MatchReport:
    """The payload from ``matches.report``.

    The server returns the played fixture's scoreboard plus the simulated
    match report (``report``): a minute-by-minute event stream, scorer rows,
    injuries, cards and the simulation trace hash. Newer servers also send an
    optional ``stats`` block and an ``assists`` array; older stored reports do
    not, so both default to empty.
    """

    world_id: str = ""
    fixture_id: str = ""
    round: int = 0
    leg: int = 0
    home_club_id: str = ""
    home_club_name: str = ""
    away_club_id: str = ""
    away_club_name: str = ""
    home_goals: int = 0
    away_goals: int = 0
    digest: str = ""
    events: tuple[MatchEvent, ...] = ()
    home_scorers: tuple[str, ...] = ()
    away_scorers: tuple[str, ...] = ()
    injuries: tuple[str, ...] = ()
    cards: tuple[str, ...] = ()
    trace_hash: str = ""
    stats: MatchStats | None = None
    assists: tuple[MatchAssist, ...] = ()


@dataclass(frozen=True)
class MatchLineupPlayer:
    """One player row from a Match Day lineup or bench.

    ``ability`` is the current ability the server reports for the player; it is
    shown next to the position so the manager can compare substitutes.
    """

    player_id: str = ""
    player_name: str = ""
    position: str = ""
    ability: int = 0

    @property
    def label(self) -> str:
        return self.player_name or self.player_id or "—"


@dataclass(frozen=True)
class PitchPoint:
    """A point on the pitch: ``x`` 0..100 (100 = home attack direction), ``y`` 0..100."""

    x: float = 50.0
    y: float = 50.0


@dataclass(frozen=True)
class PitchPlayer:
    """One player's live position from ``pitch.players``."""

    player_id: str = ""
    team: str = ""
    x: float = 50.0
    y: float = 50.0
    role: str = ""


@dataclass(frozen=True)
class MatchPitch:
    """The optional live ``pitch`` payload on ``match.start``/``match.resume``.

    Older servers omit the block entirely, so the parsers return ``None`` and
    the Match Day screen falls back to a placeholder.
    """

    minute: int = 0
    ball: PitchPoint = field(default_factory=PitchPoint)
    possession: str = ""
    players: tuple[PitchPlayer, ...] = ()


@dataclass(frozen=True)
class MatchDayState:
    """The payload from ``match.start`` / live ``match.state``.

    The fixture is in play from minute ``0``. Only the manager's club may make
    decisions, so :attr:`home_lineup`/``away_lineup`` carry both XIs while
    ``bench`` and ``subs_left`` belong to that club. Newer servers also report
    which side the caller controls (``controlled_side``/``controlled_club_id``)
    and both sides' stored formation/mentality.
    """

    world_id: str = ""
    fixture_id: str = ""
    status: str = "in_play"
    minute: int = 0
    home_club_id: str = ""
    home_club_name: str = ""
    away_club_id: str = ""
    away_club_name: str = ""
    home_goals: int = 0
    away_goals: int = 0
    events: tuple[MatchEvent, ...] = ()
    home_lineup: tuple[MatchLineupPlayer, ...] = ()
    away_lineup: tuple[MatchLineupPlayer, ...] = ()
    bench: tuple[MatchLineupPlayer, ...] = ()
    subs_left: int = 3
    booked: tuple[str, ...] = ()
    injured: tuple[str, ...] = ()
    formation: str = "4-4-2"
    mentality: str = "balanced"
    pitch: MatchPitch | None = None
    controlled_side: str = ""
    controlled_club_id: str = ""
    home_formation: str = "4-4-2"
    away_formation: str = "4-4-2"
    home_mentality: str = "balanced"
    away_mentality: str = "balanced"
    subs_used: int = 0

    def lineup_for(self, club_id: str = "") -> tuple[MatchLineupPlayer, ...]:
        """The XI for ``club_id`` (home side when unknown)."""
        if club_id and club_id == self.away_club_id:
            return self.away_lineup
        return self.home_lineup

    def lineup_for_side(self, side: str = "") -> tuple[MatchLineupPlayer, ...]:
        """The XI for ``side`` (``home``/``away``)."""
        if side == "away":
            return self.away_lineup
        return self.home_lineup

    def opponent_name(self, club_id: str = "") -> str:
        if club_id and club_id == self.home_club_id:
            return self.away_club_name or self.away_club_id
        return self.home_club_name or self.home_club_id


@dataclass(frozen=True)
class MatchDayResult:
    """One ``match.resume`` / ``match.state`` response.

    ``status`` is ``in_play`` while the clock keeps running (the server
    auto-pauses early on goals, red cards and injuries), ``finished`` at full
    time and ``scheduled`` when ``match.state`` is read before kickoff.
    ``new_events`` only covers this segment; ``events`` accumulates everything
    so far. ``report`` is present only when the match finished and is parsed
    exactly like ``matches.report``.
    """

    world_id: str = ""
    fixture_id: str = ""
    status: str = "in_play"
    minute: int = 0
    home_club_id: str = ""
    home_club_name: str = ""
    away_club_id: str = ""
    away_club_name: str = ""
    home_goals: int = 0
    away_goals: int = 0
    events: tuple[MatchEvent, ...] = ()
    new_events: tuple[MatchEvent, ...] = ()
    home_lineup: tuple[MatchLineupPlayer, ...] = ()
    away_lineup: tuple[MatchLineupPlayer, ...] = ()
    bench: tuple[MatchLineupPlayer, ...] = ()
    subs_left: int = 0
    booked: tuple[str, ...] = ()
    injured: tuple[str, ...] = ()
    formation: str = "4-4-2"
    mentality: str = "balanced"
    report: MatchReport | None = None
    subs_used: int = 0
    pitch: MatchPitch | None = None
    controlled_side: str = ""
    controlled_club_id: str = ""
    home_formation: str = "4-4-2"
    away_formation: str = "4-4-2"
    home_mentality: str = "balanced"
    away_mentality: str = "balanced"
    matchday_finished: bool = False

    @property
    def is_finished(self) -> bool:
        return self.status == "finished"

    @property
    def is_scheduled(self) -> bool:
        return self.status == "scheduled"

    @property
    def is_in_play(self) -> bool:
        return self.status in ("in_play", "live")

    def lineup_for(self, club_id: str = "") -> tuple[MatchLineupPlayer, ...]:
        if club_id and club_id == self.away_club_id:
            return self.away_lineup
        return self.home_lineup

    def lineup_for_side(self, side: str = "") -> tuple[MatchLineupPlayer, ...]:
        if side == "away":
            return self.away_lineup
        return self.home_lineup


@dataclass(frozen=True)
class MatchdayFixture:
    """One live fixture row from ``world.matchday``."""

    fixture_id: str = ""
    home_club_id: str = ""
    home_club_name: str = ""
    away_club_id: str = ""
    away_club_name: str = ""

    @property
    def label(self) -> str:
        home = self.home_club_name or self.home_club_id or "Home"
        away = self.away_club_name or self.away_club_id or "Away"
        return f"{home} vs {away}"

    def involves(self, club_id: str) -> bool:
        return bool(club_id) and club_id in (
            self.home_club_id,
            self.away_club_id,
        )


@dataclass(frozen=True)
class MatchdayResult:
    """The payload from ``world.matchday``.

    ``status`` is either ``matchday`` (live fixtures are playing and managers
    must play them out) or ``completed`` (the whole round was simulated, with
    results and rebuilt standings).
    """

    world_id: str = ""
    season_id: str = ""
    status: str = "completed"
    round: int = 0
    live_fixtures: tuple[MatchdayFixture, ...] = ()
    results: tuple[MatchResult, ...] = ()
    standings: tuple[TableRow, ...] = ()

    @property
    def is_matchday(self) -> bool:
        return self.status == "matchday"

    @property
    def is_completed(self) -> bool:
        return self.status == "completed"

    def live_fixture_for(self, club_id: str) -> MatchdayFixture | None:
        return next(
            (row for row in self.live_fixtures if row.involves(club_id)),
            None,
        )


@dataclass(frozen=True)
class FixtureRow:
    """One row from ``fixtures.list`` (read-only, token-free).

    ``home_goals``/``away_goals`` are ``None`` until the fixture is played;
    ``played`` mirrors ``status == "played"`` and is kept separately because
    older servers may only send one of the two fields.
    """

    fixture_id: str = ""
    season_id: str = ""
    round: int = 0
    leg: int = 0
    match_date: str = ""
    status: str = ""
    home_club_id: str = ""
    home_club_name: str = ""
    away_club_id: str = ""
    away_club_name: str = ""
    home_goals: int | None = None
    away_goals: int | None = None
    played: bool = False
    live: bool = False

    @property
    def is_played(self) -> bool:
        """True when the fixture has a result (and therefore a report)."""
        return self.played or self.status == "played"

    @property
    def score_label(self) -> str:
        if not self.is_played:
            return "—"
        home = self.home_goals if self.home_goals is not None else 0
        away = self.away_goals if self.away_goals is not None else 0
        return f"{home}–{away}"

    def opponent(self, club_id: str) -> tuple[str, str]:
        """Return ``(opponent_name, venue)`` for the selected club.

        ``venue`` is ``"Home"`` when ``club_id`` is the home side and
        ``"Away"`` when it is the away side. An unknown club falls back to the
        away side's perspective so the row still renders.
        """
        if club_id and self.away_club_id == club_id:
            return self.home_club_name or self.home_club_id or "—", "Away"
        if club_id and self.home_club_id == club_id:
            return self.away_club_name or self.away_club_id or "—", "Home"
        return self.away_club_name or self.away_club_id or "—", "Home"


@dataclass(frozen=True)
class FixtureList:
    """The payload from ``fixtures.list``.

    The server orders rows by round/leg/date, so :meth:`next_scheduled` and
    :meth:`last_played` can simply walk that order.
    """

    world_id: str = ""
    season_id: str = ""
    fixtures: tuple[FixtureRow, ...] = ()

    @property
    def is_empty(self) -> bool:
        return not self.fixtures

    def next_scheduled(self, club_id: str = "") -> FixtureRow | None:
        """The first scheduled fixture (optionally restricted to a club)."""
        return next(
            (
                row
                for row in self.fixtures
                if not row.is_played and self._involves(row, club_id)
            ),
            None,
        )

    def last_played(self, club_id: str = "") -> FixtureRow | None:
        """The most recent played fixture (optionally restricted to a club)."""
        for row in reversed(self.fixtures):
            if row.is_played and self._involves(row, club_id):
                return row
        return None

    @staticmethod
    def _involves(row: FixtureRow, club_id: str) -> bool:
        if not club_id:
            return True
        return club_id in (row.home_club_id, row.away_club_id)


@dataclass(frozen=True)
class AdvanceResult:
    """The payload from ``world.advance``."""

    world_id: str = ""
    season_id: str = ""
    rounds: tuple[int, ...] = ()
    results: tuple[MatchResult, ...] = ()
    standings: tuple[TableRow, ...] = ()


@dataclass(frozen=True)
class BracketLeg:
    """One leg of a two-legged Liguilla tie."""

    home_goals: int = 0
    away_goals: int = 0


@dataclass(frozen=True)
class BracketTie:
    """A Liguilla tie from ``liguilla.bracket``.

    Scores are stored in the tie's home/away order, matching the bracket
    document the server persists.
    """

    home: str = ""
    away: str = ""
    legs: tuple[BracketLeg, ...] = ()
    aggregate_home: int = 0
    aggregate_away: int = 0
    penalties_home: int | None = None
    penalties_away: int | None = None
    winner: str = ""
    decided_by: str = ""

    @property
    def has_penalties(self) -> bool:
        return self.penalties_home is not None and self.penalties_away is not None


@dataclass(frozen=True)
class BracketRound:
    """A round of the Liguilla bracket (quarter-finals, semis, final)."""

    name: str = ""
    ties: tuple[BracketTie, ...] = ()


@dataclass(frozen=True)
class SeasonBracket:
    """The payload from ``liguilla.bracket``."""

    champion: str = ""
    rounds: tuple[BracketRound, ...] = ()
    digest: str = ""
    created_at: str = ""

    @property
    def is_empty(self) -> bool:
        return not self.rounds and not self.champion


class DataSource(Protocol):
    """Read-only state provider shared by demo and live modes."""

    is_live: bool

    async def worlds(self) -> list[WorldInfo]: ...

    async def seasons(self, world_id: str) -> list[SeasonInfo]: ...

    async def table(
        self, world_id: str, season_id: str
    ) -> tuple[TableRow, ...]: ...

    async def squad(self, world_id: str, club_id: str) -> Squad: ...

    async def tactics_get(self, world_id: str, club_id: str) -> Tactics: ...

    async def clubs_finances(
        self, world_id: str, club_id: str, season_id: str | None = None
    ) -> ClubFinances: ...

    async def clubs_board(
        self, world_id: str, club_id: str, season_id: str | None = None
    ) -> ClubBoard: ...

    async def transfers(
        self, world_id: str, season_id: str
    ) -> tuple[TransferDeal, ...]: ...

    async def search_players(
        self,
        world_id: str,
        *,
        query: str | None = None,
        club_id: str | None = None,
        position: str | None = None,
        min_ability: int | None = None,
        max_ability: int | None = None,
        min_potential: int | None = None,
        max_age: int | None = None,
        free_agents: bool | None = None,
        sort: str | None = None,
        order: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> PlayerSearchResult: ...

    async def summary(self, world_id: str, season_id: str) -> SeasonSummary: ...

    async def bracket(self, world_id: str, season_id: str) -> SeasonBracket: ...

    async def match_report(
        self, world_id: str, fixture_id: str
    ) -> MatchReport: ...

    async def fixtures_list(
        self,
        world_id: str,
        season_id: str | None = None,
        club_id: str | None = None,
        status: str | None = None,
    ) -> FixtureList: ...

    async def world_events(
        self, world_id: str, after_seq: int = 0
    ) -> WorldEvents: ...

    def events(self) -> AsyncIterator[dict[str, Any]]:
        """Yield pushed ``event`` envelopes as the server sends them."""
        ...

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

    async def tactics_get(self, world_id: str, club_id: str) -> Tactics:
        """Demo mode has no persisted tactics; the tab stays disabled."""
        return Tactics(world_id=world_id, club_id=club_id)

    async def clubs_finances(
        self, world_id: str, club_id: str, season_id: str | None = None
    ) -> ClubFinances:
        """Demo mode has no ledger; the finances tab stays disabled."""
        raise NotFoundError(
            "clubs.finances is not available in demo mode: run with --live",
            code="not_found",
        )

    async def clubs_board(
        self, world_id: str, club_id: str, season_id: str | None = None
    ) -> ClubBoard:
        """Demo mode has no board; the World tab shows the empty board."""
        return ClubBoard(
            world_id=world_id,
            club_id=club_id,
            club_name=WORLD.champion,
            season_id=season_id,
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

    async def search_players(
        self,
        world_id: str,
        *,
        query: str | None = None,
        club_id: str | None = None,
        position: str | None = None,
        min_ability: int | None = None,
        max_ability: int | None = None,
        min_potential: int | None = None,
        max_age: int | None = None,
        free_agents: bool | None = None,
        sort: str | None = None,
        order: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> PlayerSearchResult:
        """Demo mode has no scouting database; the tab stays disabled."""
        raise NotFoundError(
            "players.search is not available in demo mode: run with --live",
            code="not_found",
        )

    async def summary(self, world_id: str, season_id: str) -> SeasonSummary:
        return SeasonSummary(
            season={"id": season_id, "name": WORLD.season},
            champion={"id": "demo", "name": WORLD.champion},
            matches_played=WORLD.match_count,
            goals=WORLD.total_goals,
            counts={"clubs": len(WORLD.clubs), "players": WORLD.player_count},
        )

    async def bracket(self, world_id: str, season_id: str) -> SeasonBracket:
        bracket = WORLD.bracket
        return SeasonBracket(
            champion=bracket.champion,
            rounds=(
                BracketRound("Quarter-finals", _demo_ties(bracket.quarterfinals)),
                BracketRound("Semi-finals", _demo_ties(bracket.semifinals)),
                BracketRound("Final", _demo_ties((bracket.final,))),
            ),
        )

    async def match_report(
        self, world_id: str, fixture_id: str
    ) -> MatchReport:
        raise NotFoundError(
            "matches.report is not available in demo mode: run with --live",
            code="not_found",
        )

    async def fixtures_list(
        self,
        world_id: str,
        season_id: str | None = None,
        club_id: str | None = None,
        status: str | None = None,
    ) -> FixtureList:
        """Demo mode has no fixture calendar; the tab shows an empty state."""
        return FixtureList(
            world_id=world_id,
            season_id=season_id or "",
        )

    async def world_events(
        self, world_id: str, after_seq: int = 0
    ) -> WorldEvents:
        """Demo mode has no durable event log and never opens an event stream."""
        return WorldEvents(world_id=world_id)

    async def events(self) -> AsyncIterator[dict[str, Any]]:
        """Demo mode never subscribes to a server event stream."""
        if False:  # pragma: no cover - keeps this an async generator
            yield {}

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


def _as_optional_int(row: dict[str, Any], key: str) -> int | None:
    value = row.get(key)
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_optional_text(row: dict[str, Any], key: str) -> str | None:
    value = row.get(key)
    if value is None:
        return None
    text = str(value)
    return text if text else None


def _as_bool(row: dict[str, Any], key: str, default: bool = False) -> bool:
    value = row.get(key, default)
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y"}
    return default


def _as_optional_float(row: dict[str, Any], key: str) -> float | None:
    value = row.get(key)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _award_player(row: Any) -> AwardPlayer | None:
    if not isinstance(row, dict):
        return None
    return AwardPlayer(
        player_id=_as_text(row, "player_id") or _as_text(row, "id"),
        player_name=_as_text(row, "player_name") or _as_text(row, "name"),
        club_id=_as_text(row, "club_id"),
        club_name=_as_text(row, "club_name"),
        goals=_as_int(row, "goals"),
        assists=_as_int(row, "assists"),
        score=_as_optional_float(row, "score"),
    )


def _award_players(rows: Any) -> tuple[AwardPlayer, ...]:
    if not isinstance(rows, list):
        return ()
    return tuple(
        player
        for player in (_award_player(row) for row in rows)
        if player is not None
    )


def parse_season_awards(raw: Any) -> SeasonAwards:
    """Parse ``season.summary``'s optional ``awards`` block.

    Tolerates a missing block, missing lists and a ``null`` MVP so an older
    server keeps rendering the rest of the summary.
    """
    if not isinstance(raw, dict):
        return SeasonAwards()
    return SeasonAwards(
        top_scorers=_award_players(raw.get("top_scorers")),
        top_assists=_award_players(raw.get("top_assists")),
        mvp=_award_player(raw.get("mvp")),
    )


def _board_objective(row: Any) -> BoardObjective | None:
    if not isinstance(row, dict):
        return None
    return BoardObjective(
        expectation=_as_text(row, "expectation"),
        target_position=_as_int(row, "target_position"),
        confidence=_as_int(row, "confidence"),
        status=_as_text(row, "status"),
        updated_at=_as_text(row, "updated_at"),
        season_id=_as_text(row, "season_id") or _as_text(row, "id"),
    )


def parse_club_board(result: dict[str, Any]) -> ClubBoard:
    """Parse a ``clubs.board`` result, tolerating a missing/null objective."""
    objective = _board_objective(result.get("objective"))
    raw_history = result.get("history")
    history = (
        tuple(
            entry
            for entry in (_board_objective(row) for row in raw_history)
            if entry is not None
        )
        if isinstance(raw_history, list)
        else ()
    )
    season_id = result.get("season_id")
    return ClubBoard(
        world_id=_as_text(result, "world_id"),
        club_id=_as_text(result, "club_id"),
        club_name=_as_text(result, "club_name"),
        season_id=str(season_id) if season_id else None,
        objective=objective,
        history=history,
    )


def _player_search_row(row: dict[str, Any]) -> PlayerSearchRow:
    club_id = _as_optional_text(row, "club_id")
    return PlayerSearchRow(
        player_id=_as_text(row, "player_id") or _as_text(row, "id"),
        name=_as_text(row, "name"),
        position=_as_text(row, "position"),
        ability=_as_int(row, "ability"),
        potential=_as_int(row, "potential"),
        age=_as_optional_int(row, "age"),
        club_id=club_id,
        club_name=_as_optional_text(row, "club_name"),
        wage_cents=_as_optional_int(row, "wage_cents"),
        years_remaining=_as_optional_int(row, "years_remaining"),
        asking_price_cents=_as_int(row, "asking_price_cents"),
        free_agent=_as_bool(row, "free_agent", club_id is None),
    )


def parse_player_search(result: dict[str, Any]) -> PlayerSearchResult:
    """Parse a ``players.search`` result, tolerating missing fields."""
    raw_players = result.get("players")
    players = tuple(
        _player_search_row(row)
        for row in (raw_players if isinstance(raw_players, list) else [])
        if isinstance(row, dict)
    )
    total = result.get("total")
    try:
        total_count = int(total) if total is not None else len(players)
    except (TypeError, ValueError):
        total_count = len(players)
    return PlayerSearchResult(
        world_id=_as_text(result, "world_id"),
        total=total_count,
        players=players,
    )


def _to_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _text_tuple(value: Any) -> tuple[str, ...]:
    """Coerce a list of names into a tuple of strings."""
    if not isinstance(value, (list, tuple)):
        return ()
    return tuple(str(item) for item in value if item is not None)


def _table_row(row: dict[str, Any]) -> TableRow:
    return TableRow(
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


def _table_rows(rows: Any) -> tuple[TableRow, ...]:
    if not isinstance(rows, list):
        return ()
    return tuple(
        _table_row(row) for row in rows if isinstance(row, dict)
    )


def parse_tactics(result: dict[str, Any]) -> Tactics:
    """Parse a ``tactics.get`` / ``tactics.set`` result.

    Tolerates a missing ``lineup`` or ``updated_at`` (the default response is
    the ``4-4-2`` formation with no stored starters).
    """
    raw_lineup = result.get("lineup")
    lineup = tuple(
        TacticsPlayer(
            player_id=_as_text(row, "player_id"),
            player_name=_as_text(row, "player_name"),
            position=_as_text(row, "position"),
        )
        for row in (raw_lineup if isinstance(raw_lineup, list) else [])
        if isinstance(row, dict)
    )
    updated_at = result.get("updated_at")
    return Tactics(
        world_id=_as_text(result, "world_id"),
        club_id=_as_text(result, "club_id"),
        formation=_as_text(result, "formation", "4-4-2") or "4-4-2",
        lineup=lineup,
        updated_at=str(updated_at) if updated_at else None,
    )


def parse_club_finances(result: dict[str, Any]) -> ClubFinances:
    """Parse a ``clubs.finances`` result, tolerating missing fields.

    ``season_id`` stays ``None`` when the server reports no season (a world
    with no seasons) or omits the field.
    """
    raw_entries = result.get("entries")
    entries = tuple(
        LedgerEntry(
            id=_as_text(row, "id"),
            entry_kind=_as_text(row, "entry_kind"),
            amount_cents=_as_int(row, "amount_cents"),
            fixture_id=_as_text(row, "fixture_id") or None,
            description=_as_text(row, "description"),
            created_at=_as_text(row, "created_at"),
        )
        for row in (raw_entries if isinstance(raw_entries, list) else [])
        if isinstance(row, dict)
    )
    raw_totals = result.get("totals")
    totals_row = raw_totals if isinstance(raw_totals, dict) else {}
    season_id = result.get("season_id")
    return ClubFinances(
        world_id=_as_text(result, "world_id"),
        club_id=_as_text(result, "club_id"),
        season_id=str(season_id) if season_id else None,
        budget_cents=_as_int(result, "budget_cents"),
        wage_budget_cents=_as_int(result, "wage_budget_cents"),
        annual_wage_cents=_as_int(result, "annual_wage_cents"),
        entries=entries,
        totals=LedgerTotals(
            matchday=_as_int(totals_row, "matchday"),
            wages=_as_int(totals_row, "wages"),
            transfer=_as_int(totals_row, "transfer"),
            prize=_as_int(totals_row, "prize"),
            other=_as_int(totals_row, "other"),
            net=_as_int(totals_row, "net"),
        ),
    )


def _match_results(value: Any) -> tuple[MatchResult, ...]:
    return tuple(
        MatchResult(
            fixture_id=_as_text(row, "fixture_id"),
            round=_as_int(row, "round"),
            leg=_as_int(row, "leg"),
            home_club_id=_as_text(row, "home_club_id"),
            away_club_id=_as_text(row, "away_club_id"),
            home_club=_as_text(row, "home_club_name"),
            away_club=_as_text(row, "away_club_name"),
            home_goals=_as_int(row, "home_goals"),
            away_goals=_as_int(row, "away_goals"),
            digest=_as_text(row, "digest"),
            home_scorers=_text_tuple(row.get("home_scorers")),
            away_scorers=_text_tuple(row.get("away_scorers")),
        )
        for row in (value if isinstance(value, list) else [])
        if isinstance(row, dict)
    )


def parse_advance_result(result: dict[str, Any]) -> AdvanceResult:
    """Parse a ``world.advance`` result, tolerating missing fields."""
    raw_rounds = result.get("rounds")
    rounds = (
        tuple(_to_int(round) for round in raw_rounds)
        if isinstance(raw_rounds, list)
        else ()
    )
    return AdvanceResult(
        world_id=_as_text(result, "world_id"),
        season_id=_as_text(result, "season_id"),
        rounds=rounds,
        results=_match_results(result.get("results")),
        standings=_table_rows(result.get("standings")),
    )


def parse_matchday_result(result: dict[str, Any]) -> MatchdayResult:
    """Parse a ``world.matchday`` result for both statuses."""
    raw_live = result.get("live_fixtures")
    live_fixtures = tuple(
        MatchdayFixture(
            fixture_id=_as_text(row, "fixture_id") or _as_text(row, "id"),
            home_club_id=_as_text(row, "home_club_id"),
            home_club_name=_as_text(row, "home_club_name"),
            away_club_id=_as_text(row, "away_club_id"),
            away_club_name=_as_text(row, "away_club_name"),
        )
        for row in (raw_live if isinstance(raw_live, list) else [])
        if isinstance(row, dict)
    )
    return MatchdayResult(
        world_id=_as_text(result, "world_id"),
        season_id=_as_text(result, "season_id"),
        status=_as_text(result, "status") or "completed",
        round=_as_int(result, "round"),
        live_fixtures=live_fixtures,
        results=_match_results(result.get("results")),
        standings=_table_rows(result.get("standings")),
    )


def _match_event(row: dict[str, Any]) -> MatchEvent:
    return MatchEvent(
        minute=_as_int(row, "minute"),
        kind=_as_text(row, "kind"),
        team=_as_text(row, "team"),
        player=_as_text(row, "player"),
        player_name=_as_text(row, "player_name"),
        detail=_as_text(row, "detail"),
    )


def _match_stats(value: Any) -> MatchStats | None:
    """Coerce the optional ``report.stats`` block, or ``None`` when absent.

    The server stores stats as ``{home: {...}, away: {...}}``. Older fixtures
    use a flat ``*_home`` / ``*_away`` shape, so both are accepted. An all-zero
    block means the report predates stats, so it is treated as unavailable.
    """
    if not isinstance(value, dict):
        return None
    home = value.get("home")
    away = value.get("away")
    if isinstance(home, dict) or isinstance(away, dict):
        home_row = home if isinstance(home, dict) else {}
        away_row = away if isinstance(away, dict) else {}
        stats = MatchStats(
            possession_home=_as_int(home_row, "possession"),
            possession_away=_as_int(away_row, "possession"),
            shots_home=_as_int(home_row, "shots"),
            shots_away=_as_int(away_row, "shots"),
            shots_on_target_home=_as_int(home_row, "shots_on_target"),
            shots_on_target_away=_as_int(away_row, "shots_on_target"),
            corners_home=_as_int(home_row, "corners"),
            corners_away=_as_int(away_row, "corners"),
            fouls_home=_as_int(home_row, "fouls"),
            fouls_away=_as_int(away_row, "fouls"),
        )
    else:
        stats = MatchStats(
            possession_home=_as_int(value, "possession_home"),
            possession_away=_as_int(value, "possession_away"),
            shots_home=_as_int(value, "shots_home"),
            shots_away=_as_int(value, "shots_away"),
            shots_on_target_home=_as_int(value, "shots_on_target_home"),
            shots_on_target_away=_as_int(value, "shots_on_target_away"),
            corners_home=_as_int(value, "corners_home"),
            corners_away=_as_int(value, "corners_away"),
            fouls_home=_as_int(value, "fouls_home"),
            fouls_away=_as_int(value, "fouls_away"),
        )
    if stats.possession_home + stats.possession_away == 0:
        return None
    return stats


def _match_assists(value: Any) -> tuple[MatchAssist, ...]:
    """Coerce the optional ``report.assists`` array, tolerating missing rows."""
    if not isinstance(value, (list, tuple)):
        return ()
    return tuple(
        MatchAssist(
            player_id=_as_text(row, "player_id"),
            player_name=_as_text(row, "player_name"),
            team=_as_text(row, "team"),
            minute=_as_int(row, "minute"),
        )
        for row in value
        if isinstance(row, dict)
    )


def _report_labels(value: Any) -> tuple[str, ...]:
    """Coerce scorer/card/injury rows into display labels.

    The wire contract only pins ``[...]``; a row may be a plain name or an
    object with ``player``/``player_name``/``name`` plus optional
    ``minute``, ``kind`` and ``detail``.
    """
    if not isinstance(value, (list, tuple)):
        return ()
    labels: list[str] = []
    for item in value:
        if not isinstance(item, dict):
            if item is not None:
                labels.append(str(item))
            continue
        name = (
            _as_text(item, "player")
            or _as_text(item, "player_name")
            or _as_text(item, "name")
            or _as_text(item, "team")
            or "—"
        )
        minute = item.get("minute")
        if minute is not None:
            name += f" {minute}'"
        kind = _as_text(item, "kind")
        if kind:
            name += f" ({kind.replace('_', ' ')})"
        detail = _as_text(item, "detail")
        if detail:
            name += f" · {detail}"
        labels.append(name)
    return tuple(labels)


def parse_match_report(result: dict[str, Any]) -> MatchReport:
    """Parse a ``matches.report`` result, tolerating missing fields."""
    report = result.get("report")
    report_row = report if isinstance(report, dict) else {}

    raw_events = report_row.get("events")
    events = tuple(
        _match_event(row)
        for row in (raw_events if isinstance(raw_events, list) else [])
        if isinstance(row, dict)
    )
    return MatchReport(
        world_id=_as_text(result, "world_id"),
        fixture_id=_as_text(result, "fixture_id"),
        round=_as_int(result, "round"),
        leg=_as_int(result, "leg"),
        home_club_id=_as_text(result, "home_club_id"),
        home_club_name=_as_text(result, "home_club_name"),
        away_club_id=_as_text(result, "away_club_id"),
        away_club_name=_as_text(result, "away_club_name"),
        home_goals=_as_int(result, "home_goals"),
        away_goals=_as_int(result, "away_goals"),
        digest=_as_text(result, "digest"),
        events=events,
        home_scorers=_report_labels(report_row.get("home_scorers")),
        away_scorers=_report_labels(report_row.get("away_scorers")),
        injuries=_report_labels(report_row.get("injuries")),
        cards=_report_labels(report_row.get("cards")),
        trace_hash=_as_text(report_row, "trace_hash"),
        stats=_match_stats(report_row.get("stats")),
        assists=_match_assists(report_row.get("assists")),
    )


def _lineup_player(row: dict[str, Any]) -> MatchLineupPlayer:
    return MatchLineupPlayer(
        player_id=_as_text(row, "player_id") or _as_text(row, "id"),
        player_name=_as_text(row, "player_name") or _as_text(row, "name"),
        position=_as_text(row, "position"),
        ability=_as_int(row, "ability"),
    )


def _match_lineup(value: Any) -> tuple[MatchLineupPlayer, ...]:
    if not isinstance(value, (list, tuple)):
        return ()
    return tuple(_lineup_player(row) for row in value if isinstance(row, dict))


def _clamp_coord(value: Any, default: float = 50.0) -> float:
    """Coerce a pitch coordinate into ``0..100`` (tolerant of junk)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if number != number:  # NaN
        return default
    return max(0.0, min(100.0, number))


def _pitch_point(raw: Any) -> PitchPoint:
    if isinstance(raw, dict):
        return PitchPoint(
            x=_clamp_coord(raw.get("x")),
            y=_clamp_coord(raw.get("y")),
        )
    if isinstance(raw, (list, tuple)) and len(raw) >= 2:
        return PitchPoint(
            x=_clamp_coord(raw[0]),
            y=_clamp_coord(raw[1]),
        )
    return PitchPoint()


def _pitch_player(row: Any) -> PitchPlayer | None:
    if not isinstance(row, dict):
        return None
    return PitchPlayer(
        player_id=_as_text(row, "player_id") or _as_text(row, "id"),
        team=_as_text(row, "team").strip().lower(),
        x=_clamp_coord(row.get("x")),
        y=_clamp_coord(row.get("y")),
        role=_as_text(row, "role").strip().lower(),
    )


def parse_pitch(raw: Any) -> MatchPitch | None:
    """Parse the optional live ``pitch`` block, or ``None`` when absent.

    Tolerates an old server (no ``pitch``), missing ``ball``/``players`` and
    out-of-range coordinates; coordinates are clamped to ``0..100``.
    """
    if not isinstance(raw, dict):
        return None
    raw_players = raw.get("players")
    players = (
        tuple(
            player
            for player in (
                _pitch_player(row)
                for row in (raw_players if isinstance(raw_players, list) else [])
            )
            if player is not None
        )
        if isinstance(raw_players, list)
        else ()
    )
    possession = _as_text(raw, "possession").strip().lower()
    if possession not in ("home", "away"):
        possession = ""
    return MatchPitch(
        minute=_as_int(raw, "minute"),
        ball=_pitch_point(raw.get("ball")),
        possession=possession,
        players=players,
    )


def _controlled_fields(
    result: dict[str, Any], home_club_id: str, away_club_id: str
) -> dict[str, str]:
    """Parse the per-side control block shared by match state/resume."""
    side = _as_text(result, "controlled_side").strip().lower()
    if side not in ("home", "away"):
        side = ""
    club_id = _as_text(result, "controlled_club_id")
    if not side and club_id:
        if club_id == away_club_id:
            side = "away"
        elif club_id == home_club_id:
            side = "home"
    if not club_id and side:
        club_id = away_club_id if side == "away" else home_club_id

    home_formation = _as_text(result, "home_formation")
    away_formation = _as_text(result, "away_formation")
    home_mentality = _as_text(result, "home_mentality")
    away_mentality = _as_text(result, "away_mentality")
    formation = _as_text(result, "formation")
    mentality = _as_text(result, "mentality")
    if not formation:
        formation = (
            away_formation if side == "away" else home_formation
        )
    if not mentality:
        mentality = (
            away_mentality if side == "away" else home_mentality
        )
    formation = formation or "4-4-2"
    mentality = mentality or "balanced"
    home_formation = home_formation or (
        formation if side != "away" else "4-4-2"
    )
    away_formation = away_formation or (
        formation if side == "away" else "4-4-2"
    )
    home_mentality = home_mentality or (
        mentality if side != "away" else "balanced"
    )
    away_mentality = away_mentality or (
        mentality if side == "away" else "balanced"
    )
    return {
        "controlled_side": side,
        "controlled_club_id": club_id,
        "formation": formation,
        "mentality": mentality,
        "home_formation": home_formation,
        "away_formation": away_formation,
        "home_mentality": home_mentality,
        "away_mentality": away_mentality,
    }


def parse_match_day_state(result: dict[str, Any]) -> MatchDayState:
    """Parse a ``match.start`` / live ``match.state`` result.

    Newer servers also send the club's stored ``formation``/``mentality`` and
    the per-side control block; older ones fall back to ``4-4-2``/``balanced``.
    The kickoff minute is ``0`` when the server omits it.
    """
    home_club_id = _as_text(result, "home_club_id")
    away_club_id = _as_text(result, "away_club_id")
    sides = _controlled_fields(result, home_club_id, away_club_id)
    return MatchDayState(
        world_id=_as_text(result, "world_id"),
        fixture_id=_as_text(result, "fixture_id"),
        status=_as_text(result, "status") or "in_play",
        minute=_as_int(result, "minute", 0),
        home_club_id=home_club_id,
        home_club_name=_as_text(result, "home_club_name"),
        away_club_id=away_club_id,
        away_club_name=_as_text(result, "away_club_name"),
        home_goals=_as_int(result, "home_goals"),
        away_goals=_as_int(result, "away_goals"),
        events=tuple(
            _match_event(row)
            for row in (
                result.get("events") if isinstance(result.get("events"), list) else []
            )
            if isinstance(row, dict)
        ),
        home_lineup=_match_lineup(result.get("home_lineup")),
        away_lineup=_match_lineup(result.get("away_lineup")),
        bench=_match_lineup(result.get("bench")),
        subs_left=_as_int(result, "subs_left", 3),
        booked=_text_tuple(result.get("booked")),
        injured=_text_tuple(result.get("injured")),
        formation=sides["formation"],
        mentality=sides["mentality"],
        pitch=parse_pitch(result.get("pitch")),
        controlled_side=sides["controlled_side"],
        controlled_club_id=sides["controlled_club_id"],
        home_formation=sides["home_formation"],
        away_formation=sides["away_formation"],
        home_mentality=sides["home_mentality"],
        away_mentality=sides["away_mentality"],
        subs_used=_as_int(result, "subs_used"),
    )


def _match_events(value: Any) -> tuple[MatchEvent, ...]:
    if not isinstance(value, (list, tuple)):
        return ()
    return tuple(_match_event(row) for row in value if isinstance(row, dict))


def _match_day_report(result: dict[str, Any]) -> MatchReport | None:
    """Parse the optional full-time ``report`` block of ``match.resume``."""
    raw_report = result.get("report")
    if not isinstance(raw_report, dict):
        return None
    report_source = dict(result)
    if isinstance(raw_report.get("report"), dict):
        # Already a full matches.report payload.
        report_source.update(raw_report)
    else:
        report_source["report"] = raw_report
    return parse_match_report(report_source)


def parse_match_day_result(result: dict[str, Any]) -> MatchDayResult:
    """Parse a ``match.resume`` / ``match.state`` segment or state.

    ``report`` is only parsed when the server sends it (full time). Some
    servers send the full report payload with the scoreboard at the top level;
    others send only the inner ``events``/scorers block. Both are accepted.
    """
    home_club_id = _as_text(result, "home_club_id")
    away_club_id = _as_text(result, "away_club_id")
    sides = _controlled_fields(result, home_club_id, away_club_id)
    return MatchDayResult(
        world_id=_as_text(result, "world_id"),
        fixture_id=_as_text(result, "fixture_id"),
        status=_as_text(result, "status") or "in_play",
        minute=_as_int(result, "minute"),
        home_club_id=home_club_id,
        home_club_name=_as_text(result, "home_club_name"),
        away_club_id=away_club_id,
        away_club_name=_as_text(result, "away_club_name"),
        home_goals=_as_int(result, "home_goals"),
        away_goals=_as_int(result, "away_goals"),
        events=_match_events(result.get("events")),
        new_events=_match_events(result.get("new_events")),
        home_lineup=_match_lineup(result.get("home_lineup")),
        away_lineup=_match_lineup(result.get("away_lineup")),
        bench=_match_lineup(result.get("bench")),
        subs_left=_as_int(result, "subs_left"),
        booked=_text_tuple(result.get("booked")),
        injured=_text_tuple(result.get("injured")),
        formation=sides["formation"],
        mentality=sides["mentality"],
        report=_match_day_report(result),
        subs_used=_as_int(result, "subs_used"),
        pitch=parse_pitch(result.get("pitch")),
        controlled_side=sides["controlled_side"],
        controlled_club_id=sides["controlled_club_id"],
        home_formation=sides["home_formation"],
        away_formation=sides["away_formation"],
        home_mentality=sides["home_mentality"],
        away_mentality=sides["away_mentality"],
        matchday_finished=bool(result.get("matchday_finished")),
    )


def parse_fixture_list(result: dict[str, Any]) -> FixtureList:
    """Parse a ``fixtures.list`` result, tolerating missing fields.

    ``played`` is derived from the explicit flag or the ``status`` string so
    an older server that only sends one of them still renders correctly.
    """
    raw_fixtures = result.get("fixtures")
    fixtures = tuple(
        FixtureRow(
            fixture_id=_as_text(row, "fixture_id") or _as_text(row, "id"),
            season_id=_as_text(row, "season_id"),
            round=_as_int(row, "round"),
            leg=_as_int(row, "leg"),
            match_date=_as_text(row, "match_date"),
            status=_as_text(row, "status"),
            home_club_id=_as_text(row, "home_club_id"),
            home_club_name=_as_text(row, "home_club_name"),
            away_club_id=_as_text(row, "away_club_id"),
            away_club_name=_as_text(row, "away_club_name"),
            home_goals=_as_optional_int(row, "home_goals"),
            away_goals=_as_optional_int(row, "away_goals"),
            played=_as_bool(
                row,
                "played",
                _as_text(row, "status") == "played",
            ),
            live=_as_bool(row, "live", False),
        )
        for row in (raw_fixtures if isinstance(raw_fixtures, list) else [])
        if isinstance(row, dict)
    )
    return FixtureList(
        world_id=_as_text(result, "world_id"),
        season_id=_as_text(result, "season_id"),
        fixtures=fixtures,
    )


def _demo_ties(ties: tuple[Tie, ...]) -> tuple[BracketTie, ...]:
    """Convert the demo bracket's ties to the wire-shaped bracket model."""
    return tuple(
        BracketTie(
            home=tie.home,
            away=tie.away,
            legs=tuple(
                BracketLeg(
                    home_goals=tie.home_legs[index],
                    away_goals=tie.away_legs[index],
                )
                for index in range(min(len(tie.home_legs), len(tie.away_legs)))
            ),
            aggregate_home=tie.home_total,
            aggregate_away=tie.away_total,
            winner=tie.winner,
            decided_by="penalties" if tie.penalties else "aggregate",
        )
        for tie in ties
    )


def _bracket_legs(raw: Any) -> tuple[BracketLeg, ...]:
    if not isinstance(raw, list):
        return ()
    return tuple(
        BracketLeg(
            home_goals=_as_int(leg, "home_goals"),
            away_goals=_as_int(leg, "away_goals"),
        )
        for leg in raw
        if isinstance(leg, dict)
    )


def _penalty_pair(raw: Any) -> tuple[int | None, int | None]:
    if isinstance(raw, dict):
        home = raw.get("home")
        away = raw.get("away")
        return (
            _to_int(home) if home is not None else None,
            _to_int(away) if away is not None else None,
        )
    if isinstance(raw, (list, tuple)) and len(raw) == 2:
        return _to_int(raw[0]), _to_int(raw[1])
    return None, None


def _bracket_tie(raw: dict[str, Any]) -> BracketTie:
    legs = _bracket_legs(raw.get("legs"))
    aggregate = raw.get("aggregate")
    if isinstance(aggregate, dict):
        aggregate_home = _as_int(aggregate, "home")
        aggregate_away = _as_int(aggregate, "away")
    else:
        aggregate_home = sum(leg.home_goals for leg in legs)
        aggregate_away = sum(leg.away_goals for leg in legs)
    penalties_home, penalties_away = _penalty_pair(raw.get("penalties"))
    return BracketTie(
        home=_as_text(raw, "home"),
        away=_as_text(raw, "away"),
        legs=legs,
        aggregate_home=aggregate_home,
        aggregate_away=aggregate_away,
        penalties_home=penalties_home,
        penalties_away=penalties_away,
        winner=_as_text(raw, "winner"),
        decided_by=_as_text(raw, "decided_by"),
    )


def _parse_bracket(payload: Any) -> SeasonBracket:
    """Parse ``liguilla.bracket`` tolerating absent or malformed fields."""
    if not isinstance(payload, dict):
        return SeasonBracket()

    document = payload.get("bracket")
    if not isinstance(document, dict):
        document = payload if "rounds" in payload else {}

    rounds: list[BracketRound] = []
    raw_rounds = document.get("rounds")
    if isinstance(raw_rounds, list):
        for raw_round in raw_rounds:
            if not isinstance(raw_round, dict):
                continue
            raw_ties = raw_round.get("ties")
            ties = (
                tuple(
                    _bracket_tie(tie)
                    for tie in raw_ties
                    if isinstance(tie, dict)
                )
                if isinstance(raw_ties, list)
                else ()
            )
            rounds.append(
                BracketRound(name=_as_text(raw_round, "name"), ties=ties)
            )

    champion = document.get("champion")
    return SeasonBracket(
        champion=champion if isinstance(champion, str) else "",
        rounds=tuple(rounds),
        digest=_as_text(payload, "digest"),
        created_at=_as_text(payload, "created_at"),
    )


def parse_world_events(
    result: dict[str, Any], world_id: str = ""
) -> WorldEvents:
    """Parse ``world.events`` tolerating missing fields on older servers."""
    raw_events = result.get("events")
    events = tuple(
        WorldEvent(
            seq=_as_int(row, "seq"),
            event_id=_as_text(row, "event_id") or _as_text(row, "id"),
            name=_as_text(row, "name"),
            data=row.get("data") if isinstance(row.get("data"), dict) else {},
            created_at=_as_text(row, "created_at"),
            world_id=_as_text(row, "world_id") or world_id,
        )
        for row in (raw_events if isinstance(raw_events, list) else [])
        if isinstance(row, dict)
    )
    return WorldEvents(
        world_id=_as_text(result, "world_id") or world_id,
        latest_seq=_as_int(result, "latest_seq"),
        events=events,
    )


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
        # Requests are still serialized so read-heavy callers (live load,
        # history, lobby actions sharing one data source) keep a predictable
        # order; the transport itself can now route concurrent responses.
        self._lock = asyncio.Lock()
        # The background event consumer may race the first data load, so
        # transport creation is serialized as well.
        self._start_lock = asyncio.Lock()

    @property
    def server_cmd(self) -> str | None:
        """The server command override, if the caller supplied one."""
        return self._server_cmd

    async def _ensure_transport(self) -> StdioTransport:
        if self._transport is not None:
            return self._transport

        async with self._start_lock:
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
        async with self._lock:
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
            if code == "not_found":
                raise NotFoundError(
                    f"{name} error [{code}]: {message}", code=code
                )
            raise DataSourceError(
                f"{name} error [{code}]: {message}", code=code
            )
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
        return _table_rows(result.get("rows"))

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
                player_id=_as_text(row, "id") or _as_text(row, "player_id"),
                injured_matches=_as_int(row, "injured_matches"),
                banned_matches=_as_int(row, "banned_matches"),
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

    async def tactics_get(self, world_id: str, club_id: str) -> Tactics:
        """Read a club's stored tactics (``tactics.get``); token-free."""
        result = await self._call(
            "tactics.get",
            {"world_id": world_id, "club_id": club_id},
        )
        return parse_tactics(result)

    async def clubs_finances(
        self, world_id: str, club_id: str, season_id: str | None = None
    ) -> ClubFinances:
        """Read a club's budget and ledger (``clubs.finances``); token-free."""
        args: dict[str, Any] = {
            "world_id": world_id,
            "club_id": club_id,
        }
        if season_id:
            args["season_id"] = season_id
        result = await self._call("clubs.finances", args)
        return parse_club_finances(result)

    async def clubs_board(
        self, world_id: str, club_id: str, season_id: str | None = None
    ) -> ClubBoard:
        """Read a club's board objective (``clubs.board``); token-free."""
        args: dict[str, Any] = {
            "world_id": world_id,
            "club_id": club_id,
        }
        if season_id:
            args["season_id"] = season_id
        result = await self._call("clubs.board", args)
        return parse_club_board(result)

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
                player_id=_as_text(row, "player_id"),
                from_club_id=_as_text(row, "from_club_id"),
                to_club_id=_as_text(row, "to_club_id"),
            )
            for row in result.get("transfers", [])
            if isinstance(row, dict)
        )

    async def search_players(
        self,
        world_id: str,
        *,
        query: str | None = None,
        club_id: str | None = None,
        position: str | None = None,
        min_ability: int | None = None,
        max_ability: int | None = None,
        min_potential: int | None = None,
        max_age: int | None = None,
        free_agents: bool | None = None,
        sort: str | None = None,
        order: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> PlayerSearchResult:
        """Search the scouting database (``players.search``); token-free."""
        args: dict[str, Any] = {"world_id": world_id}
        filters = {
            "query": query,
            "club_id": club_id,
            "position": position,
            "min_ability": min_ability,
            "max_ability": max_ability,
            "min_potential": min_potential,
            "max_age": max_age,
            "sort": sort,
            "order": order,
            "limit": limit,
            "offset": offset,
        }
        for key, value in filters.items():
            if value is not None and value != "":
                args[key] = value
        if free_agents is not None:
            args["free_agents"] = bool(free_agents)

        result = await self._call("players.search", args)
        return parse_player_search(result)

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
            awards=parse_season_awards(result.get("awards")),
        )

    async def bracket(self, world_id: str, season_id: str) -> SeasonBracket:
        result = await self._call(
            "liguilla.bracket",
            {"world_id": world_id, "season_id": season_id},
        )
        return _parse_bracket(result)

    async def match_report(
        self, world_id: str, fixture_id: str
    ) -> MatchReport:
        result = await self._call(
            "matches.report",
            {"world_id": world_id, "fixture_id": fixture_id},
        )
        return parse_match_report(result)

    async def fixtures_list(
        self,
        world_id: str,
        season_id: str | None = None,
        club_id: str | None = None,
        status: str | None = None,
    ) -> FixtureList:
        """Read the season calendar (``fixtures.list``); token-free.

        ``season_id`` defaults to the server's newest season, ``club_id``
        filters to fixtures where the club is home or away, and ``status`` is
        ``scheduled``/``played``/``all`` (the server defaults to ``all``).
        """
        args: dict[str, Any] = {"world_id": world_id}
        if season_id:
            args["season_id"] = season_id
        if club_id:
            args["club_id"] = club_id
        if status and status != "all":
            args["status"] = status
        result = await self._call("fixtures.list", args)
        return parse_fixture_list(result)

    async def world_events(
        self, world_id: str, after_seq: int = 0
    ) -> WorldEvents:
        """Read the durable event log (``world.events``); token-free.

        ``after_seq=0`` returns every event the server still keeps.
        """
        args: dict[str, Any] = {"world_id": world_id}
        if after_seq:
            args["after_seq"] = int(after_seq)
        result = await self._call("world.events", args)
        return parse_world_events(result, world_id)

    async def events(self) -> AsyncIterator[dict[str, Any]]:
        """Yield pushed ``event`` envelopes as the server sends them."""
        try:
            transport = await self._ensure_transport()
        except DataSourceError:
            return

        while True:
            try:
                yield await transport.next_event()
            except asyncio.CancelledError:
                raise
            except TransportError:
                return

    async def close(self) -> None:
        transport = self._transport
        self._transport = None
        if transport is not None:
            await transport.close()


__all__ = [
    "AdvanceResult",
    "AwardPlayer",
    "BoardObjective",
    "BracketLeg",
    "BracketRound",
    "BracketTie",
    "ClubBoard",
    "ClubFinances",
    "DataSource",
    "DataSourceError",
    "DemoDataSource",
    "FixtureList",
    "FixtureRow",
    "LedgerEntry",
    "LedgerTotals",
    "LiveDataSource",
    "MatchAssist",
    "MatchDayResult",
    "MatchDayState",
    "MatchEvent",
    "MatchReport",
    "MatchResult",
    "MatchStats",
    "MatchdayFixture",
    "MatchdayResult",
    "NotFoundError",
    "PlayerSearchResult",
    "PlayerSearchRow",
    "SeasonAwards",
    "SeasonBracket",
    "SeasonInfo",
    "SeasonSummary",
    "Squad",
    "SquadPlayer",
    "TableRow",
    "TransferDeal",
    "WorldEvent",
    "WorldEvents",
    "OwnedClub",
    "WorldInfo",
    "parse_advance_result",
    "parse_club_board",
    "parse_club_finances",
    "parse_fixture_list",
    "parse_match_report",
    "parse_matchday_result",
    "parse_player_search",
    "parse_season_awards",
    "parse_world_events",
]
