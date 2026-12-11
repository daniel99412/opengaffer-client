"""Shared pytest setup.

Every test gets its own ``OPENGAFFER_STATE_DIR`` so session-persistence tests
(and any live-mode app start that probes for a saved token) never read or
write the real ``~/.opengaffer/session.json``.
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _isolated_state_dir(tmp_path, monkeypatch):
    state_dir = tmp_path / "opengaffer-state"
    monkeypatch.setenv("OPENGAFFER_STATE_DIR", str(state_dir))
    return state_dir
