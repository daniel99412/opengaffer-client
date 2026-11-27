# OpenGaffer — Client

Terminal client for **OpenGaffer**, an open-source, multiplayer football
management simulator. The server is authoritative; this client only renders
state and sends intents over the protocol.

This repository contains **only the client**. The server lives in its own
repository (`opengaffer-server`).

## Status

**Initial skeleton.** The TUI shell runs and shows a placeholder layout:
header, tabs, content panel and status bar. There is no network connection or
game logic yet.

```text
┌ OpenGaffer ──────────────────────────────────────────┐
│ World  Squad  Tactics  Table  Inbox                   │
├───────────────────────────────────────────────────────┤
│ ╭───────────────────────────────────────────────────╮ │
│ │ World                                             │ │
│ │                                                   │ │
│ │ Hello, OpenGaffer!                                │ │
│ │                                                   │ │
│ │ Your world and calendar will appear here.         │ │
│ ╰───────────────────────────────────────────────────╯ │
├───────────────────────────────────────────────────────┤
│ Server: disconnected  ·  protocol v0                  │
└───────────────────────────────────────────────────────┘
 q Quit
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

Press `q` to quit.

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
│   ├── app.py              # shell, sections and tab layout
│   ├── styles.tcss         # Textual CSS
│   └── widgets/
│       ├── content_panel.py
│       └── status_bar.py
└── tests/
```

## Components

The layout is composed from small widgets so new screens can reuse them:

- `TabbedContent` + `TabPane`: one tab per section, defined in `SECTIONS` in
  `app.py`.
- `ContentPanel`: bordered panel with `show(title, body)` to swap content
  without rebuilding the widget.
- `StatusBar`: one-line status, updated with `set_status(text)`.

To add a section, add a `Section` to `SECTIONS`. Each tab currently mounts a
`ContentPanel`; later, each tab can mount its own screen widget instead.

## Roadmap

Currently at **M0: skeleton**. Next: protocol v0 (`ping`/`pong` over JSONL)
against `opengaffer-server`.

## License

To be defined before publishing.
