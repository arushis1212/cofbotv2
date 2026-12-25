"""Every part, in place."""

from __future__ import annotations

from functools import lru_cache

from cofbot.cad import arm, frame, grinder
from cofbot.cad.common import Part


@lru_cache(maxsize=1)
def all_parts() -> tuple[Part, ...]:
    """Built once per process; CadQuery operations never modify these solids."""
    return (*frame.parts(), *arm.parts(), *grinder.parts())


def static_parts(with_grinder: bool) -> dict[str, object]:
    """Installed solids that do not move, keyed by name."""
    moving = {"proximal_link", "distal_left", "distal_right"}
    skip = moving | ({"cap"} if with_grinder else set())
    kits = {"core", "grinder"} if with_grinder else {"core"}
    return {p.name: p.solid for p in all_parts() if p.kit in kits and p.name not in skip}
