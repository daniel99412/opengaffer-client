"""Persist the multiplayer session token between TUI runs.

Only the token, a timestamp, the account's display name and the last used
world/club ids are stored; the password is never written anywhere. The state
directory is created with mode ``0700`` and the file with mode ``0600`` so
other local users cannot read it.

Set ``OPENGAFFER_STATE_DIR`` to point at a different directory (tests use this
to stay out of the real home directory). Demo mode never calls into this
module.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

STATE_DIR_ENV = "OPENGAFFER_STATE_DIR"
STATE_FILE_NAME = "session.json"

DIR_MODE = 0o700
FILE_MODE = 0o600


@dataclass(frozen=True)
class SavedSession:
    """The token restored from disk for ``session.resume``."""

    token: str
    display_name: str = ""
    saved_at: str = ""
    world_id: str = ""
    club_id: str = ""


def state_dir() -> Path:
    """Directory that holds the state file (``$OPENGAFFER_STATE_DIR``)."""
    configured = os.environ.get(STATE_DIR_ENV)
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".opengaffer"


def state_file() -> Path:
    """Full path to the persisted session state file."""
    return state_dir() / STATE_FILE_NAME


def _timestamp() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def save_session(
    token: str,
    display_name: str = "",
    *,
    world_id: str = "",
    club_id: str = "",
    path: Path | None = None,
) -> Path:
    """Write ``token`` (or an empty token after logout) to the state file.

    The write goes through a same-directory temporary file so a crash never
    leaves a half-written token behind. Returns the file path.
    """
    target = path or state_file()
    directory = target.parent
    directory.mkdir(mode=DIR_MODE, parents=True, exist_ok=True)

    payload = {
        "token": token,
        "display_name": display_name,
        "saved_at": _timestamp(),
        "world_id": world_id,
        "club_id": club_id,
    }

    temp = target.with_name(target.name + ".tmp")
    descriptor = os.open(
        temp,
        os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
        FILE_MODE,
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
        # The process umask can strip bits from ``os.open``; set them again.
        os.chmod(temp, FILE_MODE)
        os.replace(temp, target)
    except BaseException:
        try:
            temp.unlink()
        except OSError:
            pass
        raise
    return target


def load_preferences(*, path: Path | None = None) -> SavedSession | None:
    """Read the persisted fields even when the token was cleared on logout."""
    target = path or state_file()
    try:
        with target.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None

    if not isinstance(data, dict):
        return None
    token = data.get("token")
    display_name = data.get("display_name")
    saved_at = data.get("saved_at")
    world_id = data.get("world_id")
    club_id = data.get("club_id")
    return SavedSession(
        token=token if isinstance(token, str) else "",
        display_name=display_name if isinstance(display_name, str) else "",
        saved_at=saved_at if isinstance(saved_at, str) else "",
        world_id=world_id if isinstance(world_id, str) else "",
        club_id=club_id if isinstance(club_id, str) else "",
    )


def load_session(*, path: Path | None = None) -> SavedSession | None:
    """Read the persisted session, or ``None`` when absent/unreadable/logged out."""
    saved = load_preferences(path=path)
    if saved is None or not saved.token:
        return None
    return saved


def clear_session(*, path: Path | None = None) -> bool:
    """Delete the state file; returns ``True`` when a file was removed."""
    target = path or state_file()
    try:
        target.unlink()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


__all__ = [
    "FILE_MODE",
    "DIR_MODE",
    "STATE_DIR_ENV",
    "STATE_FILE_NAME",
    "SavedSession",
    "clear_session",
    "load_preferences",
    "load_session",
    "save_session",
    "state_dir",
    "state_file",
]
