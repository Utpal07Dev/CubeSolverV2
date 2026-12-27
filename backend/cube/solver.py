"""Keep optional Kociemba loading and result formatting in one place."""

from __future__ import annotations

from typing import Optional

try:
    import kociemba
except Exception:  # The scanner remains usable without a working solver.
    kociemba = None


def solve_cube(facelets: str) -> Optional[dict]:
    """Return a move sequence, or None if the solver failed to load."""
    if kociemba is None:
        return None
    try:
        solution = kociemba.solve(facelets)
    except Exception as exc:
        raise ValueError(f"Unsolvable state: {exc}") from exc
    moves = solution.split()
    return {
        "facelets": facelets,
        "solution": solution,
        "moves": moves,
        "moveCount": len(moves),
    }
