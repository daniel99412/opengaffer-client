"""Live top-down pitch widget for Match Day.

Draws a terminal-friendly 2D pitch (border, halfway line, center circle,
penalty boxes and goals) with both teams as distinct glyphs/colors and the
ball highlighted. Coordinates come from the server's ``pitch`` payload:
``x`` 0..100 (100 is the home attack direction) and ``y`` 0..100 across the
pitch. Rendering is a pure grid builder so it can be unit-tested without a
mounted app; the widget adds smooth interpolation between ticks.
"""

from __future__ import annotations

import math

from rich.segment import Segment
from rich.style import Style
from textual.strip import Strip
from textual.timer import Timer
from textual.widget import Widget

from ..data_source import MatchPitch, PitchPlayer, PitchPoint

# Mowed-grass stripe backgrounds and readable foregrounds.
GRASS_LIGHT = Style(bgcolor="green", color="bright_white")
GRASS_DARK = Style(bgcolor="dark_green", color="bright_white")
LINE_STYLE = Style(color="bright_white", bgcolor="green", bold=True)
LINE_STYLE_DARK = Style(color="bright_white", bgcolor="dark_green", bold=True)
HOME_STYLE = Style(color="bright_cyan", bgcolor="green", bold=True)
HOME_STYLE_DARK = Style(color="bright_cyan", bgcolor="dark_green", bold=True)
AWAY_STYLE = Style(color="bright_red", bgcolor="green", bold=True)
AWAY_STYLE_DARK = Style(color="bright_red", bgcolor="dark_green", bold=True)
BALL_STYLE = Style(color="black", bgcolor="bright_yellow", bold=True)

ANIMATION_INTERVAL = 0.18
ANIMATION_STEP = 0.25

_ROLE_GLYPHS = {
    "gk": "G",
    "goalkeeper": "G",
    "def": "D",
    "defender": "D",
    "mid": "M",
    "midfielder": "M",
    "fwd": "F",
    "forward": "F",
}


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def player_glyph(player: PitchPlayer) -> str:
    """Uppercase role letter for home, lowercase for away."""
    role = (player.role or "").strip().lower()
    base = _ROLE_GLYPHS.get(role, "P")
    return base.lower() if player.team == "away" else base


def interpolate_pitch(
    start: MatchPitch | None, end: MatchPitch | None, t: float
) -> MatchPitch | None:
    """Linearly interpolate two pitch snapshots (matched by team+player id)."""
    if start is None:
        return end
    if end is None:
        return start
    progress = clamp(t, 0.0, 1.0)
    if progress >= 1.0:
        return end
    if progress <= 0.0:
        return start
    previous = {
        (player.team, player.player_id): player for player in start.players
    }
    players: list[PitchPlayer] = []
    for player in end.players:
        before = previous.get((player.team, player.player_id))
        if before is None:
            players.append(player)
            continue
        players.append(
            PitchPlayer(
                player_id=player.player_id,
                team=player.team,
                x=clamp(before.x + (player.x - before.x) * progress),
                y=clamp(before.y + (player.y - before.y) * progress),
                role=player.role,
            )
        )
    ball = PitchPoint(
        x=clamp(start.ball.x + (end.ball.x - start.ball.x) * progress),
        y=clamp(start.ball.y + (end.ball.y - start.ball.y) * progress),
    )
    return MatchPitch(
        minute=end.minute,
        ball=ball,
        possession=end.possession if progress >= 0.5 else start.possession,
        players=tuple(players),
    )


def _row_style(row: int) -> Style:
    return GRASS_LIGHT if row % 2 == 0 else GRASS_DARK


def _line_style(row: int) -> Style:
    return LINE_STYLE if row % 2 == 0 else LINE_STYLE_DARK


def _team_style(team: str, row: int) -> Style:
    if team == "away":
        return AWAY_STYLE if row % 2 == 0 else AWAY_STYLE_DARK
    return HOME_STYLE if row % 2 == 0 else HOME_STYLE_DARK


