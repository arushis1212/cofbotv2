"""Simulated coffee robot: everything outside the microcontroller.

Runs the compiled firmware against models of the kettle, plug, pump, arm, bed,
grinder and scales, with noise, lag, part-to-part variation and injected faults.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from cofbot.sim import hydraulics
from cofbot.sim import kinematics as k
from cofbot.sim.extraction import BedConfig, BrewBed
from cofbot.sim.firmware import FAULTS, PROMPTS, STATES, Controller, Inputs, PlugLease, Settings
from cofbot.sim.thermal import AMBIENT, Kettle, boiling_point, tube_outlet_temp, tube_ua_per_m
from cofbot.spec import load_spec

DT = 0.05
# Tube of water losing heat to room: (water + silicone heat capacity) / UA per metre.
STAGNANT_TAU = (12.6 * 4.186 + 18.9 * 1.3) / tube_ua_per_m(4.0, 6.0)
DRY_LINE_ML = 14.0  # tube volume to fill before water reaches the nozzle


@dataclass(frozen=True)
class Scenario:
    """Part variation and faults. Times are seconds from the start press."""

    seed: int = 1
    settings: tuple[float, float, float, float, int] | None = None
    altitude_m: float = 0.0
    kettle_g: float = 700.0
    kettle_watts: float = 1500.0
    kettle_latched: bool = True
    beans_g: float = 30.0
    preground_g: float = 0.0
    torque: float = 1.6
    revs_per_gram: float = 3.0
    pump_health: float = 1.0
    restrictor: float = 1.0
    conductivity: float = 0.17
    clog: float = 1.0
    dripper_g: float = 131.0
    cup_g: float = 320.0
    scale_gain: tuple[float, float] = (1.0, 1.0)
    servo_offset_deg: tuple[float, float] = (0.0, 0.0)
    probe_offset_c: float = 0.0
    jam_at_rev: float = math.inf
    jam_clears: bool = True
    cup_removed_at_state: str = ""
    wifi_lost_at: float = math.inf
    mcu_dies_at: float = math.inf
    probe_fails_at: float = math.inf
    probe_stuck_at: float = math.inf
    scale_fails_at: float = math.inf
    tube_blocks_at_state: str = ""
    lid_open: bool = False
    stop_at: float = math.inf
    arm_stuck_over_bed: bool = False
    clock_start_ms: int = 1000


@dataclass
class Trace:
    t: list = field(default_factory=list)
    state: list = field(default_factory=list)
    water_c: list = field(default_factory=list)
    kettle_c: list = field(default_factory=list)
    nozzle_c: list = field(default_factory=list)
    slurry_c: list = field(default_factory=list)
    poured: list = field(default_factory=list)
    cup: list = field(default_factory=list)
    flow: list = field(default_factory=list)
    plug: list = field(default_factory=list)


class Plant:
    def __init__(self, sc: Scenario):
        self.sc, self.rng = sc, np.random.default_rng(sc.seed)
        self.arm, spec = k.Arm.from_spec(), load_spec()
        self.purge = np.array(spec["arm"]["purge_xy"])
        self.us_per_rad = spec["arm"]["servo_direction"] * (spec["arm"]["servo_us_max"] - spec["arm"]["servo_us_min"]) / math.radians(spec["arm"]["servo_deg_range"])
        from scripts.gen_config import joint_centers

        self.centers = joint_centers()
        self.boil = boiling_point(sc.altitude_m)
        self.kettle = Kettle(water_g=sc.kettle_g, watts=sc.kettle_watts, boil_c=self.boil)
        self.latched, self.boil_time = sc.kettle_latched, 0.0
        self.lease_left, self.probe, self.arm_tube_c = 0.0, AMBIENT, AMBIENT
        self.line_ml = self.flow = 0.0
        self.joint = k.inverse(self.arm, self.purge)
        self.beans, self.grounds, self.falling, self.revs, self.amps = sc.beans_g, sc.preground_g, 0.0, 0.0, 0.0
        self.jam_active, self.reverse_time = False, 0.0
        self.bed: BrewBed | None = None
        self.spill = self.bed_in = self.bed_heat = self.cup_liquid = self.jet = 0.0
        self.cup_present, self.blocked = True, False
        self.reading = [sc.dripper_g + sc.preground_g, sc.cup_g]
        self.drift = self.rng.normal(0, 0.05 / 60, 2)  # g/s creep
        self.stuck: float | None = None
        self.t = 0.0

    @property
    def plug_on(self) -> bool:
        return self.lease_left > 0

    def person(self, out) -> bool:
        """What a person does this tick; returns True when they press the button."""
        return False

    def drop_outputs(self, out) -> None:
        """A dead controller: pull-downs switch every motor off."""
        out.pump = out.grinder = out.whisk = 0.0

    def nozzle(self) -> np.ndarray:
        if self.sc.arm_stuck_over_bed:
            return np.zeros(2)
        q = self.joint + np.radians(self.sc.servo_offset_deg)
        return k.forward(self.arm, q)

    def step(self, out, plug_action: int) -> None:
        self.t += DT
        if self.t < self.sc.wifi_lost_at:
            if plug_action == 1:
                self.lease_left = PlugLease.LEASE_S
            elif plug_action == 2:
                self.lease_left = 0.0
        self.lease_left = max(self.lease_left - DT, 0.0)
        target = self.centers + (np.array([out.servo_left_us, out.servo_right_us]) - 1500) / self.us_per_rad
        limit = math.radians(500) * DT
        self.joint = self.joint + np.clip(target - self.joint, -limit, limit)
        self._water(out.pump)
        self._grind(out)
        if round(self.t / DT) % 2 == 0:
            self._weigh()

    def _water(self, duty: float) -> None:
        sc = self.sc
        wet = self.kettle.water_g > 60 and not self.blocked
        goal = hydraulics.pump_flow(duty, 150, sc.restrictor, sc.pump_health) if duty > 0.22 and wet else 0.0
        self.flow += (goal - self.flow) * min(DT / 0.25, 1)
        moved = self.flow * DT if self.flow > 0.02 else 0.0
        primed = self.line_ml >= DRY_LINE_ML
        self.line_ml = min(self.line_ml + moved, DRY_LINE_ML)
        source = self.kettle.temp
        hot = tube_outlet_temp(source, max(self.flow, 0.3), 1.1)
        self.arm_tube_c += (hot - self.arm_tube_c) * min(DT / 5.0, 1) if moved else (AMBIENT - self.arm_tube_c) * DT / STAGNANT_TAU
        self.probe += ((source - 0.5 if moved else AMBIENT + (self.probe - AMBIENT) * 0.99995) - self.probe) * DT / 4.0
        exits = moved if primed else 0.0
        at, returned, to_bed = self.nozzle(), 0.0, 0.0
        if exits:
            if np.hypot(*(at - self.purge)) < 17:
                returned = exits
            elif np.hypot(*at) < 50:
                to_bed = exits
            else:
                self.spill += exits
        on = self.plug_on and self.latched
        self.kettle = self.kettle.step(DT, on, moved, returned, self.arm_tube_c)
        self.boil_time = self.boil_time + DT if self.kettle.temp > self.boil - 0.2 else 0.0
        if self.boil_time > 20:
            self.latched = False  # the kettle's own steam switch
        self.jet = self.flow * 0.12 if to_bed else 0.0
        self._brew(to_bed, at)

    def _brew(self, to_bed: float, at: np.ndarray) -> None:
        if to_bed and self.bed is None:
            self.bed = BrewBed(BedConfig(dose=max(self.grounds, 1.0), conductivity=self.sc.conductivity))
            self.bed.clog = self.sc.clog
        if self.bed is None:
            return
        drained = self.bed.step(DT, at, to_bed / DT, self.arm_tube_c)
        self.bed_in += to_bed
        self.bed_heat += to_bed * self.arm_tube_c
        if self.cup_present:
            self.cup_liquid += drained
        else:
            self.spill += drained

    def _grind(self, out) -> None:
        sc = self.sc
        self.amps = 0.0
        if out.grinder == 0:
            self.falling *= 0.8
            return
        torque = sc.torque * self.rng.uniform(0.75, 1.25) if self.beans > 0 and out.grinder > 0 else 0.15
        if not self.jam_active and self.revs > sc.jam_at_rev:
            self.jam_active = True
        if self.jam_active and out.grinder > 0:
            torque = 9.0
        if self.jam_active and out.grinder < 0 and sc.jam_clears:
            self.reverse_time += DT
            if self.reverse_time > 0.5:
                self.jam_active, self.revs = False, -math.inf if math.isinf(sc.jam_at_rev) else self.revs - 1e6
        load = min(torque / 5.9, 1.0)
        self.amps = min(0.6 + 7.4 * load, 5.0)  # 5 A supply limit
        if out.grinder > 0:
            rps = 1.0 * (1 - load)
            self.revs += rps * DT
            ground = min(rps * DT / sc.revs_per_gram, self.beans)
            self.beans -= ground
            if out.shutter_open:
                self.falling += ground
        landed = self.falling * DT / 0.35
        self.falling -= landed
        self.grounds += landed

    def _weigh(self) -> None:
        sc = self.sc
        bed = sc.dripper_g + self.grounds + (self.bed.bed_water - self.bed.out_solids if self.bed else 0.0) + self.jet
        cup = (sc.cup_g + self.cup_liquid) if self.cup_present else 0.0
        noise = self.rng.normal(0, 0.06, 2)
        self.reading = [bed * sc.scale_gain[0] + self.drift[0] * self.t + noise[0],
                        cup * sc.scale_gain[1] + self.drift[1] * self.t + noise[1]]

    def inputs(self, ms: int, start: bool, stop: bool, press: bool = False) -> Inputs:
        sc, t = self.sc, self.t
        probe_ok = t < sc.probe_fails_at
        if t >= sc.probe_stuck_at:
            self.stuck = self.probe if self.stuck is None else self.stuck
        return Inputs(ms=ms, bed_g=self.reading[0], cup_g=self.reading[1], water_c=(self.probe if self.stuck is None else self.stuck) + sc.probe_offset_c if probe_ok else -127.0,
                      plug_w=sc.kettle_watts if self.plug_on and self.latched else 0.0, grind_a=self.amps, bed_ok=int(t < sc.scale_fails_at),
                      cup_ok=1, water_ok=int(probe_ok), plug_ok=int(t < sc.wifi_lost_at), plug_on=int(self.plug_on),
                      lid_closed=int(not sc.lid_open), start=int(start), stop=int(stop), next=int(press))


def run(sc: Scenario = Scenario(), limit_s: float = 1500.0, after_s: float = 40.0, trace: bool = False,
        ctl: Controller | None = None, plant: Plant | None = None) -> dict:
    """Brew once. Keeps simulating `after_s` past the end to prove it stays safe."""
    ctl = ctl or Controller(Settings(*sc.settings) if sc.settings else None)
    plug, plant = PlugLease(), plant or Plant(sc)
    press, prompts = False, []
    log, durations = Trace(), dict.fromkeys(STATES, 0.0)
    out, max_kettle, heat_after, end, state = None, 0.0, 0.0, None, "idle"
    for n in range(int(limit_s / DT)):
        t = n * DT
        if t < sc.mcu_dies_at:
            ms = (sc.clock_start_ms + round(n * DT * 1000)) % 2**32
            out = ctl.step(plant.inputs(ms, start=n == 20, stop=abs(t - sc.stop_at) < DT / 2, press=press))
            action = plug.update(ms, bool(out.heat), plant.plug_on and t < sc.wifi_lost_at)
        else:
            action = 0
            plant.drop_outputs(out)
        state = STATES[out.state]
        plant.step(out, action)
        press = plant.person(out)
        if PROMPTS[out.prompt] != (prompts[-1] if prompts else "none"):
            prompts.append(PROMPTS[out.prompt])
        durations[state] += DT
        if sc.cup_removed_at_state == state and durations[state] > 3:
            plant.cup_present = False
        if sc.tube_blocks_at_state == state and durations[state] > 2:
            plant.blocked = True
        max_kettle = max(max_kettle, plant.kettle.temp)
        finished = t > 1.1 and state in ("done", "fault") or t >= sc.mcu_dies_at
        if finished and end is None:
            end = t
        if end is not None:
            heat_after += DT * plant.plug_on
            if t > end + after_s:
                break
        if trace and n % 10 == 0:
            for key, v in (("t", t), ("state", state), ("water_c", plant.probe), ("kettle_c", plant.kettle.temp), ("nozzle_c", plant.arm_tube_c),
                           ("slurry_c", plant.bed.temp if plant.bed else math.nan), ("poured", plant.bed_in),
                           ("cup", plant.cup_liquid), ("flow", plant.flow), ("plug", plant.plug_on)):
                getattr(log, key).append(v)
    brew = plant.bed.report() if plant.bed else {}
    return {"state": state, "fault": FAULTS[out.fault], "time_s": end if end is not None else limit_s, "durations": durations,
            "grounds_g": plant.grounds, "dose_seen_g": out.dose_g, "water_in_g": plant.bed_in, "spill_g": plant.spill,
            "water_mean_c": plant.bed_heat / plant.bed_in if plant.bed_in else math.nan,
            "cup_g": plant.cup_liquid, "max_kettle_c": max_kettle, "plug_on_after_end_s": heat_after, "plug_on": plant.plug_on,
            "pump_after": out.pump, "grinder_after": out.grinder, "slow_drain": bool(out.slow_drain), "latched": plant.latched,
            "prompts": [p for p in prompts if p != "none"],
            **brew, **({"trace": log} if trace else {})}
