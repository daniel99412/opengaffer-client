"""Season history for the History tab.

The server has no dedicated history method, so this module composes one from
the existing read-only calls: ``season.list`` for every season of a world and
``season.summary`` for its champion, match count and goal total. Everything is
best-effort: a season whose summary answers ``not_found`` (deleted) or fails
generically still keeps its row, but is marked unavailable instead of taking
down the rest of the tab.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .data_source import (
    DataSource,
    DataSourceError,
    NotFoundError,
    SeasonAwards,
    SeasonInfo,
    SeasonSummary,
)

FINISHED_STATUSES = frozenset({"finished", "complete", "completed", "final"})
UNKNOWN_CHAMPION = "—"
IN_PROGRESS = "in progress"
IN_PROGRESS_CHAMPION = "In progress"


@dataclass(frozen=True)
class SeasonHistory:
    """One season row: list metadata plus its ``season.summary`` payload."""

    season_id: str
    name: str
    status: str = ""
    finished: bool = False
    champion: str = ""
    champion_id: str = ""
    matches_played: int = 0
    goals: int = 0
    is_current: bool = False
    error: str = ""
    awards: SeasonAwards = field(default_factory=SeasonAwards)

    @property
    def status_label(self) -> str:
        return "finished" if self.finished else IN_PROGRESS

    @property
    def champion_label(self) -> str:
        if not self.finished:
            return IN_PROGRESS_CHAMPION
        return self.champion or UNKNOWN_CHAMPION

    @property
    def matches_label(self) -> str:
        return UNKNOWN_CHAMPION if self.error else str(self.matches_played)

    @property
    def goals_label(self) -> str:
        return UNKNOWN_CHAMPION if self.error else str(self.goals)


@dataclass(frozen=True)
class TitleCount:
    """A club's championship total across the finished seasons."""

    club: str
    titles: int


@dataclass(frozen=True)
class History:
    """The composed palmarés for one world."""

    world_id: str = ""
    seasons: tuple[SeasonHistory, ...] = ()
    titles: tuple[TitleCount, ...] = ()

    @property
    def is_empty(self) -> bool:
        return not self.seasons

    @property
    def finished_count(self) -> int:
        return sum(1 for season in self.seasons if season.finished)

    @property
    def failed_count(self) -> int:
        return sum(1 for season in self.seasons if season.error)


def _newest_first(seasons: list[SeasonInfo]) -> list[SeasonInfo]:
    """Order seasons newest first.

    ``season.list`` does not pin an order. The backend currently returns
    oldest first, but sorting by ``starts_on`` (falling back to ``ends_on`` and
    ``name``) keeps the view correct for either ordering when dates exist.
    """
    if any(season.starts_on for season in seasons):
        return sorted(
            seasons,
            key=lambda season: (
                season.starts_on or season.ends_on or season.name or "",
            ),
            reverse=True,
        )
    return list(reversed(seasons))


def _status_is_finished(status: str) -> bool:
    return (status or "").strip().lower() in FINISHED_STATUSES


def _summary_champion(summary: SeasonSummary) -> tuple[str, str]:
    """Read a champion name/id from either ``{name,id}`` or a standings row."""
    champion: Any = summary.champion
    if not isinstance(champion, dict):
        return "", ""
    name = champion.get("name") or champion.get("club_name")
    club_id = champion.get("id") or champion.get("club_id")
    return (
        str(name) if name else "",
        str(club_id) if club_id else "",
    )


def _error_code(exc: DataSourceError) -> str:
    if isinstance(exc, NotFoundError):
        return "not_found"
    return exc.code or "error"


async def load_history(
    source: DataSource,
    world_id: str,
    *,
    current_season_id: str | None = None,
) -> History:
    """Compose a world's palmarés from ``season.list`` + ``season.summary``.

    Raises :class:`DataSourceError` only when ``season.list`` itself fails; a
    per-season summary failure is recorded on that row so the caller can keep
    rendering the rest of the table.
    """
    seasons = await source.seasons(world_id)
    rows: list[SeasonHistory] = []
    title_counts: dict[str, int] = {}

    for season in _newest_first(seasons):
        summary: SeasonSummary | None = None
        error = ""
        try:
            summary = await source.summary(world_id, season.id)
        except DataSourceError as exc:
            error = _error_code(exc)

        champion, champion_id = (
            _summary_champion(summary) if summary is not None else ("", "")
        )
        if error:
            champion = champion_id = ""

        status_finished = _status_is_finished(season.status)
        finished = (
            status_finished
            if (season.status or "").strip()
            else bool(champion)
        )

        row = SeasonHistory(
            season_id=season.id,
            name=season.name or season.id,
            status=season.status,
            finished=finished,
            champion=champion,
            champion_id=champion_id,
            matches_played=summary.matches_played if summary else 0,
            goals=summary.goals if summary else 0,
            is_current=(
                current_season_id is not None
                and season.id == current_season_id
            ),
            error=error,
            awards=summary.awards if summary else SeasonAwards(),
        )
        rows.append(row)
        if row.finished and row.champion and not row.error:
            title_counts[row.champion] = title_counts.get(row.champion, 0) + 1

    titles = tuple(
        TitleCount(club=club, titles=count)
        for club, count in sorted(
            title_counts.items(), key=lambda item: (-item[1], item[0])
        )
    )
    return History(world_id=world_id, seasons=tuple(rows), titles=titles)


__all__ = [
    "History",
    "IN_PROGRESS",
    "IN_PROGRESS_CHAMPION",
    "SeasonHistory",
    "TitleCount",
    "UNKNOWN_CHAMPION",
    "load_history",
]
