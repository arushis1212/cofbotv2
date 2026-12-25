"""Iced drinks on the simulated machine: milk bottle, ice, jar and a person.

The person follows the robot's prompts with human delays, overshoots a little,
and can be told to forget things.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from cofbot.sim.firmware import PROMPTS, Controller, Settings, drink_settings
from cofbot.sim.plant import DT, Plant, Scenario, run
from cofbot.spec import load_spec

MILK_RHO, MILK_MU = 1033.0, 3.0e-3  # kg/m3, Pa s near 5 C (viscosity is an estimate)
MELT_J, CP = 334.0, 4.1
JAR_BRIM_ML = 473.0
LID_G, SYRUP_G, MATCHA_G = 130.0, 18.0, 4.0
SPEC = load_spec()


def milk_flow(bottle_g: float, tube_mm: float = 200.0, bore_mm: float = 4.0) -> float:
    """Gravity flow (g/s) from the hanging bottle through the open valve."""
    if bottle_g <= 0:
        return 0.0
    c = SPEC["iced"]
    level = bottle_g / MILK_RHO / (math.pi / 4 * (c["bottle_diameter"] / 1000) ** 2)  # g -> 1e-3 kg, so this is mm
    head = (c["bottle_tip_z"] - 140.0 + level) / 1000
    d, length = bore_mm / 1000, tube_mm / 1000
    laminar = 128 * MILK_MU * length / (math.pi * d**4)
    minor = 3.0 * MILK_RHO / 2 / (math.pi / 4 * d**2) ** 2
    q = (-laminar + math.sqrt(laminar**2 + 4 * minor * MILK_RHO * 9.81 * head)) / (2 * minor)
    return q * MILK_RHO * 1000


def settle(parts: list[tuple[float, float]], ice_g: float) -> tuple[float, float]:
    """Melted ice (g) and final temperature after mixing (mass, temp) liquids with ice at 0 C."""
    if sum(m for m, _ in parts) <= 0:
        return 0.0, 0.0
    heat = sum(m * CP * t for m, t in parts)
    melted = min(heat / MELT_J, ice_g)
    return melted, (heat - melted * MELT_J) / (CP * (sum(m for m, _ in parts) + melted))


@dataclass(frozen=True)
class Kitchen:
    """How the drink is set up and what goes wrong."""

    drink: str
    auto_milk: bool = True
    auto_whisk: bool = True
    bottle_g: float | None = None  # None: filled to the recipe line
    kettle_start_c: float = 22.0
    delay_s: float = 5.0
    valve_stuck_open: bool = False
    dripper_left_on: bool = False
    forgets_lid_once: bool = False
    forgets_dripper_once: bool = False
    pulls_jar_during_milk: bool = False
    walks_away: bool = False
    adds_cold_water: bool = True
    presses_early_g: float | None = None  # "that is enough" before the ice target
    grabs_jar_early: bool = False


class DrinkPlant(Plant):
    def __init__(self, sc: Scenario, kitchen: Kitchen):
        super().__init__(sc)
        self.k = kitchen
        matcha = kitchen.drink == "matcha_latte"
        self.dripper_on = matcha and not kitchen.auto_whisk or kitchen.dripper_left_on
        self.lid_on = matcha and kitchen.auto_whisk
        self.dry = SYRUP_G + MATCHA_G if matcha else 0.0
        recipe = SPEC["drinks"]["matcha" if matcha else "latte"]
        self.loaded = recipe["bottle_fill"] if kitchen.bottle_g is None else kitchen.bottle_g
        self.bottle, self.in_tube, self.ice, self.milk = self.loaded, 0.0, 0.0, 0.0
        self.whisked = self.waited = self.milk_on_lid = 0.0
        self.prompt, self.jar_away, self.forgot, self.cooled = "none", False, False, False
        self.kettle = type(self.kettle)(**{**self.kettle.__dict__, "temp": kitchen.kettle_start_c, "element_temp": kitchen.kettle_start_c})
        self.heard_reached = False
        self._weigh()

    # --- machine side
    def step(self, out, plug_action: int) -> None:
        opened = bool(out.valve_open) or (self.k.valve_stuck_open and self.milk > 5)
        flow = milk_flow(self.bottle) if opened and self.k.auto_milk else 0.0
        self.bottle -= flow * DT
        self.in_tube += flow * DT
        landed = self.in_tube * DT / 0.5
        self.in_tube -= landed
        if self.jar_away:
            self.spill += landed
        elif self.lid_on:
            self.milk_on_lid += landed
        else:
            self.milk += landed
        self.whisked += DT if out.whisk > 0.2 and self.lid_on and not self.jar_away else 0.0
        self.whisk_spinning = out.whisk > 0
        super().step(out, plug_action)

    def _brew(self, to_bed: float, at: np.ndarray) -> None:
        if self.k.drink != "matcha_latte":
            return super()._brew(to_bed, at)
        if not to_bed:
            return
        self.bed_in += to_bed
        self.bed_heat += to_bed * self.arm_tube_c
        aim = np.array(SPEC["iced"]["funnel_xy"]) if self.lid_on else np.zeros(2)
        if np.hypot(*(at - aim)) < (18 if self.lid_on else 40) and not self.jar_away:
            self.cup_liquid += to_bed
        else:
            self.spill += to_bed

    def _weigh(self) -> None:
        if not hasattr(self, "dripper_on"):
            return
        water = self.bed.bed_water - self.bed.out_solids if self.bed else 0.0
        bed = (self.sc.dripper_g if self.dripper_on else 0.0) + self.grounds + water + self.jet * self.dripper_on
        cup = 0.0
        if not self.jar_away and self.cup_present:
            cup = self.sc.cup_g + self.dry + self.cup_liquid + self.ice + self.milk + self.milk_on_lid + (LID_G if self.lid_on else 0.0)
        shake = 1.5 if getattr(self, "whisk_spinning", False) else 0.06
        self.reading = [bed + self.drift[0] * self.t + self.rng.normal(0, 0.06), cup + self.drift[1] * self.t + self.rng.normal(0, shake)]

    # --- human side
    def person(self, out) -> bool:
        now = PROMPTS[out.prompt]
        if now != self.prompt:
            self.prompt, self.waited, self.heard_reached = now, 0.0, False
        self.waited += DT
        if self.k.grabs_jar_early and self.whisked >= 19.9 and now == "none" and self.lid_on:
            self.jar_away = True
        self.heard_reached |= out.beep == 4
        if self.k.pulls_jar_during_milk and self.milk > 40:
            self.jar_away = True
        if self.k.walks_away or now in ("none", "wash_up") or self.waited < self.k.delay_s:
            return False
        return getattr(self, f"_{now}")()

    def _tick(self, every: float) -> bool:
        return round(self.waited / DT) % round(every / DT) == 0

    def _add_ice(self) -> bool:
        if not self.heard_reached and self._tick(1.0):
            self.ice += self.rng.uniform(12, 22)  # one cube
        return self.k.presses_early_g is not None and self.ice >= self.k.presses_early_g

    def _add_milk(self) -> bool:
        if not self.heard_reached:
            self.milk += 12 * DT  # hand pour; stops one tick after the beep
        return False

    def _add_cold_water(self) -> bool:
        if self.k.adds_cold_water and not self.cooled:
            self.cooled = True
            m, cold = self.kettle.water_g, 200.0
            self.kettle = type(self.kettle)(**{**self.kettle.__dict__, "water_g": m + cold, "temp": (self.kettle.temp * m + 15 * cold) / (m + cold)})
        return self.waited > self.k.delay_s + 3 and self._tick(2.0)

    def _fit_dripper(self) -> bool:
        if self.k.forgets_dripper_once and not self.forgot:
            self.forgot = True
            self.waited = 0.0
            return True
        self.dripper_on = True
        return self.waited > self.k.delay_s + 1 and self._tick(2.0)

    def _whisk_by_hand(self) -> bool:
        self.jar_away = self.waited < self.k.delay_s + 25
        self.whisked = 20.0
        return not self.jar_away and self.waited > self.k.delay_s + 26 and self._tick(2.0)

    def _lift_lid(self) -> bool:
        if self.k.forgets_lid_once and not self.forgot:
            self.forgot = True
            self.waited = 0.0
            return True
        self.jar_away = self.waited < self.k.delay_s + 6
        self.lid_on = False
        return not self.jar_away and self.waited > self.k.delay_s + 7 and self._tick(2.0)


def make(kitchen: Kitchen, sc: Scenario | None = None, settings: Settings | None = None, trace: bool = False) -> dict:
    """Make one iced drink from start press to finished glass."""
    sc = sc or Scenario(cup_g=SPEC["iced"]["jar_mass"], beans_g=30.0)
    settings = settings or drink_settings(kitchen.drink, kitchen.auto_milk, kitchen.auto_whisk)
    plant = DrinkPlant(sc, kitchen)
    r = run(sc, limit_s=2700, ctl=Controller(settings), plant=plant, trace=trace, after_s=60)
    hot_c = 60.0 if kitchen.drink == "matcha_latte" else 75.0  # cooled by jar, lid and air (estimates)
    milk_c = 7.0
    melted, final_c = settle([(plant.cup_liquid + plant.dry, hot_c), (plant.milk, milk_c)], plant.ice)
    liquid = plant.cup_liquid + plant.dry + plant.milk + melted
    solids = plant.bed.out_solids if plant.bed else 0.0
    return {**r, "ice_g": plant.ice, "milk_g": plant.milk, "hot_g": plant.cup_liquid, "whisk_s": plant.whisked, "milk_on_lid_g": plant.milk_on_lid,
            "bottle_left_g": plant.bottle, "ice_left_g": plant.ice - melted, "drink_c": final_c, "liquid_g": liquid,
            "fill_ml": liquid + (plant.ice - melted) / 0.917, "coffee_solids_g": solids, "coffee_strength_pct": 100 * solids / liquid if liquid else 0.0,
            "valve_open_at_end": bool(plant.bottle < plant.loaded and plant.in_tube > 0.5)}
