"""Periodic jobs runner (MASTER_PROMPT 6.8). Jobs are added in Phase 6; each is idempotent
and returns the number of objects it affected."""

from collections.abc import Callable

JOBS: list[tuple[str, Callable[[], int]]] = []


def run_all() -> dict[str, int]:
    return {name: fn() for name, fn in JOBS}
