"""Pour-over bed: wetting, drainage and two-population extraction.

The cone is split into vertical columns, each into layers. Solubles come from a
fast pool (broken surface cells) and a slow pool (grain interiors), the split
used by Moroney et al. Rate constants and permeability are CALIBRATED so a 1:16
brew lands near 20 % extraction in about three minutes. Use this model to rank
pour strategies, not to predict the taste or strength of a real cup.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from cofbot.sim.thermal import AMBIENT, CP_WATER

C_SAT = 0.212  # g/ml, value used by Cameron et al. and arXiv:2206.12373
FAST_FRACTION, SLOW_FRACTION = 0.155, 0.145  # sums to 30 % soluble mass
K_FAST, K_SLOW = 1 / 16.0, 1 / 330.0  # 1/s at 93 C (calibrated)
TEMP_COEFF = 0.012  # 1/K (assumed)
RETENTION = 2.0  # g water held per g coffee
BED_RADIUS, BED_DEPTH = 32.0, 55.0  # mm, 20 g settled in a 60-degree cone


@dataclass(frozen=True)
class BedConfig:
    dose: float = 20.0
    conductivity: float = 0.17  # mm/s under unit gradient (calibrated)
    paper_depth: float = 22.0  # mm of bed with the same resistance as the filter
    jet_sigma: float = 7.0  # mm, splash footprint
    level_time: float = 1.0  # s for free water to spread to its neighbours
    spread_sigma: float = 7.0  # mm
    layers: int = 5
    pitch: float = 9.0


class BrewBed:
    """Mutable simulation state; one instance per simulated brew."""

    def __init__(self, cfg: BedConfig = BedConfig()):
        self.cfg = cfg
        axis = np.arange(-4, 5) * cfg.pitch
        gx, gy = np.meshgrid(axis, axis)
        gx = gx + (np.arange(9) % 2)[:, None] * cfg.pitch / 2
        gy = gy * math.sqrt(3) / 2
        keep = np.hypot(gx, gy) < BED_RADIUS - 2
        self.x, self.y = gx[keep], gy[keep]
        self.depth = np.maximum(BED_DEPTH * (1 - np.hypot(self.x, self.y) / BED_RADIUS), 6.0)
        self.dose = cfg.dose * self.depth / self.depth.sum()
        n, m = len(self.x), cfg.layers
        self.area = math.pi * BED_RADIUS**2 / n
        self.layer_dose = np.repeat(self.dose[:, None] / m, m, axis=1)
        self.fast = self.layer_dose * FAST_FRACTION
        self.slow = self.layer_dose * SLOW_FRACTION
        self.held = np.zeros(n)
        self.pond = np.zeros(n)
        self.solute = np.zeros((n, m))  # dissolved g per layer (conserved quantity)
        gap2 = (self.x[:, None] - self.x) ** 2 + (self.y[:, None] - self.y) ** 2
        kernel = np.exp(-gap2 / (2 * cfg.spread_sigma**2))
        self.spread = kernel / kernel.sum(axis=0)  # columns sum to 1: conserves water
        self.temp = AMBIENT
        self.wall_temp = AMBIENT
        self.out_water = self.out_solids = self.in_water = 0.0
        self.clog = 1.0

    @property
    def bed_water(self) -> float:
        return float(self.held.sum() + self.pond.sum())

    @property
    def dry_fraction(self) -> float:
        """Share of the dose that has received under a quarter of its water."""
        return float(self.dose[self.held < 0.25 * RETENTION * self.dose].sum() / self.cfg.dose)

    def step(self, dt: float, xy, flow_gps: float, water_c: float) -> float:
        """Advance one step; returns grams of beverage leaving the filter."""
        added = flow_gps * dt
        self._heat(dt, added, water_c)
        if added > 0:
            w = np.exp(-((self.x - xy[0]) ** 2 + (self.y - xy[1]) ** 2) / (2 * self.cfg.jet_sigma**2)) + 1e-12
            self.pond += added * w / w.sum()
            self.in_water += added
        self.pond += (self.spread @ self.pond - self.pond) * (1 - math.exp(-dt / self.cfg.level_time))
        cap = RETENTION * self.dose
        head = self.pond / self.area * 1000  # mm
        flux = self.cfg.conductivity * self.clog * (head + self.depth) / (self.depth + self.cfg.paper_depth)
        moved = np.minimum(self.pond, flux * self.area / 1000 * dt * 4.0)
        self.pond -= moved
        absorbed = np.minimum(cap - self.held, moved)
        self.held += absorbed
        drain = moved - absorbed
        solids = self._extract(dt, drain, cap)
        self.out_water += float(drain.sum())
        self.out_solids += solids
        return float(drain.sum()) + solids

    def _heat(self, dt: float, added: float, water_c: float) -> None:
        cap = (self.bed_water + added) * CP_WATER + self.cfg.dose * 1.6
        q = added * CP_WATER * (water_c - self.temp)
        wall = 0.9 * (self.temp - self.wall_temp) * dt
        evap = 0.22 * max(self.temp - AMBIENT, 0) * dt
        self.temp += (q - wall - evap) / cap
        self.wall_temp += (wall - 0.25 * (self.wall_temp - AMBIENT) * dt) / 150.0

    def _extract(self, dt: float, drain: np.ndarray, cap: np.ndarray) -> float:
        wet = np.clip(self.held / cap, 0, 1)[:, None]
        vol = np.maximum(self.held / self.cfg.layers, 1e-6)
        conc = np.where(self.held[:, None] > 1e-3, self.solute / vol[:, None], 0.0)
        rate = math.exp(TEMP_COEFF * (self.temp - 93.0)) * dt * wet * np.clip(1 - conc / C_SAT, 0, 1)
        d_fast = self.fast * (1 - np.exp(-K_FAST * rate))
        d_slow = self.slow * (1 - np.exp(-K_SLOW * rate))
        self.fast -= d_fast
        self.slow -= d_slow
        upstream = np.zeros_like(vol)
        for i in range(self.cfg.layers):
            total = self.solute[:, i] + upstream * drain + d_fast[:, i] + d_slow[:, i]
            conc_out = total / (vol + drain)
            self.solute[:, i] = conc_out * vol
            upstream = conc_out
        return float((upstream * drain).sum())

    def report(self) -> dict[str, float]:
        beverage = self.out_water + self.out_solids
        left = (self.fast + self.slow).sum(axis=1)
        ey = (self.dose * (FAST_FRACTION + SLOW_FRACTION) - left) / self.dose
        mean = float(np.average(ey, weights=self.dose))
        spread = float(np.sqrt(np.average((ey - mean) ** 2, weights=self.dose)))
        return {
            "beverage_g": beverage,
            "tds_pct": 100 * self.out_solids / max(beverage, 1e-9),
            "extraction_pct": 100 * self.out_solids / self.cfg.dose,
            "column_spread_pct": 100 * spread,
        }


def spiral(phase: float, radius: float, turns: float = 3.0) -> tuple[float, float]:
    """Equal-area out-and-back spiral; phase runs 0..1."""
    p = phase % 1.0
    r = radius * math.sqrt(2 * p if p < 0.5 else 2 * (1 - p))
    a = 2 * math.pi * turns * phase
    return r * math.cos(a), r * math.sin(a)


def sweep(phase: float, radius: float, pivot_radius: float = 90.0) -> tuple[float, float]:
    """Constant-speed back-and-forth arc across the bed from a single swing arm."""
    p = phase % 1.0
    s = radius * (4 * p - 1 if p < 0.5 else 3 - 4 * p)
    a = s / pivot_radius
    return pivot_radius * math.sin(a), pivot_radius * (1 - math.cos(a))


PATTERNS = {"spiral": spiral, "sweep": sweep, "center": lambda phase, radius: (0.0, 0.0)}


@dataclass(frozen=True)
class PourPlan:
    water: float = 320.0
    bloom: float = 60.0
    bloom_time: float = 45.0
    pulses: int = 3
    flow: float = 5.0
    temp: float = 94.0
    pattern: str = "spiral"
    radius: float = 22.0
    period: float = 9.0


def simulate_pour(plan: PourPlan = PourPlan(), cfg: BedConfig = BedConfig(), dt: float = 0.1) -> dict[str, float]:
    """Open-loop reference brew used for strategy comparisons."""
    bed = BrewBed(cfg)
    targets = [plan.bloom + (plan.water - plan.bloom) * i / plan.pulses for i in range(plan.pulses + 1)]
    t, stage, dry_after_bloom, peak_temp, idle, max_water = 0.0, 0, 1.0, 0.0, 0.0, 0.0
    while t < 600:
        ready = stage == 0 or (t >= plan.bloom_time and (bed.in_water > targets[stage - 1] + 0.5 or bed.pond.sum() < 25))
        pouring = stage < len(targets) and ready and bed.in_water < targets[stage]
        xy = PATTERNS[plan.pattern](t / plan.period, plan.radius)
        out = bed.step(dt, xy, plan.flow if pouring else 0.0, plan.temp)
        if stage < len(targets) and bed.in_water >= targets[stage]:
            stage += 1
        if t < plan.bloom_time:
            dry_after_bloom = bed.dry_fraction
        peak_temp = max(peak_temp, bed.temp)
        max_water = max(max_water, bed.bed_water)
        t += dt
        idle = idle + dt if stage == len(targets) and out / dt < 0.1 else 0.0
        if idle > 3:
            break
    return {**bed.report(), "time_s": t, "dry_after_bloom_pct": 100 * dry_after_bloom,
            "peak_slurry_c": peak_temp, "max_bed_water_g": max_water}