def pitch_grid(
    pitch: MatchPitch | None, width: int, height: int
) -> list[list[tuple[str, Style]]]:
    """Build a ``height`` x ``width`` grid of ``(char, Style)`` cells."""
    width = max(0, width)
    height = max(0, height)
    grid: list[list[tuple[str, Style]]] = [
        [(" ", _row_style(row)) for _ in range(width)]
        for row in range(height)
    ]
    if width <= 0 or height <= 0:
        return grid

    def put(row: int, col: int, char: str, style: Style) -> None:
        if 0 <= row < height and 0 <= col < width:
            grid[row][col] = (char, style)

    def put_line(row: int, col: int, char: str = "─") -> None:
        put(row, col, char, _line_style(row))

    x0, x1 = 1, width - 2
    y0, y1 = 1, height - 2
    has_pitch = x1 > x0 and y1 > y0
    if has_pitch:
        mid_x = (x0 + x1) // 2
        mid_y = (y0 + y1) // 2
        # Outer boundary.
        for col in range(x0 + 1, x1):
            put_line(y0, col)
            put_line(y1, col)
        for row in range(y0 + 1, y1):
            put_line(row, x0, "│")
            put_line(row, x1, "│")
        put(y0, x0, "┌", _line_style(y0))
        put(y0, x1, "┐", _line_style(y0))
        put(y1, x0, "└", _line_style(y1))
        put(y1, x1, "┘", _line_style(y1))
        # Halfway line.
        for row in range(y0 + 1, y1):
            if row != mid_y:
                put_line(row, mid_x, "│")
        # Center circle (ellipse because terminal cells are ~2x tall).
        if height >= 9 and width >= 30:
            rx = max(2.0, min(5.0, (x1 - x0) / 8.0))
            ry = max(1.0, min(2.5, (y1 - y0) / 4.0))
            for row in range(y0 + 1, y1):
                for col in range(x0 + 1, x1):
                    if col == mid_x and row == mid_y:
                        continue
                    nx = (col - mid_x) / rx
                    ny = (row - mid_y) / ry
                    distance = math.sqrt(nx * nx + ny * ny)
                    if 0.72 <= distance <= 1.28:
                        put_line(row, col, "·")
            put(mid_y, mid_x, "·", _line_style(mid_y))
        # Penalty boxes when there is room.
        if width >= 40 and height >= 9:
            box_depth = max(3, min(7, (x1 - x0) // 7))
            box_half = max(1, min(3, (y1 - y0) // 4))
            top = max(y0 + 1, mid_y - box_half)
            bottom = min(y1 - 1, mid_y + box_half)
            for col in range(x0 + 1, x0 + box_depth):
                put_line(top, col)
                put_line(bottom, col)
            for row in range(top + 1, bottom):
                put_line(row, x0 + box_depth, "│")
            for col in range(x1 - box_depth + 1, x1):
                put_line(top, col)
                put_line(bottom, col)
            for row in range(top + 1, bottom):
                put_line(row, x1 - box_depth, "│")
        # Goals sit just outside the goal line.
        goal_top = max(y0, mid_y - 1)
        goal_bottom = min(y1, mid_y + 1)
        for row in range(goal_top, goal_bottom + 1):
            put(row, 0, "[", _line_style(row))
            put(row, width - 1, "]", _line_style(row))

        if pitch is not None:
            for player in pitch.players:
                col = x0 + round(clamp(player.x) / 100.0 * (x1 - x0))
                row = y0 + round(clamp(player.y) / 100.0 * (y1 - y0))
                put(
                    row,
                    col,
                    player_glyph(player),
                    _team_style(player.team, row),
                )
            ball_col = x0 + round(clamp(pitch.ball.x) / 100.0 * (x1 - x0))
            ball_row = y0 + round(clamp(pitch.ball.y) / 100.0 * (y1 - y0))
            put(ball_row, ball_col, "@", BALL_STYLE)

    if pitch is None:
        message = "No live pitch data"
        if len(message) <= width and height >= 1:
            row = height // 2
            start = max(0, (width - len(message)) // 2)
            style = _row_style(row)
            for offset, char in enumerate(message):
                put(row, start + offset, char, style)
    return grid


def pitch_text(pitch: MatchPitch | None, width: int, height: int) -> list[str]:
    """Plain-text lines of the rendered pitch (useful for tests)."""
    return [
        "".join(char for char, _ in row)
        for row in pitch_grid(pitch, width, height)
    ]


def _row_to_strip(row: list[tuple[str, Style]]) -> Strip:
    segments: list[Segment] = []
    buffer: list[str] = []
    current_style: Style | None = None
    for char, style in row:
        if current_style is None or style == current_style:
            buffer.append(char)
            current_style = style
        else:
            segments.append(Segment("".join(buffer), current_style))
            buffer = [char]
            current_style = style
    if buffer:
        segments.append(Segment("".join(buffer), current_style))
    return Strip(segments, sum(len(char) for char, _ in row))


class PitchWidget(Widget):
    """Terminal pitch canvas with optional interpolation between ticks."""

    def __init__(
        self,
        pitch: MatchPitch | None = None,
        *,
        animation_interval: float = ANIMATION_INTERVAL,
        **kwargs: object,
    ) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self._pitch = pitch
        self._from: MatchPitch | None = pitch
        self._to: MatchPitch | None = pitch
        self._progress = 1.0
        self._animation_interval = max(0.01, float(animation_interval))
        self._animation_timer: Timer | None = None

    @property
    def pitch(self) -> MatchPitch | None:
        """The currently displayed (possibly interpolated) snapshot."""
        return self._current()

    def _current(self) -> MatchPitch | None:
        if self._from is None or self._to is None:
            return self._to if self._to is not None else self._pitch
        if self._progress >= 1.0:
            return self._to
        return interpolate_pitch(self._from, self._to, self._progress)

    def set_pitch(
        self, pitch: MatchPitch | None, *, animate: bool = False
    ) -> None:
        """Show a new snapshot; when ``animate`` interpolate from the current."""
        if pitch is None:
            self._pitch = None
            self._from = None
            self._to = None
            self._progress = 1.0
            self._stop_animation()
            self.refresh()
            return
        current = self._current()
        if animate and current is not None and current.players and pitch.players:
            self._from = current
            self._to = pitch
            self._pitch = pitch
            self._progress = 0.0
            self._ensure_animation()
        else:
            self._pitch = pitch
            self._from = pitch
            self._to = pitch
            self._progress = 1.0
            self._stop_animation()
        self.refresh()

    def settle(self) -> None:
        """Jump to the target snapshot and stop animating."""
        if self._to is not None:
            self._pitch = self._to
            self._from = self._to
            self._progress = 1.0
        self._stop_animation()
        self.refresh()

    def _ensure_animation(self) -> None:
        if self._animation_timer is None:
            self._animation_timer = self.set_interval(
                self._animation_interval, self._animation_step
            )

    def _stop_animation(self) -> None:
        if self._animation_timer is not None:
            self._animation_timer.stop()
            self._animation_timer = None

    def _animation_step(self) -> None:
        if self._to is None or self._progress >= 1.0:
            self._stop_animation()
            return
        self._progress = min(1.0, self._progress + ANIMATION_STEP)
        if self._progress >= 1.0:
            self._from = self._to
            self._stop_animation()
        self.refresh()

    def on_unmount(self) -> None:
        self._stop_animation()

    def render_line(self, y: int) -> Strip:
        width = self.content_region.width
        height = self.content_region.height
        if width <= 0 or height <= 0 or y < 0 or y >= height:
            return Strip.blank(max(0, width))
        grid = pitch_grid(self._current(), width, height)
        return _row_to_strip(grid[y])


__all__ = [
    "PitchWidget",
    "clamp",
    "interpolate_pitch",
    "pitch_grid",
    "pitch_text",
    "player_glyph",
]
