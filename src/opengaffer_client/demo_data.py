"""Deterministic, offline demo data for the OpenGaffer TUI.

The real game is server-authoritative, but the client needs something
believable to render while the protocol grows. Everything in this module is
generated locally from a fixed seed, so every run shows the same world and no
network access is involved.

The season is a single round-robin (18 clubs, 17 matchdays) followed by an
eight-team Liguilla (quarter-finals, semi-finals and final over two legs).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Final

SEED: Final = 20261210
SEASON: Final = "2026-27"
LIGUILLA_SIZE: Final = 8

CLUB_SPECS: Final[tuple[tuple[str, str, str, str], ...]] = (
    ("Atlético Cañón", "ACN", "Saltillo", "Estadio El Cañón"),
    ("Deportivo Nopal", "NOP", "Puebla", "Estadio del Nopal"),
    ("Real Volcán", "VOL", "Colima", "Estadio Fuego Nuevo"),
    ("Club Marea", "MAR", "Veracruz", "Estadio La Marea"),
    ("Jaguares del Sur", "JAG", "Tuxtla", "Estadio Selva"),
    ("Mineros de Plata", "MIN", "Zacatecas", "Estadio La Plata"),
    ("Tuzos del Valle", "TUZ", "Pachuca", "Estadio del Valle"),
    ("Águilas del Bajío", "AGU", "León", "Estadio Bajío"),
    ("Cañeros del Golfo", "CAN", "Tampico", "Estadio del Golfo"),
    ("Correcaminos del Norte", "COR", "Ciudad Victoria", "Estadio Norte"),
    ("Leones de Occidente", "LEO", "Guadalajara", "Estadio Occidente"),
    ("Piratas del Pacífico", "PIR", "Mazatlán", "Estadio Pacífico"),
    ("Rayos de Sonora", "RAY", "Hermosillo", "Estadio Sonora"),
    ("Serpientes del Desierto", "SER", "Torreón", "Estadio Dunas"),
    ("Toros de la Frontera", "TOR", "Tijuana", "Estadio Frontera"),
    ("Venados del Mayab", "VEN", "Mérida", "Estadio Mayab"),
    ("Zorros del Altiplano", "ZOR", "Querétaro", "Estadio Altiplano"),
    ("Búhos de la Capital", "BUH", "Ciudad de México", "Estadio Nocturno"),
)

FIRST_NAMES: Final[tuple[str, ...]] = (
    "Alejandro", "Andrés", "Ángel", "Brayan", "Bruno", "Carlos", "César",
    "Cristian", "Damián", "Daniel", "Diego", "Edgar", "Eduardo", "Emiliano",
    "Erick", "Esteban", "Fernando", "Francisco", "Gabriel", "Gael", "Gerardo",
    "Gustavo", "Héctor", "Hugo", "Iker", "Isaac", "Iván", "Javier", "Jesús",
    "Joaquín", "Jorge", "José", "Juan", "Julián", "Kevin", "Leonardo", "Luis",
    "Marco", "Mario", "Mateo", "Mauricio", "Miguel", "Néstor", "Óscar", "Pablo",
    "Pedro", "Rafael", "Raúl", "Ricardo", "Roberto", "Rodrigo", "Rubén",
    "Salvador", "Samuel", "Santiago", "Saúl", "Sergio", "Tomás", "Ulises",
    "Víctor", "Xavier", "Yael", "Zacarías",
)

LAST_NAMES: Final[tuple[str, ...]] = (
    "Aguilar", "Alvarado", "Álvarez", "Arroyo", "Bautista", "Beltrán",
    "Bermúdez", "Cabrera", "Calderón", "Camacho", "Cárdenas", "Carrillo",
    "Castañeda", "Castillo", "Cervantes", "Contreras", "Cortés", "Cruz",
    "Delgado", "Domínguez", "Durán", "Escobar", "Espinoza", "Estrada",
    "Figueroa", "Flores", "Fuentes", "Gálvez", "García", "Garza", "Gómez",
    "González", "Gutiérrez", "Hernández", "Herrera", "Hidalgo", "Ibarra",
    "Jiménez", "Juárez", "Lara", "León", "López", "Lozano", "Luna",
    "Maldonado", "Marín", "Márquez", "Martínez", "Medina", "Mejía", "Mendoza",
    "Molina", "Monroy", "Montes", "Morales", "Moreno", "Muñoz", "Navarro",
    "Núñez", "Ochoa", "Olvera", "Ortega", "Ortiz", "Palacios", "Paredes",
    "Pérez", "Pineda", "Quintero", "Ramírez", "Ramos", "Rangel", "Reyes",
    "Ríos", "Rivera", "Robles", "Rodríguez", "Rojas", "Romero", "Rosales",
    "Ruiz", "Salas", "Salazar", "Sánchez", "Sandoval", "Santos", "Serrano",
    "Sierra", "Silva", "Solís", "Sosa", "Soto", "Suárez", "Tapia", "Torres",
    "Trejo", "Valdez", "Valencia", "Vargas", "Vásquez", "Vega", "Velasco",
    "Vera", "Villa", "Villanueva", "Zamora", "Zavala",
)

POSITION_PLAN: Final[tuple[str, ...]] = (
    ("GK",) * 3 + ("DF",) * 7 + ("MF",) * 6 + ("FW",) * 4
)
ABILITY_RANGES: Final[dict[str, tuple[int, int]]] = {
    "GK": (52, 90),
    "DF": (48, 88),
    "MF": (52, 92),
    "FW": (55, 94),
}
SCORER_WEIGHTS: Final[dict[str, float]] = {
    "GK": 0.05,
    "DF": 1.0,
    "MF": 3.0,
    "FW": 6.0,
}


@dataclass(frozen=True)
class Player:
    name: str
    position: str
    age: int
    ability: int
    wage: int
    contract_until: int


@dataclass(frozen=True)
class Club:
    name: str
    short: str
    city: str
    stadium: str
    players: tuple[Player, ...]


@dataclass(frozen=True)
class Standing:
    position: int
    club: str
    played: int
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int
    points: int

    @property
    def goal_difference(self) -> int:
        return self.goals_for - self.goals_against


@dataclass(frozen=True)
class Scorer:
    player: str
    club: str
    club_short: str
    goals: int


@dataclass(frozen=True)
class Transfer:
    player: str
    from_club: str
    to_club: str
    fee: float


@dataclass(frozen=True)
class Tie:
    home: str
    away: str
    home_legs: tuple[int, int]
    away_legs: tuple[int, int]
    winner: str
    penalties: bool = False

    @property
    def home_total(self) -> int:
        return sum(self.home_legs)

    @property
    def away_total(self) -> int:
        return sum(self.away_legs)


@dataclass(frozen=True)
class Bracket:
    quarterfinals: tuple[Tie, ...]
    semifinals: tuple[Tie, ...]
    final: Tie
    champion: str


@dataclass(frozen=True)
class Message:
    category: str
    subject: str
    body: str


@dataclass(frozen=True)
class World:
    season: str
    clubs: tuple[Club, ...]
    standings: tuple[Standing, ...]
    top_scorers: tuple[Scorer, ...]
    transfers: tuple[Transfer, ...]
    bracket: Bracket
    inbox: tuple[Message, ...]
    matchweeks: int
    total_goals: int

    @property
    def champion(self) -> str:
        return self.bracket.champion

    @property
    def regular_season_leader(self) -> str:
        return self.standings[0].club

    @property
    def player_count(self) -> int:
        return sum(len(club.players) for club in self.clubs)

    @property
    def match_count(self) -> int:
        return len(self.clubs) * (len(self.clubs) - 1) // 2

    def club(self, name: str) -> Club:
        for club in self.clubs:
            if club.name == name:
                return club
        raise KeyError(name)


def _make_players(rng: random.Random, used_names: set[str]) -> tuple[Player, ...]:
    players: list[Player] = []
    for position in POSITION_PLAN:
        while True:
            name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            if name not in used_names:
                used_names.add(name)
                break

        low, high = ABILITY_RANGES[position]
        ability = rng.randint(low, high)
        age = rng.randint(18, 36)
        wage = max(5, (ability - 50) // 3 + rng.randint(3, 12))
        contract_until = 2027 + rng.randint(0, 4)
        players.append(
            Player(
                name=name,
                position=position,
                age=age,
                ability=ability,
                wage=wage,
                contract_until=contract_until,
            )
        )
    return tuple(players)


def _club_strength(club: Club) -> float:
    best = sorted((player.ability for player in club.players), reverse=True)[:11]
    return sum(best) / len(best)


def _poisson(mean: float, rng: random.Random) -> int:
    """Draw a small Poisson sample without external dependencies."""
    limit = math.exp(-mean)
    count = 0
    product = 1.0
    while True:
        count += 1
        product *= rng.random()
        if product <= limit:
            return count - 1


def _score_goals(
    attack: float,
    defence: float,
    rng: random.Random,
    *,
    home: bool = False,
) -> int:
    mean = 1.10 + (attack - defence) / 20.0 + (0.30 if home else 0.0)
    return min(7, _poisson(max(0.15, mean), rng))


def _pick_scorer(players: tuple[Player, ...], rng: random.Random) -> int:
    weights = [
        SCORER_WEIGHTS[player.position] * (player.ability / 70.0) ** 2
        for player in players
    ]
    return rng.choices(range(len(players)), weights=weights, k=1)[0]


def _simulate_league(
    clubs: tuple[Club, ...],
    rng: random.Random,
) -> tuple[tuple[Standing, ...], dict[tuple[int, int], int], int]:
    count = len(clubs)
    strengths = [_club_strength(club) for club in clubs]
    stats = [
        {"won": 0, "drawn": 0, "lost": 0, "goals_for": 0, "goals_against": 0}
        for _ in range(count)
    ]
    goals_by_player: dict[tuple[int, int], int] = {}
    total_goals = 0

    for first in range(count):
        for second in range(first + 1, count):
            if (first + second) % 2 == 0:
                home, away = first, second
            else:
                home, away = second, first

            home_goals = _score_goals(
                strengths[home], strengths[away], rng, home=True
            )
            away_goals = _score_goals(strengths[away], strengths[home], rng)

            stats[home]["goals_for"] += home_goals
            stats[home]["goals_against"] += away_goals
            stats[away]["goals_for"] += away_goals
            stats[away]["goals_against"] += home_goals
            total_goals += home_goals + away_goals

            if home_goals > away_goals:
                stats[home]["won"] += 1
                stats[away]["lost"] += 1
            elif home_goals < away_goals:
                stats[away]["won"] += 1
                stats[home]["lost"] += 1
            else:
                stats[home]["drawn"] += 1
                stats[away]["drawn"] += 1

            for club_index, scored in ((home, home_goals), (away, away_goals)):
                for _ in range(scored):
                    player_index = _pick_scorer(clubs[club_index].players, rng)
                    key = (club_index, player_index)
                    goals_by_player[key] = goals_by_player.get(key, 0) + 1

    rows = []
    for index, club in enumerate(clubs):
        record = stats[index]
        rows.append(
            {
                "club": club.name,
                "won": record["won"],
                "drawn": record["drawn"],
                "lost": record["lost"],
                "goals_for": record["goals_for"],
                "goals_against": record["goals_against"],
                "points": record["won"] * 3 + record["drawn"],
            }
        )

    rows.sort(
        key=lambda row: (
            -row["points"],
            -(row["goals_for"] - row["goals_against"]),
            -row["goals_for"],
            row["club"],
        )
    )

    standings = tuple(
        Standing(
            position=position,
            club=row["club"],
            played=row["won"] + row["drawn"] + row["lost"],
            won=row["won"],
            drawn=row["drawn"],
            lost=row["lost"],
            goals_for=row["goals_for"],
            goals_against=row["goals_against"],
            points=row["points"],
        )
        for position, row in enumerate(rows, start=1)
    )
    return standings, goals_by_player, total_goals


def _play_tie(
    home: str,
    away: str,
    strengths: dict[str, float],
    rng: random.Random,
) -> Tie:
    home_strength = strengths[home]
    away_strength = strengths[away]

    first_home = _score_goals(home_strength, away_strength, rng, home=True)
    first_away = _score_goals(away_strength, home_strength, rng)
    second_away = _score_goals(away_strength, home_strength, rng, home=True)
    second_home = _score_goals(home_strength, away_strength, rng)

    home_total = first_home + second_home
    away_total = first_away + second_away
    penalties = False

    if home_total == away_total:
        penalties = True
        home_chance = home_strength / (home_strength + away_strength)
        winner = home if rng.random() < home_chance else away
    else:
        winner = home if home_total > away_total else away

    return Tie(
        home=home,
        away=away,
        home_legs=(first_home, second_home),
        away_legs=(first_away, second_away),
        winner=winner,
        penalties=penalties,
    )


def _build_bracket(
    clubs: tuple[Club, ...],
    standings: tuple[Standing, ...],
    rng: random.Random,
) -> Bracket:
    strengths = {club.name: _club_strength(club) for club in clubs}
    seeds = [row.club for row in standings[:LIGUILLA_SIZE]]

    pairings = ((0, 7), (3, 4), (1, 6), (2, 5))
    quarterfinals = tuple(
        _play_tie(seeds[high], seeds[low], strengths, rng)
        for high, low in pairings
    )

    semifinals = (
        _play_tie(
            quarterfinals[0].winner,
            quarterfinals[1].winner,
            strengths,
            rng,
        ),
        _play_tie(
            quarterfinals[2].winner,
            quarterfinals[3].winner,
            strengths,
            rng,
        ),
    )
    final = _play_tie(semifinals[0].winner, semifinals[1].winner, strengths, rng)
    return Bracket(
        quarterfinals=quarterfinals,
        semifinals=semifinals,
        final=final,
        champion=final.winner,
    )


def _build_transfers(
    clubs: tuple[Club, ...],
    rng: random.Random,
) -> tuple[Transfer, ...]:
    candidates = [
        (club_index, player)
        for club_index, club in enumerate(clubs)
        for player in club.players
        if player.position != "GK"
    ]
    rng.shuffle(candidates)

    transfers: list[Transfer] = []
    for club_index, player in candidates[:16]:
        destination = rng.choice(
            [index for index in range(len(clubs)) if index != club_index]
        )
        fee = round(
            max(
                0.5,
                (player.ability - 55) * 0.45
                + (30 - min(player.age, 30)) * 0.20
                + rng.random() * 3.0,
            ),
            1,
        )
        transfers.append(
            Transfer(
                player=player.name,
                from_club=clubs[club_index].name,
                to_club=clubs[destination].name,
                fee=fee,
            )
        )

    transfers.sort(key=lambda transfer: (-transfer.fee, transfer.player))
    return tuple(transfers)


def _build_inbox(
    clubs: tuple[Club, ...],
    bracket: Bracket,
    transfers: tuple[Transfer, ...],
) -> tuple[Message, ...]:
    messages = [
        Message(
            "BOARD",
            "Season objectives",
            "Finish in the top four and reach the Liguilla semi-finals.",
        ),
        Message(
            "SCOUT",
            "Shortlist updated",
            f"{len(transfers)} deals are on the table; the board approved the budget.",
        ),
    ]

    for transfer in transfers[:5]:
        messages.append(
            Message(
                "TRANSFER",
                f"{transfer.player} moves to {transfer.to_club}",
                f"{transfer.from_club} → {transfer.to_club} for "
                f"€{transfer.fee:.1f}M.",
            )
        )

    final = bracket.final
    messages.append(
        Message(
            "LIGUILLA",
            f"{bracket.champion} lift the trophy",
            f"{final.home} {final.home_total}–{final.away_total} "
            f"{final.away} in the final.",
        )
    )
    messages.append(
        Message(
            "PHYSIO",
            f"{clubs[3].players[5].name} out for two weeks",
            "Minor hamstring strain picked up in training.",
        )
    )
    messages.append(
        Message(
            "NEWS",
            "Preseason dates confirmed",
            "The squad reports back in three weeks for medicals and fitness tests.",
        )
    )
    return tuple(messages)


def build_world() -> World:
    """Build the deterministic demo world from :data:`SEED`."""
    rng = random.Random(SEED)
    used_names: set[str] = set()
    clubs = tuple(
        Club(
            name=name,
            short=short,
            city=city,
            stadium=stadium,
            players=_make_players(rng, used_names),
        )
        for name, short, city, stadium in CLUB_SPECS
    )

    standings, goals_by_player, total_goals = _simulate_league(clubs, rng)

    scorers = [
        Scorer(
            player=clubs[club_index].players[player_index].name,
            club=clubs[club_index].name,
            club_short=clubs[club_index].short,
            goals=goals,
        )
        for (club_index, player_index), goals in goals_by_player.items()
    ]
    scorers.sort(key=lambda scorer: (-scorer.goals, scorer.player))

    bracket = _build_bracket(clubs, standings, rng)
    transfers = _build_transfers(clubs, rng)
    inbox = _build_inbox(clubs, bracket, transfers)

    return World(
        season=SEASON,
        clubs=clubs,
        standings=standings,
        top_scorers=tuple(scorers[:10]),
        transfers=transfers,
        bracket=bracket,
        inbox=inbox,
        matchweeks=len(clubs) - 1,
        total_goals=total_goals,
    )


WORLD: Final[World] = build_world()

__all__ = [
    "ABILITY_RANGES",
    "Bracket",
    "CLUB_SPECS",
    "Club",
    "LIGUILLA_SIZE",
    "Message",
    "POSITION_PLAN",
    "Player",
    "SEASON",
    "SEED",
    "Scorer",
    "Standing",
    "Tie",
    "Transfer",
    "WORLD",
    "World",
    "build_world",
]
