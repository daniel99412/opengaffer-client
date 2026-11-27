# OpenGaffer — Client

Terminal client for **OpenGaffer**, an open-source, multiplayer football
management simulator. The server is authoritative; this client only renders
state and sends intents over the protocol.

This repository contains **only the client**. The server lives in its own
repository (`opengaffer-server`).

## Status

**Initial skeleton.** The TUI shell runs and shows a placeholder layout:
header, sidebar navigation, content panel and status bar. There is no network
connection or game logic yet.

```text
┌ OpenGaffer ──────────────────────────────────────────┐
│ OPENGAFFER     │ World                               │
│                │                                     │
│  World         │ Hello, OpenGaffer!                  │
│  Squad         │                                     │
│  Tactics       │ Your world and calendar will        │
│  Table         │ appear here.                        │
│  Inbox         │                                     │
├────────────────┴─────────────────────────────────────┤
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
│   ├── app.py              # shell + screen layout
│   ├── styles.tcss         # Textual CSS
│   └── widgets/
│       ├── sidebar.py      # navigation, emits SectionSelected
│       ├── content_panel.py
│       └── status_bar.py
└── tests/
```

## Components

The layout is composed from small widgets so new screens can reuse them:

- `Sidebar`: brand and section list. Emits `Sidebar.SectionSelected`.
- `ContentPanel`: bordered panel with `show(title, body)` to swap content
  without rebuilding the widget.
- `StatusBar`: one-line status, updated with `set_status(text)`.

To add a section, extend `SECTIONS` in `widgets/sidebar.py` and
`SECTION_CONTENT` in `app.py`. Real screens will replace the placeholder text
with their own widgets mounted inside `ContentPanel`.

## Roadmap

Currently at **M0: skeleton**. Next: protocol v0 (`ping`/`pong` over JSONL)
against `opengaffer-server`.

## License

To be defined before publishing.
