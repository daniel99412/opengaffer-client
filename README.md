# OpenGaffer — Client

Terminal client for **OpenGaffer**, an open-source, multiplayer football
management simulator. The server is authoritative; this client only renders
state and sends intents over the protocol.

This repository contains **only the client**. The server lives in its own
repository (`opengaffer-server`).

## Status

**Playable UI demo.** The TUI shell runs and renders a deterministic local
world: 18 clubs, 20 players per club, league standings, top scorers, a transfer
market and a Liguilla bracket. These tabs are built from `demo_data.py` with no
network calls. The `p` binding still starts the sibling `opengaffer-server` and
sends `system.ping`, updating the status bar and the World tab's connection
note.

```text
World      season summary, champion and Liguilla bracket
Squad      champion's 20-player squad
Tactics    4-3-3 formation, roles and instructions
Table      18-club league standings
Transfers  16-deal transfer market
Inbox      board, scout, transfer and Liguilla messages
Lobby      create a session, claim a club seat, hold the host lease, play a round
```

The **Lobby** tab talks to the session/seat/lease methods of protocol v0.
In live mode the session token is persisted to
`$OPENGAFFER_STATE_DIR/session.json` (default `~/.opengaffer/session.json`,
directory `0700`, file `0600`) so the next start can resume it automatically;
the file holds only the token, a timestamp and the display name. **Log out**
revokes the session and deletes the file. Demo mode never reads or writes it.
The token is never logged.

Once the session owns the host lease, **Advance round** calls `world.advance`,
shows the match results in the lobby and refreshes the Table and World summary.
A finished season reports `season_complete` and the action is disabled. The
held lease is renewed automatically at roughly half its TTL; a failed renewal
drops the local lease state so the controls disable cleanly.

## Requirements

- Python 3.12 or newer.
- [uv](https://docs.astral.sh/uv/) for dependency and environment management.

## Running

```bash
cd opengaffer-client
uv sync
uv run opengaffer
```

Or without the entry point:

```bash
uv run python -m opengaffer_client
```

Press `q` to quit, `p` to ping the server again.

The client starts the server with `cargo run --manifest-path
../opengaffer-server/Cargo.toml -p gaffer-server -- --transport=stdio`. You can
override it with `--server-cmd` or `OPENGAFFER_SERVER_CMD`.

### Live data

The TUI uses the deterministic local demo world by default. Pass `--live` to
read the world, season, league table, squad, transfers and summary from the
protocol v0 server instead:

```bash
uv run opengaffer --live
uv run opengaffer --live --world-id 01J... --season-id 01J... --club-id 01J...
```

Live mode auto-selects the first world, its first season and the champion's
club unless `--world-id`, `--season-id` or `--club-id` is given. If the live
load fails, the error appears in the status bar and the demo data stays
mounted, so the UI remains usable.

### Send a package

```bash
uv run opengaffer --send ../opengaffer-server/docs/protocol/fixtures/ping.request.json
```

It prints the JSON response and exits 0 when `ok` is true.

## Tests

```bash
uv run pytest
```

## Structure

```text
opengaffer-client/
├── pyproject.toml
├── uv.lock
├── src/opengaffer_client/
│   ├── app.py              # shell, seven tabs and ping/live workers
│   ├── data_source.py      # demo + live (protocol v0) data providers
│   ├── session.py          # session/seat/host-lease protocol client
│   ├── state.py            # persisted session token (0600 state file)
│   ├── demo_data.py        # deterministic fake world (clubs, table, bracket)
│   ├── package.py          # headless `--send` helper
│   ├── protocol/v0.py      # envelope helpers
│   ├── transport/stdio.py  # JSONL child-process transport
│   ├── styles.tcss         # Textual CSS
│   └── widgets/
│       ├── bracket_view.py
│       ├── content_panel.py
│       ├── lobby_pane.py   # login, seats, claim, host lease and matchdays
│       ├── squad_table.py
│       ├── standings_table.py
│       ├── status_bar.py
│       └── transfer_table.py
└── tests/
```

## Components

The layout is composed from small widgets so new screens can reuse them:

- `TabbedContent` + `TabPane`: one tab per section, defined in `TAB_ORDER` in
  `app.py`.
- `StandingsTable`, `SquadTable` and `TransferTable`: `DataTable` wrappers with
  explicit columns, zebra stripes and fixed headers.
- `BracketView`: Liguilla quarter-finals, semi-finals, final and champion.
- `LobbyPane`: session login, world selector, seats table, claim button and
  host-lease controls backed by `SessionClient`.
- `ContentPanel`: bordered scrollable panel with `show(title, body)` to swap
  text without rebuilding the widget.
- `StatusBar`: one-line status, updated with `set_status(text)`.

To add a section, add a `(key, label)` entry to `TAB_ORDER` and mount a widget
inside its `TabPane`.

## Roadmap

Currently at **M1: local UI demo + protocol v0 ping**. The Lobby tab covers the
first multiplayer slice: session creation, seat claims and the per-world host
lease. Next: `session.join`, invite redemption and idempotent commands.

## Protocol

The contract lives in the server repository:
[`docs/protocol/v0.md`](../opengaffer-server/docs/protocol/v0.md).

## License

To be defined before publishing.
