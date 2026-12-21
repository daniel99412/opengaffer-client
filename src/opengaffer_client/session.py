"""Multiplayer session and lobby client for protocol v0.

This module owns the *control plane* requests that are not part of the
read-only :class:`~opengaffer_client.data_source.DataSource` surface:
accounts, seats and the per-world host lease.

The session token lives in this object in memory. The app may optionally
persist it through :mod:`opengaffer_client.state` so a restart can resume the
session; that file holds only the token, a timestamp and the display name. The
token is never logged, and :meth:`SessionClient.close` clears the in-memory
copy when the app unmounts.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from .data_source import (
    DEFAULT_TIMEOUT,
    AdvanceResult,
    DataSourceError,
    FixtureList,
    MatchDayResult,
    MatchDayState,
    MatchReport,
    MatchdayResult,
    OwnedClub,
    SeasonInfo,
    TableRow,
    Tactics,
    TacticsPlayer,
    WorldInfo,
    parse_advance_result,
    parse_fixture_list,
    parse_match_day_result,
    parse_match_day_state,
    parse_match_report,
    parse_matchday_result,
    parse_tactics,
)
from .protocol import request
from .transport import StdioTransport, TransportError, server_command


class SessionError(DataSourceError):
    """A protocol error returned by a session/seat/lease request."""

    def __init__(
        self,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.details = details or {}


@dataclass(frozen=True)
class Account:
    """The account attached to a session."""

    id: str = ""
    display_name: str = ""


@dataclass(frozen=True)
class AuthSession:
    """Result of ``session.create`` or ``session.resume``."""

    session_id: str = ""
    expires_at: str = ""
    created_at: str = ""
    account: Account = field(default_factory=Account)
    # The plaintext token is returned once; keep it out of reprs.
    token: str = field(default="", repr=False)


@dataclass(frozen=True)
class Seat:
    """One row from ``world.seats`` / ``clubs.claim``."""

    world_id: str = ""
    club_id: str = ""
    status: str = ""
    manager_session_id: str = ""
    claimed_at: str = ""
    version: int = 0
    club_name: str = ""
    club_short_name: str = ""
    manager_account_id: str = ""


@dataclass(frozen=True)
class Lease:
    """The host lease for a world."""

    world_id: str = ""
    owner_session_id: str = ""
    epoch: int = 0
    expires_at: str = ""


@dataclass(frozen=True)
class CreateWorldResult:
    """The payload from ``world.create``.

    The server builds a fresh catalog-backed Liga MX world with a scheduled
    season and fixtures, opens the AI seats and grants the creator the host
    lease. ``clubs``/``players``/``fixtures``/``seats``/``free_agents`` are
    counts; the parser also accepts lists for those fields.
    """

    world_id: str = ""
    season_id: str = ""
    name: str = ""
    clubs: int = 0
    players: int = 0
    fixtures: int = 0
    seats: int = 0
    free_agents: int = 0
    host_epoch: int = 0


@dataclass(frozen=True)
class Invite:
    """Result of ``session.invite``; ``code`` is shown only once."""

    code: str = field(default="", repr=False)
    invite: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class JoinedWorld:
    """The world a ``session.join`` request landed in."""

    id: str = ""
    name: str = ""
    status: str = ""


@dataclass(frozen=True)
class JoinInviteResult:
    """Result of ``session.join``.

    ``token`` is only returned when the invite's credentials created a new
    account; joining while already logged in keeps the existing token. The
    joined session id and account are always reported.
    """

    session_id: str = ""
    expires_at: str = ""
    account: Account = field(default_factory=Account)
    world: JoinedWorld = field(default_factory=JoinedWorld)
    role: str = ""
    invite: dict[str, Any] = field(default_factory=dict)
    token: str = field(default="", repr=False)

    @property
    def world_id(self) -> str:
        return self.world.id


@dataclass(frozen=True)
class SignedTransfer:
    """The ``transfer`` row returned by ``transfers.sign``.

    Names are optional: the server's response only guarantees the ids, but
    ``transfers.list`` rows can be used to fill them in for display.
    """

    id: str = ""
    world_id: str = ""
    season_id: str = ""
    player_id: str = ""
    player_name: str = ""
    from_club_id: str = ""
    from_club_name: str = ""
    to_club_id: str = ""
    to_club_name: str = ""
    fee_cents: int = 0
    wage_cents: int = 0
    created_at: str = ""

    @property
    def is_free_agent(self) -> bool:
        """True when the player arrived without a selling club."""
        return not self.from_club_id


@dataclass(frozen=True)
class ClubBudget:
    """The buyer/seller budget snapshot returned by ``transfers.sign``."""

    club_id: str = ""
    budget_cents: int = 0
    wage_budget_cents: int = 0


@dataclass(frozen=True)
class Contract:
    """The new active contract created by ``transfers.sign``."""

    id: str = ""
    world_id: str = ""
    player_id: str = ""
    club_id: str = ""
    wage_cents: int = 0
    years_remaining: int = 0
    signed_on: str = ""
    expires_on: str = ""
    active: bool = False


@dataclass(frozen=True)
class SignResult:
    """The payload from ``transfers.sign``."""

    transfer: SignedTransfer = field(default_factory=SignedTransfer)
    buyer: ClubBudget | None = None
    seller: ClubBudget | None = None
    contract: Contract = field(default_factory=Contract)


@dataclass(frozen=True)
class ContractRenewalResult:
    """The payload from ``contracts.renew``.

    The server replaces the player's active contract with a new wage/length and
    returns the club's refreshed budget snapshot.
    """

    world_id: str = ""
    club_id: str = ""
    player_id: str = ""
    contract: Contract = field(default_factory=Contract)
    club: ClubBudget | None = None


@dataclass(frozen=True)
class ContractReleaseResult:
    """The payload from ``contracts.release``."""

    released: bool = False
    player_id: str = ""
    club_id: str = ""
    squad_size: int = 0


@dataclass(frozen=True)
class AIMarketMove:
    """One persisted AI signing from ``world.ai_market``.

    The contract only guarantees ids; ``club_name`` and ``player_name`` are
    filled in by the server for display and ``from_club_id`` is ``None`` for a
    free agent (stored here as an empty string).
    """

    club_id: str = ""
    club_name: str = ""
    player_id: str = ""
    player_name: str = ""
    from_club_id: str = ""
    fee_cents: int = 0
    reason: str = ""

    @property
    def is_free_agent(self) -> bool:
        """True when the AI club signed a player without a selling club."""
        return not self.from_club_id


@dataclass(frozen=True)
class AIMarketResult:
    """The payload from ``world.ai_market``."""

    moves: tuple[AIMarketMove, ...] = ()
    clubs_changed: int = 0

    @property
    def move_count(self) -> int:
        return len(self.moves)


@dataclass(frozen=True)
class ContractRenewal:
    """One AI renewal from ``world.ai_contracts``.

    The server extends the deal and raises the wage under the club's wage
    budget; both the old and new wage/years are reported for display.
    """

    club_id: str = ""
    club_name: str = ""
    player_id: str = ""
    player_name: str = ""
    old_wage_cents: int = 0
    new_wage_cents: int = 0
    old_years_remaining: int = 0
    new_years_remaining: int = 0


@dataclass(frozen=True)
class ContractRelease:
    """One AI release from ``world.ai_contracts``.

    The protocol example also carries ``old_wage_cents`` and
    ``old_years_remaining`` on releases; both are parsed when present but the
    summary does not depend on them.
    """

    club_id: str = ""
    club_name: str = ""
    player_id: str = ""
    player_name: str = ""
    reason: str = ""
    old_wage_cents: int = 0
    old_years_remaining: int = 0


@dataclass(frozen=True)
class AIContractsResult:
    """The payload from ``world.ai_contracts``."""

    renewals: tuple[ContractRenewal, ...] = ()
    releases: tuple[ContractRelease, ...] = ()
    clubs_changed: int = 0

    @property
    def renewal_count(self) -> int:
        return len(self.renewals)

    @property
    def release_count(self) -> int:
        return len(self.releases)

    @property
    def top_renewal(self) -> ContractRenewal | None:
        return self.renewals[0] if self.renewals else None


@dataclass(frozen=True)
class ContractChange:
    """One expired or renewed contract from ``world.offseason``."""

    contract_id: str = ""
    player_id: str = ""
    player_name: str = ""
    club_id: str = ""
    club_name: str = ""
    wage_cents: int = 0
    years: int = 0


@dataclass(frozen=True)
class YouthPlayer:
    """One promoted youth player from ``world.offseason``."""

    player_id: str = ""
    name: str = ""
    club_id: str = ""
    club_name: str = ""
    age: int = 0
    position: str = ""
    ability: int = 0
    potential: int = 0


@dataclass(frozen=True)
class PlayerImprovement:
    """The ``development.best_improver`` row from ``world.offseason``."""

    player_id: str = ""
    player_name: str = ""
    club_id: str = ""
    before: int = 0
    after: int = 0
    delta: int = 0


@dataclass(frozen=True)
class NextSeason:
    """The season created by ``world.offseason``."""

    id: str = ""
    name: str = ""
    status: str = ""
    seed: int = 0
    starts_on: str = ""
    ends_on: str = ""
    fixtures: int = 0


@dataclass(frozen=True)
class TrainingChange:
    """One player ability/potential change from ``world.train``.

    ``changes`` rows omit ``delta``; the parser derives it from the ability
    before and after. ``top_improvers``/``top_decliners`` rows carry it.
    """

    player_id: str = ""
    player_name: str = ""
    club_id: str = ""
    old_ability: int = 0
    new_ability: int = 0
    old_potential: int = 0
    new_potential: int = 0
    delta: int = 0

    @property
    def ability_delta(self) -> int:
        return self.new_ability - self.old_ability


@dataclass(frozen=True)
class TrainingResult:
    """The payload from ``world.train`` (one cycle per played round)."""

    world_id: str = ""
    season_id: str = ""
    week: int = 0
    players: int = 0
    improved: int = 0
    declined: int = 0
    unchanged: int = 0
    clubs_changed: int = 0
    changes: tuple[TrainingChange, ...] = ()
    top_improvers: tuple[TrainingChange, ...] = ()
    top_decliners: tuple[TrainingChange, ...] = ()

    @property
    def change_count(self) -> int:
        return len(self.changes)

    @property
    def top_improver(self) -> TrainingChange | None:
        return self.top_improvers[0] if self.top_improvers else None


@dataclass(frozen=True)
class OffseasonResult:
    """The payload from ``world.offseason``."""

    world_id: str = ""
    season_id: str = ""
    finished: bool = False
    champion: dict[str, Any] | None = None
    standings: tuple[TableRow, ...] = ()
    expired: tuple[ContractChange, ...] = ()
    renewed: tuple[ContractChange, ...] = ()
    youth: tuple[YouthPlayer, ...] = ()
    best_improver: PlayerImprovement | None = None
    next_season: NextSeason | None = None
    fixtures_created: int = 0
    digest: str = ""

    @property
    def champion_name(self) -> str:
        champion = self.champion or {}
        name = champion.get("club_name") or champion.get("name")
        if name:
            return str(name)
        if self.standings:
            return self.standings[0].club
        return "—"

    @property
    def expired_count(self) -> int:
        return len(self.expired)

    @property
    def renewed_count(self) -> int:
        return len(self.renewed)

    @property
    def youth_count(self) -> int:
        return len(self.youth)

    @property
    def fixtures(self) -> int:
        """Fixtures created for the next season, tolerating either field."""
        if self.fixtures_created:
            return self.fixtures_created
        return self.next_season.fixtures if self.next_season else 0


def _text(row: dict[str, Any], key: str, default: str = "") -> str:
    value = row.get(key, default)
    return default if value is None else str(value)


def _int(row: dict[str, Any], key: str, default: int = 0) -> int:
    value = row.get(key, default)
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _seat_from(row: dict[str, Any]) -> Seat:
    return Seat(
        world_id=_text(row, "world_id"),
        club_id=_text(row, "club_id"),
        status=_text(row, "status"),
        manager_session_id=_text(row, "manager_session_id"),
        claimed_at=_text(row, "claimed_at"),
        version=_int(row, "version"),
        club_name=_text(row, "club_name"),
        club_short_name=_text(row, "club_short_name"),
        manager_account_id=_text(row, "manager_account_id"),
    )


def _optional_text(row: dict[str, Any], key: str) -> str:
    value = row.get(key)
    return "" if value is None else str(value)


def _count(row: dict[str, Any], key: str) -> int:
    """Read a count, tolerating the server returning the full list."""
    value = row.get(key)
    if isinstance(value, list):
        return len(value)
    return _int(row, key)


def _signed_transfer(row: dict[str, Any]) -> SignedTransfer:
    return SignedTransfer(
        id=_text(row, "id"),
        world_id=_text(row, "world_id"),
        season_id=_text(row, "season_id"),
        player_id=_text(row, "player_id"),
        player_name=_text(row, "player_name"),
        from_club_id=_optional_text(row, "from_club_id"),
        from_club_name=_text(row, "from_club_name"),
        to_club_id=_text(row, "to_club_id"),
        to_club_name=_text(row, "to_club_name"),
        fee_cents=_int(row, "fee_cents"),
        wage_cents=_int(row, "wage_cents"),
        created_at=_text(row, "created_at"),
    )


def _club_budget(row: Any) -> ClubBudget | None:
    if not isinstance(row, dict):
        return None
    return ClubBudget(
        club_id=_text(row, "club_id"),
        budget_cents=_int(row, "budget_cents"),
        wage_budget_cents=_int(row, "wage_budget_cents"),
    )


def _contract(row: Any) -> Contract:
    if not isinstance(row, dict):
        return Contract()
    return Contract(
        id=_text(row, "id"),
        world_id=_text(row, "world_id"),
        player_id=_text(row, "player_id"),
        club_id=_text(row, "club_id"),
        wage_cents=_int(row, "wage_cents"),
        years_remaining=_int(row, "years_remaining"),
        signed_on=_text(row, "signed_on"),
        expires_on=_text(row, "expires_on"),
        active=bool(row.get("active")),
    )


def _sign_result(result: dict[str, Any]) -> SignResult:
    transfer = result.get("transfer")
    return SignResult(
        transfer=_signed_transfer(
            transfer if isinstance(transfer, dict) else {}
        ),
        buyer=_club_budget(result.get("buyer")),
        seller=_club_budget(result.get("seller")),
        contract=_contract(result.get("contract")),
    )


def _contract_renewal_result(result: dict[str, Any]) -> ContractRenewalResult:
    club_id = _text(result, "club_id")
    budget = _club_budget(result.get("club"))
    if budget is not None and not budget.club_id:
        budget = ClubBudget(
            club_id=club_id,
            budget_cents=budget.budget_cents,
            wage_budget_cents=budget.wage_budget_cents,
        )
    return ContractRenewalResult(
        world_id=_text(result, "world_id"),
        club_id=club_id,
        player_id=_text(result, "player_id"),
        contract=_contract(result.get("contract")),
        club=budget,
    )


def _contract_release_result(result: dict[str, Any]) -> ContractReleaseResult:
    return ContractReleaseResult(
        released=bool(result.get("released")),
        player_id=_text(result, "player_id"),
        club_id=_text(result, "club_id"),
        squad_size=_int(result, "squad_size"),
    )


def _ai_market_move(row: dict[str, Any]) -> AIMarketMove:
    return AIMarketMove(
        club_id=_text(row, "club_id"),
        club_name=_text(row, "club_name"),
        player_id=_text(row, "player_id"),
        player_name=_text(row, "player_name"),
        from_club_id=_optional_text(row, "from_club_id"),
        fee_cents=_int(row, "fee_cents"),
        reason=_text(row, "reason"),
    )


def _ai_market_result(result: dict[str, Any]) -> AIMarketResult:
    raw_moves = result.get("moves")
    moves = (
        tuple(
            _ai_market_move(row)
            for row in raw_moves
            if isinstance(row, dict)
        )
        if isinstance(raw_moves, list)
        else ()
    )
    return AIMarketResult(
        moves=moves,
        clubs_changed=_int(result, "clubs_changed"),
    )


def _contract_renewal(row: dict[str, Any]) -> ContractRenewal:
    return ContractRenewal(
        club_id=_text(row, "club_id"),
        club_name=_text(row, "club_name"),
        player_id=_text(row, "player_id"),
        player_name=_text(row, "player_name"),
        old_wage_cents=_int(row, "old_wage_cents"),
        new_wage_cents=_int(row, "new_wage_cents"),
        old_years_remaining=_int(row, "old_years_remaining"),
        new_years_remaining=_int(row, "new_years_remaining"),
    )


def _contract_release(row: dict[str, Any]) -> ContractRelease:
    return ContractRelease(
        club_id=_text(row, "club_id"),
        club_name=_text(row, "club_name"),
        player_id=_text(row, "player_id"),
        player_name=_text(row, "player_name"),
        reason=_text(row, "reason"),
        old_wage_cents=_int(row, "old_wage_cents"),
        old_years_remaining=_int(row, "old_years_remaining"),
    )


def _contract_rows(rows: Any, parser: Any) -> tuple[Any, ...]:
    if not isinstance(rows, list):
        return ()
    return tuple(parser(row) for row in rows if isinstance(row, dict))


def _ai_contracts_result(result: dict[str, Any]) -> AIContractsResult:
    return AIContractsResult(
        renewals=_contract_rows(result.get("renewals"), _contract_renewal),
        releases=_contract_rows(result.get("releases"), _contract_release),
        clubs_changed=_int(result, "clubs_changed"),
    )


def _contract_change(row: dict[str, Any]) -> ContractChange:
    return ContractChange(
        contract_id=_text(row, "contract_id", _text(row, "id")),
        player_id=_text(row, "player_id"),
        player_name=_text(row, "player_name"),
        club_id=_text(row, "club_id"),
        club_name=_text(row, "club_name"),
        wage_cents=_int(row, "wage_cents"),
        years=_int(row, "years"),
    )


def _youth_player(row: dict[str, Any]) -> YouthPlayer:
    return YouthPlayer(
        player_id=_text(row, "player_id", _text(row, "id")),
        name=_text(row, "name"),
        club_id=_text(row, "club_id"),
        club_name=_text(row, "club_name"),
        age=_int(row, "age"),
        position=_text(row, "position"),
        ability=_int(row, "ability"),
        potential=_int(row, "potential"),
    )


def _player_improvement(row: dict[str, Any]) -> PlayerImprovement:
    before = _int(row, "from")
    after = _int(row, "to")
    delta = (
        _int(row, "delta") if row.get("delta") is not None else after - before
    )
    return PlayerImprovement(
        player_id=_text(row, "player_id"),
        player_name=_text(row, "player_name"),
        club_id=_text(row, "club_id"),
        before=before,
        after=after,
        delta=delta,
    )


def _next_season(row: Any) -> NextSeason | None:
    if not isinstance(row, dict):
        return None
    return NextSeason(
        id=_text(row, "id"),
        name=_text(row, "name"),
        status=_text(row, "status"),
        seed=_int(row, "seed"),
        starts_on=_text(row, "starts_on"),
        ends_on=_text(row, "ends_on"),
        fixtures=_int(row, "fixtures"),
    )


def _offseason_table_row(row: dict[str, Any]) -> TableRow:
    return TableRow(
        position=_int(row, "position"),
        club=_text(row, "club_name"),
        club_id=_text(row, "club_id"),
        played=_int(row, "played"),
        won=_int(row, "won"),
        drawn=_int(row, "drawn"),
        lost=_int(row, "lost"),
        goals_for=_int(row, "goals_for"),
        goals_against=_int(row, "goals_against"),
        points=_int(row, "points"),
    )


def _offseason_rows(rows: Any) -> tuple[dict[str, Any], ...]:
    if not isinstance(rows, list):
        return ()
    return tuple(row for row in rows if isinstance(row, dict))


def _training_change(row: dict[str, Any]) -> TrainingChange:
    old_ability = _int(row, "old_ability")
    new_ability = _int(row, "new_ability")
    delta = (
        _int(row, "delta")
        if row.get("delta") is not None
        else new_ability - old_ability
    )
    return TrainingChange(
        player_id=_text(row, "player_id"),
        player_name=_text(row, "player_name"),
        club_id=_text(row, "club_id"),
        old_ability=old_ability,
        new_ability=new_ability,
        old_potential=_int(row, "old_potential"),
        new_potential=_int(row, "new_potential"),
        delta=delta,
    )


def _training_rows(rows: Any) -> tuple[TrainingChange, ...]:
    if not isinstance(rows, list):
        return ()
    return tuple(
        _training_change(row) for row in rows if isinstance(row, dict)
    )


def _training_result(result: dict[str, Any]) -> TrainingResult:
    return TrainingResult(
        world_id=_text(result, "world_id"),
        season_id=_text(result, "season_id"),
        week=_int(result, "week"),
        players=_int(result, "players"),
        improved=_int(result, "improved"),
        declined=_int(result, "declined"),
        unchanged=_int(result, "unchanged"),
        clubs_changed=_int(result, "clubs_changed"),
        changes=_training_rows(result.get("changes")),
        top_improvers=_training_rows(result.get("top_improvers")),
        top_decliners=_training_rows(result.get("top_decliners")),
    )


def _offseason_result(result: dict[str, Any]) -> OffseasonResult:
    contracts = result.get("contracts")
    contract_rows = contracts if isinstance(contracts, dict) else {}
    development = result.get("development")
    development_rows = development if isinstance(development, dict) else {}
    improver = development_rows.get("best_improver")
    champion = result.get("champion")

    return OffseasonResult(
        world_id=_text(result, "world_id"),
        season_id=_text(result, "season_id"),
        finished=bool(result.get("finished")),
        champion=champion if isinstance(champion, dict) else None,
        standings=tuple(
            _offseason_table_row(row)
            for row in _offseason_rows(result.get("standings"))
        ),
        expired=tuple(
            _contract_change(row)
            for row in _offseason_rows(contract_rows.get("expired"))
        ),
        renewed=tuple(
            _contract_change(row)
            for row in _offseason_rows(contract_rows.get("renewed"))
        ),
        youth=tuple(
            _youth_player(row)
            for row in _offseason_rows(result.get("youth"))
        ),
        best_improver=(
            _player_improvement(improver)
            if isinstance(improver, dict)
            else None
        ),
        next_season=_next_season(result.get("next_season")),
        fixtures_created=_int(result, "fixtures_created"),
        digest=_text(result, "digest"),
    )


class SessionClient:
    """Async client for accounts, seats, host leases and invites.

    A single :class:`~opengaffer_client.transport.stdio.StdioTransport` is
    started lazily on the first call. :attr:`token` is the only copy of the
    session secret kept by the client and it lives in memory.
    """

    def __init__(
        self,
        server_cmd: str | None = None,
        *,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self._server_cmd = server_cmd
        self._timeout = timeout
        self._transport: StdioTransport | None = None
        self._token: str | None = None
        self._session_id: str | None = None
        self._account_id: str | None = None
        self._display_name: str = ""

    # ── session state ──────────────────────────────────────────────────

    @property
    def token(self) -> str | None:
        """The in-memory session token, or ``None`` when logged out."""
        return self._token

    @property
    def session_id(self) -> str | None:
        return self._session_id

    @property
    def account_id(self) -> str | None:
        """The signed-in account id, or ``None`` when logged out."""
        return self._account_id

    @property
    def display_name(self) -> str:
        return self._display_name

    @property
    def is_authenticated(self) -> bool:
        return self._token is not None

    def clear_session(self) -> None:
        """Forget the token and account data without touching the server."""
        self._token = None
        self._session_id = None
        self._account_id = None
        self._display_name = ""

    # ── transport plumbing ─────────────────────────────────────────────

    async def _ensure_transport(self) -> StdioTransport:
        if self._transport is not None:
            return self._transport

        try:
            transport = StdioTransport(
                command=server_command(self._server_cmd),
                timeout=self._timeout,
            )
            # Session requests never consume pushed events. Dropping them at
            # the transport keeps the queue from growing without ever turning
            # an event line into the response to a request.
            transport.set_event_handler(lambda _event: None)
            await transport.start()
        except (OSError, ValueError, TransportError) as exc:
            raise SessionError(
                "transport", f"cannot reach the server: {exc}"
            ) from exc
        self._transport = transport
        return transport

    async def _call(
        self, name: str, args: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        transport = await self._ensure_transport()
        try:
            response = await transport.send(request(name, args))
        except (OSError, TransportError) as exc:
            raise SessionError("transport", f"{name} failed: {exc}") from exc

        body = response.get("body", {})
        if body.get("ok") is not True:
            error = body.get("error") or {}
            details = error.get("details")
            raise SessionError(
                _text(error, "code", "unknown"),
                _text(error, "message", "unknown error"),
                details if isinstance(details, dict) else None,
            )
        result = body.get("result")
        return result if isinstance(result, dict) else {}

    def _require_token(self) -> str:
        if self._token is None:
            raise SessionError(
                "unauthorized",
                "no session token; log in before sending this request",
            )
        return self._token

    # ── accounts ───────────────────────────────────────────────────────

    async def create_session(
        self,
        display_name: str,
        password: str,
        email: str | None = None,
    ) -> AuthSession:
        """Create an account and a session; stores the token in memory."""
        args: dict[str, Any] = {
            "display_name": display_name,
            "password": password,
        }
        if email:
            args["email"] = email

        result = await self._call("session.create", args)
        token = _text(result, "token")
        if not token:
            raise SessionError(
                "unauthorized", "server did not return a session token"
            )
        self._token = token
        return self._adopt(result, token)

    async def login(
        self,
        display_name: str,
        password: str,
    ) -> AuthSession:
        """Log into an existing account (``session.login``)."""
        result = await self._call(
            "session.login",
            {"display_name": display_name, "password": password},
        )
        token = _text(result, "token")
        if not token:
            raise SessionError(
                "unauthorized", "server did not return a session token"
            )
        self._token = token
        return self._adopt(result, token)

    async def resume_session(self, token: str | None = None) -> AuthSession:
        """Validate ``token`` (defaults to the stored one) and keep it."""
        candidate = token or self._token
        if not candidate:
            raise SessionError(
                "unauthorized", "no session token to resume; log in first"
            )

        result = await self._call("session.resume", {"token": candidate})
        self._token = candidate
        return self._adopt(result, candidate)

    async def revoke_session(self) -> bool:
        """Revoke the current session and clear the in-memory token."""
        token = self._token
        if token is None:
            return False
        try:
            await self._call("session.revoke", {"token": token})
            return True
        finally:
            self.clear_session()

    def _adopt(self, result: dict[str, Any], token: str) -> AuthSession:
        account = result.get("account")
        account_row = account if isinstance(account, dict) else {}
        session = AuthSession(
            session_id=_text(result, "session_id"),
            expires_at=_text(result, "expires_at"),
            created_at=_text(result, "created_at"),
            account=Account(
                id=_text(account_row, "id"),
                display_name=_text(account_row, "display_name"),
            ),
            token=token,
        )
        self._session_id = session.session_id
        self._account_id = session.account.id or None
        self._display_name = session.account.display_name
        return session

    # ── worlds ─────────────────────────────────────────────────────────

    async def create_world(
        self, name: str, seed: int | None = None
    ) -> CreateWorldResult:
        """Create a new catalog-backed world as the logged-in session.

        The server builds an 18-club Liga MX world with a scheduled season,
        league fixtures and AI seats, and grants the creator the host lease.
        No world lease is needed to create; only the session token.
        """
        args: dict[str, Any] = {
            "name": name,
            "token": self._require_token(),
        }
        if seed is not None:
            args["seed"] = int(seed)

        result = await self._call("world.create", args)
        return CreateWorldResult(
            world_id=_text(result, "world_id"),
            season_id=_text(result, "season_id"),
            name=_text(result, "name"),
            clubs=_count(result, "clubs"),
            players=_count(result, "players"),
            fixtures=_count(result, "fixtures"),
            seats=_count(result, "seats"),
            free_agents=_count(result, "free_agents"),
            host_epoch=_int(result, "host_epoch"),
        )

    async def worlds(self, token: str | None = None) -> list[WorldInfo]:
        """List worlds; pass the session token to include ``your_clubs``."""
        use_token = token if token is not None else self._token
        args: dict[str, Any] = {}
        if use_token:
            args["token"] = use_token
        result = await self._call("world.list", args)
        worlds: list[WorldInfo] = []
        for row in result.get("worlds", []):
            if not isinstance(row, dict):
                continue
            raw_clubs = row.get("your_clubs")
            clubs = tuple(
                OwnedClub(
                    club_id=_text(club, "club_id"),
                    club_name=_text(club, "club_name"),
                    club_short_name=_text(club, "club_short_name"),
                )
                for club in (raw_clubs if isinstance(raw_clubs, list) else [])
                if isinstance(club, dict)
            )
            worlds.append(
                WorldInfo(
                    id=_text(row, "id"),
                    name=_text(row, "name"),
                    status=_text(row, "status"),
                    created_at=_text(row, "created_at"),
                    your_clubs=clubs,
                )
            )
        return worlds

    async def seasons(self, world_id: str) -> list[SeasonInfo]:
        """List a world's seasons (``season.list``; token-free)."""
        result = await self._call("season.list", {"world_id": world_id})
        return [
            SeasonInfo(
                id=_text(row, "id"),
                world_id=_text(row, "world_id") or world_id,
                competition_id=_text(row, "competition_id"),
                edition_id=_text(row, "edition_id"),
                name=_text(row, "name"),
                status=_text(row, "status"),
                seed=_int(row, "seed"),
                starts_on=_text(row, "starts_on"),
                ends_on=_text(row, "ends_on"),
            )
            for row in result.get("seasons", [])
            if isinstance(row, dict)
        ]

    async def fixtures_list(
        self,
        world_id: str,
        season_id: str | None = None,
        club_id: str | None = None,
        status: str | None = None,
    ) -> FixtureList:
        """Read the season calendar (``fixtures.list``; token-free)."""
        args: dict[str, Any] = {"world_id": world_id}
        if season_id:
            args["season_id"] = season_id
        if club_id:
            args["club_id"] = club_id
        if status and status != "all":
            args["status"] = status
        return parse_fixture_list(await self._call("fixtures.list", args))

    # ── seats ──────────────────────────────────────────────────────────

    async def seats(self, world_id: str) -> list[Seat]:
        """List every seat in ``world_id`` (no token required)."""
        result = await self._call("world.seats", {"world_id": world_id})
        return [
            _seat_from(row)
            for row in result.get("seats", [])
            if isinstance(row, dict)
        ]

    async def claim(
        self,
        world_id: str,
        club_id: str,
        expected_version: int,
    ) -> Seat:
        """Claim a seat with optimistic concurrency."""
        result = await self._call(
            "clubs.claim",
            {
                "world_id": world_id,
                "club_id": club_id,
                "expected_version": expected_version,
                "token": self._require_token(),
            },
        )
        seat = result.get("seat")
        return _seat_from(seat if isinstance(seat, dict) else {})

    # ── host lease ─────────────────────────────────────────────────────

    async def acquire_host(
        self, world_id: str, ttl_seconds: int | None = None
    ) -> Lease:
        args: dict[str, Any] = {
            "world_id": world_id,
            "token": self._require_token(),
        }
        if ttl_seconds is not None:
            args["ttl_seconds"] = ttl_seconds
        return self._lease_from(await self._call("host.acquire", args))

    async def renew_host(
        self, world_id: str, ttl_seconds: int | None = None
    ) -> Lease:
        args: dict[str, Any] = {
            "world_id": world_id,
            "token": self._require_token(),
        }
        if ttl_seconds is not None:
            args["ttl_seconds"] = ttl_seconds
        return self._lease_from(await self._call("host.renew", args))

    async def release_host(self, world_id: str) -> bool:
        result = await self._call(
            "host.release",
            {"world_id": world_id, "token": self._require_token()},
        )
        return bool(result.get("released"))

    @staticmethod
    def _lease_from(result: dict[str, Any]) -> Lease:
        return Lease(
            world_id=_text(result, "world_id"),
            owner_session_id=_text(result, "owner_session_id"),
            epoch=_int(result, "epoch"),
            expires_at=_text(result, "expires_at"),
        )

    # ── matchdays ──────────────────────────────────────────────────────

    async def match_report(
        self, world_id: str, fixture_id: str
    ) -> MatchReport:
        """Read a played fixture's report (``matches.report``).

        Read-only and token-free: any client that knows the world and
        fixture ids may inspect a match that has already been played.
        """
        result = await self._call(
            "matches.report",
            {"world_id": world_id, "fixture_id": fixture_id},
        )
        return parse_match_report(result)

    async def start_match(
        self, world_id: str, fixture_id: str
    ) -> MatchDayState:
        """Kick off a fixture and stop at the half-time break (``match.start``).

        The server requires the session token, an unplayed fixture and the
        manager's club among the two sides. It returns the scoreboard so far,
        both XIs, the manager's bench and the stored formation/mentality.
        """
        result = await self._call(
            "match.start",
            {
                "world_id": world_id,
                "fixture_id": fixture_id,
                "token": self._require_token(),
            },
        )
        return parse_match_day_state(result)

    async def match_state(
        self, world_id: str, fixture_id: str
    ) -> MatchDayResult:
        """Read a fixture's authoritative live state (``match.state``).

        Requires a session token (seat owner or host lease). A live match
        answers the same in-play shape as ``match.resume`` with an empty
        ``new_events``; a finished match answers ``status="finished"`` with the
        final score and report; an unplayed fixture answers
        ``status="scheduled"``.
        """
        result = await self._call(
            "match.state",
            {
                "world_id": world_id,
                "fixture_id": fixture_id,
                "token": self._require_token(),
            },
        )
        return parse_match_day_result(result)

    async def resume_match(
        self,
        world_id: str,
        fixture_id: str,
        substitutions: Sequence[dict[str, str]] = (),
        mentality: str = "balanced",
        *,
        formation: str | None = None,
        minutes: int = 5,
        pause_on_events: bool = True,
        expected_minute: int | None = None,
    ) -> MatchDayResult:
        """Play a clock segment with the current decisions (``match.resume``).

        ``minutes`` is the requested segment length (``1..15``; the server
        auto-pauses earlier on goals, red cards and injuries). ``substitutions``
        rows use ``{out_player_id, in_player_id}``; the server validates them
        (at most three, no duplicates, players on the right side) and answers
        ``invalid_args`` otherwise. ``formation`` is optional; when omitted the
        stored formation is kept. ``pause_on_events=False`` lets the segment
        run the full requested minutes without stopping on events (used by the
        Match Day Play loop); it is omitted from the wire when true so older
        servers keep working. ``expected_minute`` is optional optimistic
        concurrency: when the server's clock differs it answers ``conflict``
        with ``details.minute``.
        """
        args: dict[str, Any] = {
            "world_id": world_id,
            "fixture_id": fixture_id,
            "token": self._require_token(),
        }
        subs = list(substitutions)
        if subs:
            args["substitutions"] = subs
        if mentality:
            args["mentality"] = mentality
        if formation:
            args["formation"] = formation
        if minutes is not None:
            args["minutes"] = int(minutes)
        if not pause_on_events:
            args["pause_on_events"] = False
        if expected_minute is not None:
            args["expected_minute"] = int(expected_minute)

        result = await self._call("match.resume", args)
        return parse_match_day_result(result)

    async def simulate_match(
        self, world_id: str, fixture_id: str
    ) -> MatchDayResult:
        """Finish a live fixture instantly (``match.simulate``, host only)."""
        result = await self._call(
            "match.simulate",
            {
                "world_id": world_id,
                "fixture_id": fixture_id,
                "token": self._require_token(),
            },
        )
        return parse_match_day_result(result)

    async def matchday(
        self,
        world_id: str,
        season_id: str,
    ) -> MatchdayResult:
        """Start or complete the shared world matchday (``world.matchday``).

        As the host lease owner, either the server starts the round's live
        fixtures (``status="matchday"`` with ``live_fixtures``) or simulates
        the whole round (``status="completed"`` with ``results`` and
        ``standings``). Requires the session token and the host lease.
        """
        result = await self._call(
            "world.matchday",
            {
                "world_id": world_id,
                "season_id": season_id,
                "token": self._require_token(),
            },
        )
        return parse_matchday_result(result)

    async def advance(
        self,
        world_id: str,
        season_id: str,
        rounds: int = 1,
    ) -> AdvanceResult:
        """Play ``rounds`` matchdays as the host lease owner.

        The server requires the session token *and* the host lease for
        ``world_id``. Returns the played results and the rebuilt standings.
        """
        result = await self._call(
            "world.advance",
            {
                "world_id": world_id,
                "season_id": season_id,
                "token": self._require_token(),
                "rounds": rounds,
            },
        )
        return parse_advance_result(result)

    async def offseason(
        self,
        world_id: str,
        season_id: str,
    ) -> OffseasonResult:
        """Close a finished season and prepare the next one as host.

        The server requires the session token *and* a live host lease for
        ``world_id``. It expires/renews contracts, develops players, promotes
        youth, applies prize money and creates the next season with fixtures.
        """
        result = await self._call(
            "world.offseason",
            {
                "world_id": world_id,
                "season_id": season_id,
                "token": self._require_token(),
            },
        )
        return _offseason_result(result)

    async def train(self, world_id: str, season_id: str) -> TrainingResult:
        """Run one weekly development cycle as the host lease owner.

        The server requires the session token *and* a live host lease for
        ``world_id``. It trains every active contract once per played round
        (``week``) and answers ``invalid_args`` when no round was played yet
        and ``conflict`` (with ``details.week``) when that week already ran.
        """
        result = await self._call(
            "world.train",
            {
                "world_id": world_id,
                "season_id": season_id,
                "token": self._require_token(),
            },
        )
        return _training_result(result)

    # ── market ─────────────────────────────────────────────────────────

    async def sign_transfer(
        self,
        world_id: str,
        player_id: str,
        to_club_id: str,
        fee_cents: int,
        wage_cents: int,
        years: int,
        *,
        from_club_id: str | None = None,
        season_id: str | None = None,
    ) -> SignResult:
        """Sign ``player_id`` for ``to_club_id`` as the seat owner or host.

        ``from_club_id`` is ``None`` for a free agent. The server requires a
        live token plus the human seat of ``to_club_id`` or the world host
        lease, and it enforces budget and squad limits.
        """
        args: dict[str, Any] = {
            "world_id": world_id,
            "player_id": player_id,
            "from_club_id": from_club_id,
            "to_club_id": to_club_id,
            "fee_cents": int(fee_cents),
            "wage_cents": int(wage_cents),
            "years": int(years),
            "token": self._require_token(),
        }
        if season_id:
            args["season_id"] = season_id

        return _sign_result(await self._call("transfers.sign", args))

    async def renew_contract(
        self,
        world_id: str,
        club_id: str,
        player_id: str,
        wage_cents: int,
        years: int,
    ) -> ContractRenewalResult:
        """Renew ``player_id``'s contract at ``club_id`` as seat owner or host.

        The server requires a live token plus the human seat of ``club_id`` or
        the world host lease. ``wage_cents`` must be positive, ``years`` in
        ``1..5``, and the new wage must fit the club's wage budget.
        """
        args: dict[str, Any] = {
            "world_id": world_id,
            "club_id": club_id,
            "player_id": player_id,
            "wage_cents": int(wage_cents),
            "years": int(years),
            "token": self._require_token(),
        }
        return _contract_renewal_result(
            await self._call("contracts.renew", args)
        )

    async def release_contract(
        self,
        world_id: str,
        club_id: str,
        player_id: str,
    ) -> ContractReleaseResult:
        """Release ``player_id`` from ``club_id`` as seat owner or host.

        The server requires a live token plus the human seat of ``club_id`` or
        the world host lease, and it refuses to drop the squad below the
        minimum size (``squad_limit``).
        """
        args: dict[str, Any] = {
            "world_id": world_id,
            "club_id": club_id,
            "player_id": player_id,
            "token": self._require_token(),
        }
        return _contract_release_result(
            await self._call("contracts.release", args)
        )

    async def ai_market(
        self,
        world_id: str,
        season_id: str | None = None,
        max_moves: int = 3,
    ) -> AIMarketResult:
        """Let the AI-controlled clubs sign players as the host lease owner.

        The server requires the session token *and* a live host lease for
        ``world_id``. ``season_id`` is optional and defaults to the newest
        season server-side. ``max_moves`` is capped at ``1..50``.
        """
        args: dict[str, Any] = {
            "world_id": world_id,
            "token": self._require_token(),
            "max_moves": int(max_moves),
        }
        if season_id:
            args["season_id"] = season_id

        return _ai_market_result(await self._call("world.ai_market", args))

    async def ai_contracts(
        self,
        world_id: str,
        season_id: str | None = None,
        max_moves: int | None = None,
    ) -> AIContractsResult:
        """Let the AI-controlled clubs renew and release contracts as host.

        The server requires the session token *and* a live host lease for
        ``world_id``. ``season_id`` is optional and defaults to the newest
        season server-side. ``max_moves`` defaults to ``5`` server-side and is
        capped at ``1..50`` (renewals and releases share the limit).
        """
        args: dict[str, Any] = {
            "world_id": world_id,
            "token": self._require_token(),
        }
        if season_id:
            args["season_id"] = season_id
        if max_moves is not None:
            args["max_moves"] = int(max_moves)

        return _ai_contracts_result(
            await self._call("world.ai_contracts", args)
        )

    # ── tactics ────────────────────────────────────────────────────────

    async def tactics_get(self, world_id: str, club_id: str) -> Tactics:
        """Read a club's stored tactics (``tactics.get``).

        Read-only and token-free. When the club has never saved a lineup the
        server answers the default ``4-4-2`` formation with an empty lineup.
        """
        result = await self._call(
            "tactics.get",
            {"world_id": world_id, "club_id": club_id},
        )
        return parse_tactics(result)

    async def tactics_set(
        self,
        world_id: str,
        club_id: str,
        formation: str,
        player_ids: list[str],
    ) -> Tactics:
        """Store a club's starting XI (``tactics.set``).

        The server requires a live token plus the human seat of ``club_id`` or
        the world host lease, exactly 11 distinct player ids and a supported
        formation.
        """
        args: dict[str, Any] = {
            "world_id": world_id,
            "club_id": club_id,
            "formation": formation,
            "player_ids": list(player_ids),
            "token": self._require_token(),
        }
        return parse_tactics(await self._call("tactics.set", args))

    # ── invites ────────────────────────────────────────────────────────

    async def create_invite(
        self,
        world_id: str,
        *,
        role: str | None = None,
        max_uses: int | None = None,
        ttl_seconds: int | None = None,
    ) -> Invite:
        """Create an invite; the returned ``code`` is shown only once."""
        args: dict[str, Any] = {
            "world_id": world_id,
            "token": self._require_token(),
        }
        if role is not None:
            args["role"] = role
        if max_uses is not None:
            args["max_uses"] = max_uses
        if ttl_seconds is not None:
            args["ttl_seconds"] = ttl_seconds

        result = await self._call("session.invite", args)
        invite = result.get("invite")
        return Invite(
            code=_text(result, "code"),
            invite=invite if isinstance(invite, dict) else {},
        )

    async def join_invite(
        self,
        invite_code: str,
        display_name: str | None = None,
        password: str | None = None,
    ) -> JoinInviteResult:
        """Join a world with an invite code (``session.join``).

        Works logged out (``display_name`` + ``password`` create an account and
        the returned token is stored in memory) and logged in (the existing
        token is sent and the session is added to the world). Raises
        :class:`SessionError` for ``invite_expired``, ``invite_exhausted``,
        ``unauthorized``, ``conflict`` and ``invalid_args``.
        """
        was_authenticated = self._token is not None
        args: dict[str, Any] = {"invite_code": invite_code.strip()}
        if self._token is not None:
            args["token"] = self._token
        if display_name:
            args["display_name"] = display_name.strip()
        if password is not None:
            args["password"] = password

        result = await self._call("session.join", args)

        token = _optional_text(result, "token")
        if token:
            self._token = token
        elif not was_authenticated and self._token is None:
            raise SessionError(
                "unauthorized",
                "server did not return a session token for the invite",
            )

        session_id = _optional_text(result, "session_id")
        if session_id:
            self._session_id = session_id

        account = result.get("account")
        account_row = account if isinstance(account, dict) else {}
        display = _optional_text(account_row, "display_name")
        if display:
            self._display_name = display
        account_id = _optional_text(account_row, "id")
        if account_id:
            self._account_id = account_id

        world_row = result.get("world")
        if isinstance(world_row, dict):
            world = JoinedWorld(
                id=_text(world_row, "id"),
                name=_text(world_row, "name"),
                status=_text(world_row, "status"),
            )
        elif isinstance(world_row, str):
            world = JoinedWorld(id=world_row)
        else:
            world = JoinedWorld()

        invite = result.get("invite")
        return JoinInviteResult(
            session_id=session_id,
            expires_at=_text(result, "expires_at"),
            account=Account(
                id=_text(account_row, "id"),
                display_name=display,
            ),
            world=world,
            role=_text(result, "role"),
            invite=invite if isinstance(invite, dict) else {},
            token=token,
        )

    # ── lifecycle ──────────────────────────────────────────────────────

    async def close(self) -> None:
        """Clear the token and stop the child process."""
        self.clear_session()
        transport = self._transport
        self._transport = None
        if transport is not None:
            await transport.close()


__all__ = [
    "AIContractsResult",
    "AIMarketMove",
    "AIMarketResult",
    "Account",
    "AdvanceResult",
    "AuthSession",
    "ClubBudget",
    "Contract",
    "ContractChange",
    "ContractRelease",
    "ContractReleaseResult",
    "ContractRenewal",
    "ContractRenewalResult",
    "CreateWorldResult",
    "Invite",
    "JoinInviteResult",
    "JoinedWorld",
    "Lease",
    "MatchDayResult",
    "MatchDayState",
    "MatchReport",
    "MatchdayResult",
    "NextSeason",
    "OffseasonResult",
    "PlayerImprovement",
    "Seat",
    "SessionClient",
    "SessionError",
    "SignResult",
    "SignedTransfer",
    "Tactics",
    "TacticsPlayer",
    "TrainingChange",
    "TrainingResult",
    "YouthPlayer",
]
