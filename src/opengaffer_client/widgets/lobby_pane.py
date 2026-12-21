"""Multiplayer lobby: login, worlds and seat selection (setup only)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import replace
from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.timer import Timer
from textual.widgets import Button, DataTable, Input, Select, Static

from ..data_source import WorldInfo
from ..session import (
    AuthSession,
    CreateWorldResult,
    JoinInviteResult,
    Lease,
    Seat,
    SessionClient,
    SessionError,
)
from ..state import load_preferences, save_session

NOT_LOGGED_IN = (
    "Not logged in. Start a session to see worlds, seats and the host lease."
)

DEMO_NOTE = (
    "Demo mode: the multiplayer lobby needs --live for worlds, seats and actions."
)

HOST_OTHER_TEXT = "Host: another manager"

DEFAULT_LEASE_TTL = 30
"""Seconds requested when acquiring/renewing the host lease."""

MIN_RENEW_INTERVAL = 0.05
"""Lower bound for the auto-renew timer (keeps Textual happy in fast tests)."""

NEW_GAME_NEEDS_LIVE = (
    "New game is available in live mode: connect with --live to create a world."
)

JOIN_NEEDS_LIVE = (
    "Join a world is available in live mode: connect with --live to use an "
    "invite code."
)

CreateWorldHandler = Callable[[str, int | None], Awaitable[CreateWorldResult]]
JoinWorldHandler = Callable[
    [str, str | None, str | None], Awaitable[JoinInviteResult]
]
ControlChangeHandler = Callable[[], None]
WorldSelectedHandler = Callable[[str | None], None]
ClubLandedHandler = Callable[[], None]

SEAT_COLUMNS = (
    ("Club", None),
    ("Status", 10),
)


class LobbyPane(Vertical):
    """Account, seat and host-lease controls for multiplayer worlds."""

    def __init__(
        self,
        client: SessionClient,
        *,
        create_world: CreateWorldHandler | None = None,
        join_world: JoinWorldHandler | None = None,
        world_id: str | None = None,
        notify: ControlChangeHandler | None = None,
        world_selected: WorldSelectedHandler | None = None,
        club_landed: ClubLandedHandler | None = None,
        live: bool = True,
        persist_session: bool = False,
        lease_ttl_seconds: int = DEFAULT_LEASE_TTL,
        renew_interval: float | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._client = client
        self._live = bool(live)
        self._create_handler = create_world
        self._join_handler = join_world
        self._initial_world_id = world_id
        self._notify = notify
        self._world_selected = world_selected
        self._club_landed = club_landed
        self._worlds: tuple[WorldInfo, ...] = ()
        self._seats: tuple[Seat, ...] = ()
        self._lease_owned = False
        self._other_host = False
        self._lease_generation = 0
        self._active_world_id: str | None = None
        self._creating_world = False
        self._join_open = False
        self._lease_listener: Callable[[str], None] | None = None
        self._lease_status_text = "Host lease: none (not acquired)"
        # Session persistence is opt-in: demo mode never reads or writes the
        # state file, even when a live SessionClient is supplied.
        self._persist_session = persist_session
        self._saved_world_id = ""
        self._saved_club_id = ""
        self._preferred_display_name = ""
        if persist_session:
            try:
                saved = load_preferences()
            except Exception:
                saved = None
            if saved is not None:
                self._saved_world_id = saved.world_id
                self._saved_club_id = saved.club_id
                self._preferred_display_name = saved.display_name
        self._lease_ttl_seconds = max(1, int(lease_ttl_seconds))
        self._renew_interval_override = renew_interval
        self._lease_world_id: str | None = None
        self._lease_timer: Timer | None = None

    # ── control state shared with the app ──────────────────────────────

    @property
    def lease_owned(self) -> bool:
        """True when the current session holds this world's host lease."""
        return self._lease_owned

    @property
    def other_host(self) -> bool:
        """True when another manager currently holds the host lease."""
        return self._other_host

    @property
    def lease_renewing(self) -> bool:
        """True while the auto-renew timer is running."""
        return self._lease_timer is not None

    def set_lease_listener(
        self, listener: Callable[[str], None] | None
    ) -> None:
        """Route host-lease status lines to the World tab."""
        self._lease_listener = listener
        if listener is not None:
            listener(self._lease_status_text)

    def _set_lease_status(self, text: str) -> None:
        self._lease_status_text = text
        if self._lease_listener is not None:
            self._lease_listener(text)

    def sync_controls(self) -> None:
        """Recompute the setup controls (called after live data loads)."""
        self._sync_create_button()
        self._sync_claim_button()
        self._sync_logout_button()

    async def refresh_after_event(
        self, events: Sequence[dict[str, Any]]
    ) -> None:
        """Apply pushed seat/lease events to the lobby without a full reload."""
        if not self._client.is_authenticated:
            return

        selected = self._selected_world()
        relevant = [
            event
            for event in events
            if not event.get("world_id")
            or selected is None
            or str(event.get("world_id")) == selected
        ]
        if not relevant:
            return

        if any(str(event.get("name")) == "club.claimed" for event in relevant):
            await self._load_seats()

        for event in relevant:
            name = str(event.get("name") or "")
            data = event.get("data")
            data = data if isinstance(data, dict) else {}
            if name == "host.acquired":
                lease = Lease(
                    world_id=str(event.get("world_id") or selected or ""),
                    owner_session_id=str(data.get("owner_session_id") or ""),
                    epoch=_event_int(data.get("epoch")),
                    expires_at=str(data.get("expires_at") or ""),
                )
                self._lease_owned = (
                    lease.owner_session_id == self._client.session_id
                )
                self._other_host = not self._lease_owned
                self._set_lease_status(
                    self._lease_text(lease)
                    if self._lease_owned
                    else HOST_OTHER_TEXT,
                )
                if self._lease_owned:
                    self._start_lease_renewal(
                        lease.world_id or selected, self._lease_ttl_seconds
                    )
                else:
                    self._stop_lease_renewal()
            elif name == "host.released":
                owner = str(data.get("owner_session_id") or "")
                if not owner or owner == self._client.session_id:
                    self._lease_lost()
                    self._set_lease_status(
                        "Host lease: none (released elsewhere)"
                    )

        self._apply_state()
        self._sync_all_controls()
        self._notify_change()

    def _seat_is_ours(self, seat: Seat) -> bool:
        account_id = self._client.account_id
        session_id = self._client.session_id
        if account_id and seat.manager_account_id:
            return seat.manager_account_id == account_id
        if session_id and seat.manager_session_id:
            return seat.manager_session_id == session_id
        return False

    @property
    def owned_club_ids(self) -> set[str]:
        """Clubs whose human seat belongs to the current account/session."""
        return {
            seat.club_id for seat in self._seats if self._seat_is_ours(seat)
        }

    def owned_club_name(self) -> str:
        """Label of the first owned seat, or ``""`` when none is claimed."""
        seat = next(
            (item for item in self._seats if self._seat_is_ours(item)),
            None,
        )
        return self._seat_club_label(seat) if seat is not None else ""

    def _notify_change(self) -> None:
        if self._notify is not None:
            self._notify()

    def _notify_world_selected(self, world_id: str | None) -> None:
        """Tell the app which world the lobby now points at."""
        if self._world_selected is not None:
            self._world_selected(world_id)

    def _notify_club_landed(self) -> None:
        if self._club_landed is not None:
            self._club_landed()

    # ── layout ─────────────────────────────────────────────────────────

    def compose(self) -> ComposeResult:
        yield Static("Multiplayer lobby", classes="section-heading")
        with Horizontal(id="lobby-auth-row"):
            yield Input(
                placeholder="Display name",
                id="lobby-name",
                max_length=64,
                compact=True,
            )
            yield Input(
                placeholder="Password",
                password=True,
                id="lobby-password",
                compact=True,
            )
            yield Button("Start", id="lobby-login", variant="primary")
        with Horizontal(id="lobby-account-row"):
            yield Static(
                NOT_LOGGED_IN,
                id="lobby-auth-status",
                classes="lobby-status",
            )
            yield Button("Log out", id="lobby-logout", disabled=True)
        yield Static("", id="lobby-demo-note", classes="lobby-status")

        with Horizontal(id="lobby-world-section"):
            yield Select(
                [],
                prompt="World",
                id="lobby-world",
                allow_blank=True,
            )
            yield Button("Refresh", id="lobby-refresh")

        with Vertical(id="lobby-seats-section"):
            yield DataTable(
                id="lobby-seats",
                zebra_stripes=True,
                cursor_type="row",
                show_row_labels=False,
            )
            with Horizontal(id="lobby-claim-row"):
                yield Button(
                    "Take this club",
                    id="lobby-claim",
                    variant="primary",
                )
                yield Static(
                    "Select a free club, then take it.",
                    id="lobby-claim-status",
                    classes="lobby-status",
                )

        yield Button("Join with code", id="lobby-join-toggle")
        with Vertical(id="lobby-join-section"):
            with Horizontal(id="lobby-join-row"):
                yield Input(
                    placeholder="Invite code",
                    id="lobby-invite-input",
                    max_length=64,
                    compact=True,
                )
                yield Input(
                    placeholder="Display name (new account)",
                    id="lobby-join-name",
                    max_length=64,
                    compact=True,
                )
                yield Input(
                    placeholder="Password (new account)",
                    password=True,
                    id="lobby-join-password",
                    compact=True,
                )
                yield Button(
                    "Join world",
                    id="lobby-join",
                    variant="primary",
                    disabled=self._join_handler is None,
                )
            yield Static(
                "" if self._join_handler is not None else JOIN_NEEDS_LIVE,
                id="lobby-join-status",
                classes="lobby-status",
            )

        with Vertical(id="lobby-new-world-section"):
            yield Static("New world", classes="section-heading")
            with Horizontal(id="lobby-create-row"):
                yield Input(
                    placeholder="World name",
                    id="lobby-new-name",
                    max_length=64,
                    compact=True,
                )
                yield Input(
                    placeholder="Seed (optional)",
                    id="lobby-new-seed",
                    type="integer",
                    compact=True,
                )
                yield Button(
                    "Create world",
                    id="lobby-create",
                    variant="primary",
                    disabled=True,
                )
            yield Static(
                "" if self._create_handler is not None else NEW_GAME_NEEDS_LIVE,
                id="lobby-create-status",
                classes="lobby-status",
            )
            yield Static("", id="lobby-create-result", classes="lobby-results")

    def on_mount(self) -> None:
        table = self.query_one("#lobby-seats", DataTable)
        for label, width in SEAT_COLUMNS:
            table.add_column(label, width=width, key=label.lower())
        if self._preferred_display_name:
            try:
                name_input = self.query_one("#lobby-name", Input)
                if not name_input.value:
                    name_input.value = self._preferred_display_name
            except NoMatches:
                pass
        self._apply_state()
        self._sync_create_button()
        self._sync_logout_button()
        self._sync_claim_button()

    def on_unmount(self) -> None:
        self._lease_generation += 1
        self._stop_lease_renewal()

    # ── state machine / visibility ─────────────────────────────────────

    def _ui_state(self) -> str:
        if not self._live or not self._client.is_authenticated:
            return "login"
        if self.owned_club_ids:
            return "club"
        return "world"

    def _set_visible(self, selector: str, visible: bool) -> None:
        try:
            self.query_one(selector).display = visible
        except NoMatches:
            pass

    def _apply_state(self) -> None:
        state = self._ui_state()
        authed = self._client.is_authenticated
        show_world = state in ("world", "club")

        self._set_visible("#lobby-auth-row", not authed)
        self._set_visible("#lobby-account-row", True)
        self._set_visible("#lobby-logout", authed)
        self._set_visible("#lobby-demo-note", not self._live)
        if not self._live:
            self._set_status("#lobby-demo-note", DEMO_NOTE)
        elif authed:
            self._set_visible("#lobby-demo-note", False)
        self._set_visible("#lobby-world-section", show_world)
        self._set_visible("#lobby-seats-section", show_world)
        join_toggle = self._live
        self._set_visible("#lobby-join-toggle", join_toggle)
        self._set_visible(
            "#lobby-join-section", join_toggle and self._join_open
        )
        self._set_visible("#lobby-new-world-section", show_world)
        try:
            join_toggle = self.query_one("#lobby-join-toggle", Button)
            join_toggle.label = (
                "Hide join form" if self._join_open else "Join with code"
            )
        except NoMatches:
            pass

    def _toggle_join(self) -> None:
        self._join_open = not self._join_open
        self._apply_state()

    # ── events ─────────────────────────────────────────────────────────

    def on_button_pressed(self, event: Button.Pressed) -> None:
        handlers = {
            "lobby-login": self._login,
            "lobby-logout": self._logout,
            "lobby-join": self._join,
            "lobby-join-toggle": self._toggle_join_async,
            "lobby-create": self._create_world,
            "lobby-refresh": self._reload,
            "lobby-claim": self._claim,
        }
        handler = handlers.get(event.button.id or "")
        if handler is None:
            return
        self.run_worker(
            handler(),
            name="lobby-action",
            group="lobby",
            exclusive=True,
            exit_on_error=False,
        )

    async def _toggle_join_async(self) -> None:
        self._toggle_join()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id != "lobby-world":
            return
        value = event.value if isinstance(event.value, str) else None
        if not value or value == self._active_world_id:
            return
        self.run_worker(
            self._switch_to_world(value),
            name="lobby-world-select",
            group="lobby",
            exclusive=True,
            exit_on_error=False,
        )

    async def _switch_to_world(
        self, world_id: str | None, *, notify: bool = True
    ) -> None:
        if world_id != self._active_world_id:
            self._active_world_id = world_id
            self._reset_lease_for_world()
        await self._load_seats()
        self._apply_state()
        self._sync_lease_buttons()
        if self._client.is_authenticated and world_id is not None:
            await self._auto_acquire_lease()
        self._apply_state()
        if world_id is not None and self._client.is_authenticated:
            owned = sorted(self.owned_club_ids)
            self._persist_membership(world_id, owned[0] if owned else "")
        if notify:
            self._notify_world_selected(world_id)

    # ── session ────────────────────────────────────────────────────────

    async def _login(self) -> None:
        name = self.query_one("#lobby-name", Input).value.strip()
        password = self.query_one("#lobby-password", Input).value

        if not name:
            self._set_status("#lobby-auth-status", "Enter a display name.")
            return
        if len(password) < 8:
            self._set_status(
                "#lobby-auth-status",
                "Password must be at least 8 characters.",
            )
            return

        self._set_status("#lobby-auth-status", "Starting session…")
        try:
            session = await self._client.login(name, password)
        except SessionError as exc:
            if exc.code in ("not_found", "unknown_name"):
                try:
                    session = await self._client.create_session(
                        name, password
                    )
                except SessionError as create_exc:
                    self._set_status(
                        "#lobby-auth-status",
                        _error_text("Login failed", create_exc),
                    )
                    return
            elif exc.code == "unauthorized":
                self._set_status(
                    "#lobby-auth-status",
                    "Wrong password. Try again.",
                )
                return
            else:
                self._set_status(
                    "#lobby-auth-status",
                    _error_text("Login failed", exc),
                )
                return

        self.query_one("#lobby-password", Input).value = ""
        self._show_session(session)
        self._persist_current_session(session)
        if self._live:
            await self._load_worlds(land=True)
        else:
            self._apply_state()
            self._sync_logout_button()
            self._notify_change()

    def _persist_current_session(
        self,
        session: AuthSession,
        *,
        world_id: str | None = None,
        club_id: str | None = None,
    ) -> None:
        """Write the token (and last world/club) to disk in live mode."""
        if not self._persist_session:
            return
        token = session.token or self._client.token or ""
        if not token:
            return
        if world_id is not None:
            self._saved_world_id = world_id
        if club_id is not None:
            self._saved_club_id = club_id
        try:
            save_session(
                token,
                session.account.display_name or self._client.display_name,
                world_id=self._saved_world_id,
                club_id=self._saved_club_id,
            )
        except OSError:
            # A read-only home must not break an otherwise valid login.
            pass

    def _persist_membership(self, world_id: str, club_id: str) -> None:
        """Persist the last used world/club whenever membership is known."""
        if not self._persist_session:
            return
        self._saved_world_id = world_id
        self._saved_club_id = club_id
        token = self._client.token or ""
        if not token:
            return
        try:
            save_session(
                token,
                self._client.display_name or self._preferred_display_name,
                world_id=world_id,
                club_id=club_id,
            )
        except OSError:
            pass

    def _show_session(self, session: AuthSession) -> None:
        name = session.account.display_name or "player"
        storage = (
            "token saved locally"
            if self._persist_session
            else "token kept in memory"
        )
        self._set_status(
            "#lobby-auth-status",
            f"Logged in as {name} · {storage}",
        )
        self._apply_state()
        self._sync_create_button()
        self._sync_logout_button()

    def show_resumed(self, session: AuthSession) -> None:
        """Render the auto-login state for a session restored from disk."""
        name = session.account.display_name or "player"
        self._set_status(
            "#lobby-auth-status",
            f"Resumed session for {name} · logged in",
        )
        self._apply_state()
        self._sync_create_button()
        self._sync_logout_button()

    async def reload_after_resume(self) -> None:
        """Populate worlds/seats after an automatic resume."""
        if self._live:
            await self._load_worlds(land=True)

    async def _logout(self) -> None:
        """Revoke the session, delete the state file and drop the lease."""
        self._lease_generation += 1
        self._lease_lost()
        self._seats = ()
        self._active_world_id = None
        self._render_seats()
        self._set_lease_status("Host lease: none (logged out)")
        display_name = (
            self._client.display_name or self._preferred_display_name
        )

        if self._client.is_authenticated:
            try:
                await self._client.revoke_session()
            except SessionError as exc:
                self._set_status(
                    "#lobby-auth-status", _error_text("Logout failed", exc)
                )
            else:
                self._set_status(
                    "#lobby-auth-status", "Logged out. Session revoked."
                )
        else:
            self._set_status("#lobby-auth-status", "Logged out.")

        if self._persist_session:
            try:
                save_session(
                    "",
                    display_name or self._preferred_display_name,
                    world_id=self._saved_world_id,
                    club_id=self._saved_club_id,
                )
            except OSError:
                pass

        self._apply_state()
        self._sync_create_button()
        self._sync_logout_button()
        self._sync_claim_button()
        self._notify_change()

    def _require_login(self) -> bool:
        if self._client.is_authenticated:
            return True
        self._set_status(
            "#lobby-auth-status",
            "Not logged in. Create a session first.",
        )
        return False

    # ── join with an invite ────────────────────────────────────────────

    async def _join(self) -> None:
        if self._join_handler is None:
            self._set_status("#lobby-join-status", JOIN_NEEDS_LIVE)
            return

        invite_code = self.query_one("#lobby-invite-input", Input).value.strip()
        if not invite_code:
            self._set_status("#lobby-join-status", "Enter an invite code.")
            return

        logged_in = self._client.is_authenticated
        display_name: str | None = None
        password: str | None = None
        if logged_in:
            # The invite is added to the current session; ignore the
            # new-account fields.
            self.query_one("#lobby-join-password", Input).value = ""
        else:
            display_name = self.query_one("#lobby-join-name", Input).value.strip()
            password = self.query_one("#lobby-join-password", Input).value
            if not display_name:
                self._set_status(
                    "#lobby-join-status",
                    "Enter a display name to create an account.",
                )
                return
            if len(password) < 8:
                self._set_status(
                    "#lobby-join-status",
                    "Password must be at least 8 characters.",
                )
                return

        self._set_status("#lobby-join-status", "Joining world…")
        try:
            result = await self._join_handler(
                invite_code, display_name, password
            )
        except SessionError as exc:
            self._set_status("#lobby-join-status", _join_error_text(exc))
            return

        self.query_one("#lobby-join-password", Input).value = ""
        self._show_joined(result, display_name)
        self._persist_joined(result)
        await self._load_worlds(result.world_id or None)
        self._sync_create_button()
        self._sync_logout_button()
        self._notify_change()

    def _show_joined(
        self, result: JoinInviteResult, fallback_name: str | None = None
    ) -> None:
        who = (
            result.account.display_name
            or fallback_name
            or self._client.display_name
            or "player"
        )
        sid = result.session_id or "—"
        storage = (
            "token saved locally"
            if self._persist_session
            else "token kept in memory"
        )
        self._set_status(
            "#lobby-auth-status",
            f"Logged in as {who} · session {sid} · {storage}",
        )
        world = result.world.name or result.world.id or "the world"
        role = result.role or "manager"
        self._set_status(
            "#lobby-join-status",
            f"Joined {world} as {role} · {who} · session {sid}",
        )

    def _persist_joined(self, result: JoinInviteResult) -> None:
        """Save the token issued by a logged-out join (same as a login)."""
        if not self._persist_session:
            return
        token = result.token or self._client.token or ""
        if not token:
            return
        self._preferred_display_name = (
            result.account.display_name or self._preferred_display_name
        )
        try:
            save_session(
                token,
                result.account.display_name,
                world_id=self._saved_world_id,
                club_id=self._saved_club_id,
            )
        except OSError:
            # A read-only home must not break an otherwise valid join.
            pass

    # ── new game ───────────────────────────────────────────────────────

    async def _create_world(self) -> None:
        if not self._require_login():
            return
        if self._create_handler is None:
            self._set_status("#lobby-create-result", NEW_GAME_NEEDS_LIVE)
            return

        name = self.query_one("#lobby-new-name", Input).value.strip()
        if not name:
            self._set_status(
                "#lobby-create-result", "Enter a name for the new world."
            )
            return
        if len(name) > 64:
            self._set_status(
                "#lobby-create-result",
                "World name must be 1-64 characters.",
            )
            return

        seed_text = self.query_one("#lobby-new-seed", Input).value.strip()
        seed: int | None = None
        if seed_text:
            try:
                seed = int(seed_text)
            except ValueError:
                self._set_status(
                    "#lobby-create-result",
                    "Seed must be a whole number.",
                )
                return

        self._creating_world = True
        self._sync_create_button()
        self._set_status("#lobby-create-result", "Creating world…")
        try:
            result = await self._create_handler(name, seed)
        except SessionError as exc:
            self._set_status(
                "#lobby-create-result", _error_text("Create failed", exc)
            )
            return
        finally:
            self._creating_world = False
            self._sync_create_button()

        self._set_status("#lobby-create-result", _created_text(result))
        self._lease_owned = result.host_epoch > 0
        self._other_host = False
        self._set_lease_status(
            _created_lease_text(result)
            if self._lease_owned
            else "Host lease: none (creation returned no host epoch)",
        )
        if self._lease_owned:
            created_world = result.world_id or self._selected_world()
            self._lease_world_id = created_world
            self._active_world_id = created_world
            self._start_lease_renewal(created_world, self._lease_ttl_seconds)
        await self._load_worlds(result.world_id or None)
        self._apply_state()
        self._notify_change()

    def _sync_create_button(self) -> None:
        try:
            button = self.query_one("#lobby-create", Button)
        except NoMatches:
            return
        button.disabled = not self._can_create()
        self._sync_create_status()

    def _sync_logout_button(self) -> None:
        try:
            button = self.query_one("#lobby-logout", Button)
        except NoMatches:
            return
        button.disabled = not self._client.is_authenticated

    def _can_create(self) -> bool:
        return (
            self._create_handler is not None
            and self._client.is_authenticated
            and not self._creating_world
        )

    def _sync_create_status(self) -> None:
        if self._create_handler is None:
            text = NEW_GAME_NEEDS_LIVE
        elif self._creating_world:
            text = "Creating world…"
        elif not self._client.is_authenticated:
            text = "Log in to start a new game."
        else:
            text = "Name the world; the seed is optional (whole number)."
        self._set_status("#lobby-create-status", text)

    # ── worlds and seats ───────────────────────────────────────────────

    async def _reload(self) -> None:
        if not self._require_login():
            return
        await self._load_worlds()

    async def _load_worlds(
        self,
        preferred_id: str | None = None,
        *,
        auto_lease: bool = True,
        land: bool = False,
    ) -> None:
        try:
            worlds = await self._client.worlds()
        except SessionError as exc:
            self._set_status(
                "#lobby-auth-status", _error_text("Worlds unavailable", exc)
            )
            return

        if not worlds:
            self._worlds = ()
            self._set_status("#lobby-auth-status", "The server returned no worlds.")
            return

        # Server lists oldest first; the lobby shows newest first.
        worlds = list(reversed(worlds))
        select = self.query_one("#lobby-world", Select)
        previous = select.value if isinstance(select.value, str) else None
        ids = [world.id for world in worlds]
        select.set_options(
            [
                (f"{world.name} · {world.status}".strip(" ·"), world.id)
                for world in worlds
            ]
        )
        auto_world_id: str | None = None
        auto_club_id = ""
        owned_worlds = [world for world in worlds if world.your_clubs]
        if owned_worlds:
            saved_world = next(
                (
                    world
                    for world in owned_worlds
                    if world.id == self._saved_world_id
                ),
                None,
            )
            saved_club_ids = (
                [club.club_id for club in saved_world.your_clubs]
                if saved_world is not None
                else []
            )
            if saved_world is not None and (
                not self._saved_club_id
                or self._saved_club_id in saved_club_ids
            ):
                auto_world_id = saved_world.id
                auto_club_id = (
                    self._saved_club_id
                    if self._saved_club_id in saved_club_ids
                    else saved_world.your_clubs[0].club_id
                )
            else:
                newest = owned_worlds[0]
                auto_world_id = newest.id
                auto_club_id = newest.your_clubs[0].club_id

        if auto_world_id in ids:
            selected = auto_world_id
        else:
            if preferred_id in ids:
                preferred = preferred_id
            elif previous in ids:
                preferred = previous
            else:
                preferred = self._initial_world_id
            selected = preferred if preferred in ids else worlds[0].id
        self._worlds = tuple(worlds)
        if selected != self._active_world_id:
            self._active_world_id = selected
            self._reset_lease_for_world()
        select.value = selected
        await self._load_seats()
        self._apply_state()
        if auto_lease and self._client.is_authenticated:
            await self._auto_acquire_lease()
        owned = sorted(self.owned_club_ids)
        if self._client.is_authenticated and selected is not None:
            club_id = (
                auto_club_id
                if auto_club_id in owned
                else (owned[0] if owned else "")
            )
            self._persist_membership(selected, club_id)
        self._apply_state()
        self._sync_create_button()
        self._sync_logout_button()
        self._sync_claim_button()
        self._notify_change()
        self._notify_world_selected(selected)
        if land and auto_club_id:
            self._notify_club_landed()

    async def _load_seats(self) -> None:
        world_id = self._selected_world()
        if world_id is None:
            self._set_status("#lobby-claim-status", "Choose a world first.")
            return

        try:
            seats = await self._client.seats(world_id)
        except SessionError as exc:
            self._set_status(
                "#lobby-claim-status", _error_text("Seats unavailable", exc)
            )
            return

        self._seats = tuple(seats)
        self._render_seats()
        if seats:
            self._set_status(
                "#lobby-claim-status",
                "Pick a free club, then take it.",
            )
        else:
            self._set_status("#lobby-claim-status", "No seats for this world.")
        self._apply_state()
        self._notify_change()

    def _seat_status(self, seat: Seat) -> tuple[str, str]:
        if self._seat_is_ours(seat):
            return "Your club", "bold green"
        if (
            seat.status == "human"
            or seat.manager_session_id
            or seat.manager_account_id
        ):
            return "Taken", "dim"
        return "Free", "green"

    def _seat_club_label(self, seat: Seat) -> str:
        return seat.club_name or seat.club_short_name or seat.club_id or "—"

    def _render_seats(self) -> None:
        table = self.query_one("#lobby-seats", DataTable)
        table.clear()
        first_free = 0
        for index, seat in enumerate(self._seats):
            label = self._seat_status(seat)
            if label[0] == "Free" and first_free == 0:
                first_free = index
            table.add_row(
                Text(self._seat_club_label(seat)),
                Text(label[0], style=label[1]),
                key=f"{seat.world_id}:{seat.club_id}",
            )
        if self._seats:
            table.move_cursor(row=first_free)

    def _selected_world(self) -> str | None:
        try:
            value = self.query_one("#lobby-world", Select).value
        except NoMatches:
            return self._active_world_id
        return value if isinstance(value, str) and value else None

    def _selected_seat(self) -> Seat | None:
        if not self._seats:
            return None
        table = self.query_one("#lobby-seats", DataTable)
        index = table.cursor_row
        if not isinstance(index, int) or index < 0 or index >= len(self._seats):
            index = 0
        return self._seats[index]

    # ── claim ──────────────────────────────────────────────────────────

    async def _claim(self) -> None:
        if not self._require_login():
            return
        world_id = self._selected_world()
        if world_id is None:
            self._set_status("#lobby-claim-status", "Choose a world first.")
            return
        seat = self._selected_seat()
        if seat is None:
            self._set_status("#lobby-claim-status", "Select a seat to claim.")
            return

        name = self._seat_club_label(seat)
        self._set_status("#lobby-claim-status", f"Claiming {name}…")
        try:
            claimed = await self._client.claim(
                world_id, seat.club_id, seat.version
            )
        except SessionError as exc:
            if exc.code == "conflict":
                await self._load_seats()
                details = exc.details
                self._set_status(
                    "#lobby-claim-status",
                    "Claim conflicted: "
                    f"{details.get('current_status', '?')} at version "
                    f"{details.get('current_version', '?')} "
                    f"(manager {details.get('manager_session_id') or '—'}). "
                    "Seats refreshed; try again.",
                )
            else:
                self._set_status(
                    "#lobby-claim-status", _error_text("Claim failed", exc)
                )
            return

        merged = replace(
            claimed,
            world_id=claimed.world_id or world_id,
            club_name=claimed.club_name or seat.club_name,
            club_short_name=claimed.club_short_name or seat.club_short_name,
        )
        self._seats = tuple(
            merged if item.club_id == seat.club_id else item
            for item in self._seats
        )
        self._render_seats()
        self._apply_state()
        self._sync_claim_button()
        await self._auto_acquire_lease()
        self._apply_state()
        self._sync_claim_button()
        claimed_name = self._seat_club_label(merged)
        self._set_status("#lobby-claim-status", f"Claimed {claimed_name}")
        if self._client.is_authenticated:
            self._persist_membership(world_id, merged.club_id)
        self._notify_change()
        self._notify_world_selected(world_id)
        self._notify_club_landed()

    # ── host lease ─────────────────────────────────────────────────────

    def _reset_lease_for_world(self) -> None:
        self._lease_generation += 1
        self._lease_lost()
        self._set_lease_status("Host lease: none (not acquired)")

    async def _auto_acquire_lease(self) -> bool:
        """Silently acquire a free host lease for the selected world."""
        if not self._live or not self._client.is_authenticated:
            return False
        world_id = self._selected_world()
        if world_id is None:
            return False
        if self._lease_owned and self._lease_world_id == world_id:
            return True
        generation = self._lease_generation
        try:
            lease = await self._client.acquire_host(
                world_id, ttl_seconds=self._lease_ttl_seconds
            )
        except SessionError as exc:
            if generation != self._lease_generation:
                return False
            if world_id != self._selected_world():
                return False
            self._lease_lost()
            if exc.code == "lease_held":
                self._other_host = True
                self._set_lease_status(HOST_OTHER_TEXT)
            else:
                self._set_lease_status(
                    _lease_error("Acquire failed", exc)
                )
            self._notify_change()
            return False
        if generation != self._lease_generation or world_id != self._selected_world():
            return False
        owned = lease.owner_session_id == self._client.session_id
        if owned:
            self._lease_owned = True
            self._other_host = False
            self._set_lease_status(self._lease_text(lease))
            self._start_lease_renewal(world_id, self._lease_ttl_seconds)
        else:
            self._lease_lost()
            self._other_host = True
            self._set_lease_status(HOST_OTHER_TEXT)
        self._notify_change()
        return owned

    async def ensure_host_lease(self) -> tuple[bool, str]:
        """Ensure this session owns the lease before a host-only action."""
        if self._lease_owned and self._lease_world_id == self._selected_world():
            return True, ""
        if not self._client.is_authenticated:
            return False, "Not logged in. Start a session first."
        if self._selected_world() is None:
            return False, "Choose a world first."
        if await self._auto_acquire_lease():
            return True, ""
        if self._other_host:
            return (
                False,
                f"{HOST_OTHER_TEXT} · another manager holds the host lease.",
            )
        lease_note = self._lease_status_text
        message = "Host lease unavailable"
        if lease_note:
            message += f" · {lease_note}"
        return False, message

    async def _acquire(self) -> None:
        if not self._require_login():
            self._set_lease_status(
                "Host lease: none — log in first (display name + password, "
                "then Start)."
            )
            try:
                self.query_one("#lobby-name", Input).focus()
            except NoMatches:
                pass
            return
        world_id = self._selected_world()
        if world_id is None:
            self._set_lease_status("Choose a world first.")
            return
        try:
            lease = await self._client.acquire_host(
                world_id, ttl_seconds=self._lease_ttl_seconds
            )
        except SessionError as exc:
            self._lease_lost()
            if exc.code == "lease_held":
                self._other_host = True
                self._set_lease_status(HOST_OTHER_TEXT)
            else:
                self._set_lease_status(
                    _lease_error("Acquire failed", exc)
                )
            self._notify_change()
            return
        self._lease_owned = lease.owner_session_id == self._client.session_id
        self._other_host = not self._lease_owned
        if self._lease_owned:
            self._set_lease_status(self._lease_text(lease))
            self._start_lease_renewal(world_id, self._lease_ttl_seconds)
        else:
            self._lease_lost()
            self._other_host = True
            self._set_lease_status(HOST_OTHER_TEXT)
        self._apply_state()
        self._notify_change()

    async def _renew(self) -> None:
        if not self._require_login():
            return
        world_id = self._selected_world()
        if world_id is None:
            self._set_lease_status("Choose a world first.")
            return
        try:
            lease = await self._client.renew_host(
                world_id, ttl_seconds=self._lease_ttl_seconds
            )
        except SessionError as exc:
            self._lease_lost()
            self._set_lease_status(_lease_error("Renew failed", exc))
            self._notify_change()
            return
        self._lease_owned = lease.owner_session_id == self._client.session_id
        self._other_host = not self._lease_owned
        self._set_lease_status(self._lease_text(lease))
        if self._lease_owned:
            self._start_lease_renewal(world_id, self._lease_ttl_seconds)
        else:
            self._stop_lease_renewal()
        self._apply_state()
        self._notify_change()

    async def _release(self) -> None:
        if not self._require_login():
            return
        world_id = self._selected_world()
        if world_id is None:
            self._set_lease_status("Choose a world first.")
            return
        try:
            await self._client.release_host(world_id)
        except SessionError as exc:
            self._lease_lost()
            self._set_lease_status(_lease_error("Release failed", exc))
            self._notify_change()
            return
        self._lease_lost()
        self._set_lease_status("Host lease: none (released)")
        self._apply_state()
        self._notify_change()

    def stale_lease_text(
        self, error: SessionError, action: str = "advance"
    ) -> str:
        details = error.details
        if error.code == "lease_held":
            owner = details.get("owner_session_id") or "another session"
            return (
                f"Host lease: held by {owner} · "
                f"epoch {details.get('epoch', '?')} · "
                f"expires {details.get('expires_at', '?')}"
            )
        return (
            f"Host lease: none ({action} unauthorized; acquire the lease)"
        )

    def lease_lost(self) -> None:
        """Clear the local lease ownership and stop renewing it."""
        self._lease_lost()

    def _lease_text(self, lease: Lease) -> str:
        owner = (
            "you"
            if lease.owner_session_id == self._client.session_id
            else (lease.owner_session_id or "—")
        )
        return (
            f"Host lease: epoch {lease.epoch} · owner {owner} · "
            f"expires {lease.expires_at or '—'}"
        )

    def _sync_lease_buttons(self) -> None:
        # Lease buttons live in the World tab and read the same state.
        pass

    def _sync_claim_button(self) -> None:
        try:
            button = self.query_one("#lobby-claim", Button)
        except NoMatches:
            return
        button.disabled = not (
            self._live
            and self._client.is_authenticated
            and self._selected_world() is not None
            and self._selected_seat() is not None
        )

    def _sync_all_controls(self) -> None:
        self._apply_state()
        self._sync_claim_button()
        self._sync_create_button()
        self._sync_logout_button()
        self._notify_change()

    # ── lease auto-renewal ─────────────────────────────────────────────

    def _start_lease_renewal(
        self, world_id: str | None, ttl_seconds: float
    ) -> None:
        """Renew a held lease at roughly half its TTL."""
        self._stop_lease_renewal()
        if not world_id:
            return
        self._lease_world_id = world_id
        self._lease_ttl_seconds = max(1, int(ttl_seconds))
        interval = self._renew_interval_override
        if interval is None:
            interval = self._lease_ttl_seconds / 2
        interval = max(MIN_RENEW_INTERVAL, float(interval))
        self._lease_timer = self.set_interval(interval, self.renew_lease)

    def _stop_lease_renewal(self) -> None:
        if self._lease_timer is not None:
            self._lease_timer.stop()
            self._lease_timer = None
        self._lease_world_id = None

    def _lease_lost(self) -> None:
        """Clear the local lease ownership and stop renewing it."""
        self._lease_owned = False
        self._other_host = False
        self._stop_lease_renewal()

    async def renew_lease(self) -> None:
        """Renew the held lease once; failures drop the local lease state."""
        world_id = self._lease_world_id
        if (
            world_id is None
            or not self._lease_owned
            or not self._client.is_authenticated
        ):
            self._stop_lease_renewal()
            return

        try:
            lease = await self._client.renew_host(
                world_id, ttl_seconds=self._lease_ttl_seconds
            )
        except SessionError as exc:
            if self._lease_world_id != world_id:
                return
            self._lease_lost()
            self._set_lease_status(
                _lease_error("Auto-renew failed", exc)
            )
            self._notify_change()
            return

        # A release/logout while the request was in flight wins.
        if self._lease_world_id != world_id:
            return
        self._lease_owned = lease.owner_session_id == self._client.session_id
        self._other_host = not self._lease_owned
        if not self._lease_owned:
            self._stop_lease_renewal()
            self._set_lease_status(
                HOST_OTHER_TEXT if self._other_host else self._lease_text(lease),
            )
        else:
            self._set_lease_status(
                f"{self._lease_text(lease)} · auto-renewed"
            )
        self._apply_state()
        self._sync_all_controls()
        self._notify_change()

    # ── helpers ────────────────────────────────────────────────────────

    def _set_status(self, selector: str, text: str) -> None:
        try:
            self.query_one(selector, Static).update(text)
        except NoMatches:
            pass


