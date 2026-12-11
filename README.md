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
```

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
│   ├── app.py              # shell, six tabs and ping worker
│   ├── demo_data.py        # deterministic fake world (clubs, table, bracket)
│   ├── package.py          # headless `--send` helper
│   ├── protocol/v0.py      # envelope helpers
│   ├── transport/stdio.py  # JSONL child-process transport
│   ├── styles.tcss         # Textual CSS
│   └── widgets/
│       ├── bracket_view.py
│       ├── content_panel.py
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
- `ContentPanel`: bordered scrollable panel with `show(title, body)` to swap
  text without rebuilding the widget.
- `StatusBar`: one-line status, updated with `set_status(text)`.

To add a section, add a `(key, label)` entry to `TAB_ORDER` and mount a widget
inside its `TabPane`.

## Roadmap

Currently at **M1: local UI demo + protocol v0 ping**. Next: session handshake
and the first live world state from the server.

## Protocol

The contract lives in the server repository:
[`docs/protocol/v0.md`](../opengaffer-server/docs/protocol/v0.md).

## License

To be defined before publishing.
