"""Status transition rules for the brew state machine.

The allowed transitions enforce a linear-ish brew lifecycle. ``completed``
and ``abandoned`` are terminal — once a brew reaches one, it stays there.
"""

from __future__ import annotations

from fastapi import HTTPException, status

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "planned": {"brewing", "abandoned"},
    "brewing": {"fermenting", "abandoned"},
    "fermenting": {"conditioning", "completed", "abandoned"},
    "conditioning": {"completed", "abandoned"},
    "completed": set(),
    "abandoned": set(),
}


def assert_transition(old: str, new: str) -> None:
    """Raise ``HTTPException(400)`` if ``old`` → ``new`` is not allowed.

    A no-op transition (``old == new``) is allowed: callers may PATCH the
    same status without actually advancing the state machine.
    """
    if old == new:
        return
    allowed = ALLOWED_TRANSITIONS.get(old, set())
    if new not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid transition from {old} to {new}",
        )
