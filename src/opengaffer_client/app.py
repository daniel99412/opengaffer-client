"""Main application and tab layout."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.widgets import Footer, Header, Static, TabbedContent, TabPane

from .demo_data import WORLD, Club, World
from .protocol import request
from .transport import StdioTransport, TransportError, server_command
from .widgets.bracket_view import BracketView
from .widgets.content_panel import ContentPanel
from .widgets.squad_table import SquadTable
from .widgets.standings_table import StandingsTable
from .widgets.status_bar import StatusBar
from .widgets.transfer_table import TransferTable

TAB_ORDER: tuple[tuple[str, str], ...] = (
    ("world", "World"),
    ("squad", "Squad"),
    ("tactics", "Tactics"),
    ("table", "Table"),
    ("transfers", "Transfers"),
    ("inbox", "Inbox"),
)

FORMATION = "4-3-3"
ROLES = (
    ("GK", "GK", "Sweeper keeper"),
    ("RB", "DF", "Wing-back"),
    ("CB", "DF", "Ball-playing defender"),
    ("CB", "DF", "Stopper"),
    ("LB", "DF", "Wing-back"),
    ("DM", "MF", "Anchor"),
    ("CM", "MF", "Box-to-box"),
    ("CM", "MF", "Advanced playmaker"),
    ("RW", "FW", "Inside forward"),
    ("ST", "FW", "Poacher"),
    ("LW", "FW", "Inverted winger"),
)


def _season_summary(world: World) -> str:
    lines = [
        f"{world.matchweeks} matchdays · {world.match_count} matches",
        "",
        f"{'Champion':<12}{world.champion}",
        f"{'League #1':<12}{world.regular_season_leader}",
        "",
        f"Clubs {len(world.clubs)} · Players {world.player_count}",
        f"Goals {world.total_goals} · "
        f"{world.total_goals / world.match_count:.1f} per match",
        "",
        "Top scorers",
    ]
    for rank, scorer in enumerate(world.top_scorers[:6], start=1):
        lines.append(
            f"  {rank}. {scorer.player} ({scorer.club_short})  {scorer.goals}"
        )
    return "\n".join(lines)


def _tactics_body(club: Club) -> str:
    by_position: dict[str, list] = {}
    for player in club.players:
        by_position.setdefault(player.position, []).append(player)

    picks = []
    for slot, group, role in ROLES:
        players = by_position[group]
        index = sum(1 for pick in picks if pick[1] == group)
        player = players[min(index, len(players) - 1)]
        picks.append((slot, group, role, player))

    lines = [
        f"Formation {FORMATION} · Balanced",
        "Mentality Positive · Pressing High · Tempo Quick",
        "",
        "XI",
    ]
    for slot, _group, role, player in picks:
        lines.append(f"{slot:<3} {role:<24} {player.name}")
    lines.extend(
        [
            "Instructions",
            "  Build from the back, overlap right, counter-press; near-post corners.",
        ]
    )
    return "\n".join(lines)


def _inbox_body(world: World) -> str:
    return "\n\n".join(
        f"[{message.category}] {message.subject}\n  {message.body}"
        for message in world.inbox
    )


def _squad_heading(club: Club) -> str:
    return f"Squad · {club.name} · {club.stadium}"


def _transfers_heading(world: World) -> str:
    return f"Transfer market · {len(world.transfers)} deals · window open"


class OpenGafferApp(App[None]):
    """TUI shell: header, six tabs, status bar and footer."""

    CSS_PATH = "styles.tcss"
    TITLE = "OpenGaffer"
    SUB_TITLE = "Client"
    BINDINGS = [
        ("q", "quit", "Quit"),
        ("p", "ping", "Ping server"),
    ]

    def __init__(
        self,
        server_cmd: str | None = None,
        *,
        auto_connect: bool = True,
    ) -> None:
        super().__init__()
        self._server_cmd = server_cmd
        self._auto_connect = auto_connect

    def compose(self) -> ComposeResult:
        squad_club = WORLD.club(WORLD.champion)

        yield Header()
        with TabbedContent(initial=TAB_ORDER[0][0], id="tabs"):
            with TabPane("World", id="world"):
                with Horizontal(id="world-layout"):
                    with Vertical(id="world-summary-column"):
                        yield ContentPanel(
                            title=f"Season {WORLD.season}",
                            body=_season_summary(WORLD),
                            id="world-summary",
                        )
                        yield Static(
                            "Server: disconnected  ·  protocol v0",
                            id="world-note",
                            classes="world-note",
                        )
                    yield BracketView(
                        WORLD.bracket,
                        season=WORLD.season,
                        id="liguilla",
                    )
            with TabPane("Squad", id="squad"):
                yield Static(_squad_heading(squad_club), classes="section-heading")
                yield SquadTable(squad_club, id="squad-table")
            with TabPane("Tactics", id="tactics"):
                yield ContentPanel(
                    title=f"Tactics · {squad_club.name}",
                    body=_tactics_body(squad_club),
                    id="tactics-panel",
                )
            with TabPane("Table", id="table"):
                yield Static(
                    "League table · regular season",
                    classes="section-heading",
                )
                yield StandingsTable(WORLD.standings, id="standings-table")
            with TabPane("Transfers", id="transfers"):
                yield Static(_transfers_heading(WORLD), classes="section-heading")
                yield TransferTable(WORLD.transfers, id="transfer-table")
            with TabPane("Inbox", id="inbox"):
                yield ContentPanel(
                    title="Inbox",
                    body=_inbox_body(WORLD),
                    id="inbox-panel",
                )
        yield StatusBar(
            "Server: disconnected  ·  protocol v0",
            id="status",
        )
        yield Footer()

    def on_mount(self) -> None:
        if self._auto_connect:
            self.action_ping()

    def action_ping(self) -> None:
        self.run_worker(self._ping_server(), name="ping", exclusive=True)

    async def _ping_server(self) -> None:
        status = self.query_one(StatusBar)
        status.set_status("Server: checking…")
        self._set_world("Server: checking…")

        transport = StdioTransport(command=server_command(self._server_cmd))
        try:
            await transport.start()
            response = await transport.send(request("system.ping"))
        except (OSError, TransportError) as exc:
            status.set_status(f"Server: disconnected  ·  {exc}")
            self._set_world("Could not reach the server.")
            return
        finally:
            await transport.close()

        body = response.get("body", {})
        if body.get("ok") is True:
            status.set_status("Server: connected  ·  protocol v0")
            self._set_world("Server: connected  ·  pong received")
        else:
            error = body.get("error", {})
            code = error.get("code", "unknown")
            message = error.get("message", "unknown error")
            status.set_status(f"Server: error  ·  {code}")
            self._set_world(f"Server error: {message}")

    def _set_world(self, note: str) -> None:
        """Update the World tab's connection note without touching its data."""
        try:
            self.query_one("#world-note", Static).update(note)
        except NoMatches:
            pass


if __name__ == "__main__":
    OpenGafferApp().run()