def _event_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _error_text(prefix: str, error: SessionError) -> str:
    return f"{prefix} [{error.code}]: {error.message}"


def _join_error_text(error: SessionError) -> str:
    """Friendly invite-join failures, keeping the protocol code visible."""
    if error.code == "invite_expired":
        return "Invite expired: ask the host for a fresh code."
    if error.code == "invite_exhausted":
        return (
            "Invite exhausted: this code has no uses left; "
            "ask the host for a new one."
        )
    if error.code == "unauthorized":
        return (
            "Join failed [unauthorized]: "
            f"{error.message}. Check the invite code or log in again."
        )
    if error.code == "conflict":
        return (
            "Join conflicted [conflict]: "
            f"{error.message}. The seat may already be taken; "
            "refresh seats and try again."
        )
    if error.code == "invalid_args":
        return f"Join failed [invalid_args]: {error.message}"
    return _error_text("Join failed", error)


def _created_text(result: CreateWorldResult) -> str:
    return (
        f"Created {result.name or result.world_id} · "
        f"world {result.world_id or '—'} · "
        f"season {result.season_id or '—'} · "
        f"{result.clubs} clubs · {result.players} players · "
        f"{result.fixtures} fixtures · {result.seats} seats · "
        f"{result.free_agents} free agents · "
        f"host epoch {result.host_epoch}"
    )


def _created_lease_text(result: CreateWorldResult) -> str:
    return (
        f"Host lease: epoch {result.host_epoch} · owner you · "
        "granted when the world was created"
    )


def _lease_error(prefix: str, error: SessionError) -> str:
    if error.code == "lease_held":
        details = error.details
        return (
            f"{prefix} [lease_held]: held by "
            f"{details.get('owner_session_id') or '—'} "
            f"(epoch {details.get('epoch', '?')}, "
            f"expires {details.get('expires_at', '?')})"
        )
    return _error_text(prefix, error)


__all__ = ["LobbyPane"]
