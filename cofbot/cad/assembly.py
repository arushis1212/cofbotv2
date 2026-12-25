"""Every part, in place."""

from __future__ import annotations

from functools import lru_cache

from cofbot.cad import arm, frame, grinder, iced
from cofbot.cad.common import Part


@lru_cache(maxsize=1)
def all_parts() -> tuple[Part, ...]:
    """Built once per process; CadQuery operations never modify these solids."""
    return (*frame.parts(), *arm.parts(), *grinder.parts(), *iced.parts())


ON_BASE = {"base", "base_plate", "drip_collar", "cup_platform", "pump_cradle", "pinch_valve", "riser", "whisk_collar", "cup_booster"}


def raised(name: str, solid):
    """Where a part ends up once the iced kit's riser is fitted."""
    return solid if name in ON_BASE else solid.translate((0, 0, iced.RISER))


def iced_parts(with_grinder: bool, with_whisk: bool) -> dict[str, object]:
    """Static solids of a machine with the iced-drinks kit, at final height."""
    extra = {p.name: p.solid for p in iced.parts() if p.name != "cup_booster" and (with_whisk or p.name != "whisk_collar")}
    return {n: raised(n, s) for n, s in {**static_parts(with_grinder), **extra}.items()}


def static_parts(with_grinder: bool) -> dict[str, object]:
    """Installed solids that do not move, keyed by name."""
    moving = {"proximal_link", "distal_left", "distal_right"}
    skip = moving | ({"cap"} if with_grinder else set())
    kits = {"core", "grinder"} if with_grinder else {"core"}
    return {p.name: p.solid for p in all_parts() if p.kit in kits and p.name not in skip}
