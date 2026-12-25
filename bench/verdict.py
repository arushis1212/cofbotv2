"""Pass/fail rules for the pump and grinder tests. Limits come from the design."""

from __future__ import annotations

import math
from dataclasses import dataclass

from cofbot.spec import load_spec

G = 9.81
SUPPLY_AMPS, IDLE_AMPS, STALL_AMPS, STALL_NM = 5.0, 0.6, 8.0, 5.9  # 60 rpm motor on a 5 A supply
MIN_FLOW_GPS = 10.0  # unrestricted: twice the 5 g/s pour, leaving room for the pinch valve
MAX_WEAR = 0.15
MIN_HOT_MINUTES, MIN_HOT_C = 60.0, 85.0


@dataclass(frozen=True)
class Verdict:
    result: str  # PASS, CAUTION or FAIL
    summary: str
    advice: str


def _positive(**values: float) -> None:
    for name, v in values.items():
        if not (math.isfinite(v) and v > 0):
            raise ValueError(f"{name.replace('_', ' ')} must be a number above zero")


def grinder(arm_mm: float, pulls_kg: list[float]) -> Verdict:
    """Torque from a luggage scale pulled square to the crank."""
    if len(pulls_kg) < 3:
        raise ValueError("take at least three pulls")
    _positive(arm_length=arm_mm, **{f"pull_{i + 1}": p for i, p in enumerate(pulls_kg)})
    torque = max(pulls_kg) * G * arm_mm / 1000
    design = load_spec()["grinder"]["torque_design"]
    motor = STALL_NM * (SUPPLY_AMPS - IDLE_AMPS) / (STALL_AMPS - IDLE_AMPS)  # assumed motor curve
    text = f"Your grinder needs {torque:.1f} N·m. The design allows {design:.1f}, and the motor tops out near {motor:.1f}."
    if torque <= design:
        return Verdict("PASS", text, "Buy the motor in the parts list.")
    if torque <= motor:
        return Verdict("CAUTION", text, "It will grind but may jam on light roasts. Grind a little coarser or use a darker roast.")
    return Verdict("FAIL", text, "Do not buy this motor. Build the core robot and grind by hand, or pick a stronger motor first.")


def pump(before_g: float, after_g: float, seconds: float, hot_minutes: float, lowest_c: float, leaked: bool) -> Verdict:
    """Cold flow before and after an hour of hot water."""
    _positive(grams_before=before_g, seconds=seconds, minutes=hot_minutes, temperature=lowest_c)
    if not (math.isfinite(after_g) and after_g >= 0):
        raise ValueError("grams after must be zero or more")
    first, second = before_g / seconds, after_g / seconds
    wear = 1 - second / first
    text = f"Flow was {first:.1f} g/s before and {second:.1f} g/s after ({wear * 100:+.0f} % loss)."
    if leaked:
        return Verdict("FAIL", text + " It leaked.", "Return this pump. Do not use it near electronics.")
    if first < MIN_FLOW_GPS:
        return Verdict("FAIL", text, f"Too weak: the robot needs {MIN_FLOW_GPS:.0f} g/s with nothing restricting it.")
    if wear > MAX_WEAR:
        return Verdict("FAIL", text, "Hot water damaged it. Get a pump with a written 100 °C liquid rating.")
    if hot_minutes < MIN_HOT_MINUTES or lowest_c < MIN_HOT_C:
        return Verdict("CAUTION", text, f"Good so far, but run it for {MIN_HOT_MINUTES:.0f} minutes without dropping below {MIN_HOT_C:.0f} °C.")
    return Verdict("PASS", text, "This pump is fit for the robot.")
