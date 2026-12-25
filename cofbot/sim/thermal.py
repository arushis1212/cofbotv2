"""Kettle, tubing and boiling-margin models."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

CP_WATER = 4.186  # J/g/K
AMBIENT = 22.0


def boiling_point(altitude_m: float) -> float:
    """Water boiling point (C) from the standard atmosphere."""
    return saturation_temp(atmospheric_pressure(altitude_m))


def atmospheric_pressure(altitude_m: float) -> float:
    """kPa, ISA troposphere."""
    return 101.325 * (1 - 2.25577e-5 * altitude_m) ** 5.25588


def vapor_pressure(temp_c: float) -> float:
    """kPa, Antoine equation (1-100 C)."""
    return 10 ** (8.07131 - 1730.63 / (233.426 + temp_c)) * 0.133322


def saturation_temp(kpa: float) -> float:
    return 1730.63 / (8.07131 - math.log10(kpa / 0.133322)) - 233.426


@dataclass(frozen=True)
class Kettle:
    """Water + steel lump heated by an element with its own heat capacity."""

    water_g: float = 700.0
    temp: float = AMBIENT
    element_temp: float = AMBIENT
    watts: float = 1500.0
    shell_jk: float = 200.0
    element_jk: float = 90.0
    element_wk: float = 28.0
    loss_wk: float = 0.9
    boil_c: float = 100.0

    def step(self, dt: float, on: bool, draw_g: float = 0.0, return_g: float = 0.0, return_c: float = 0.0) -> Kettle:
        to_water = self.element_wk * (self.element_temp - self.temp)
        element = self.element_temp + dt * ((self.watts if on else 0.0) - to_water) / self.element_jk
        water = max(self.water_g - draw_g + return_g, 1.0)
        cap = water * CP_WATER + self.shell_jk
        heat = dt * (to_water - self.loss_wk * (self.temp - AMBIENT)) + return_g * CP_WATER * (return_c - self.temp)
        return replace(self, water_g=water, temp=min(self.temp + heat / cap, self.boil_c), element_temp=element)


def tube_ua_per_m(id_mm: float, od_mm: float, k: float = 0.2, h_out: float = 15.0) -> float:
    """W/m/K from water to room through a silicone tube wall."""
    wall = math.log(od_mm / id_mm) / (2 * math.pi * k)
    film = 1 / (h_out * math.pi * od_mm / 1000)
    return 1 / (wall + film)


def tube_outlet_temp(t_in: float, flow_gps: float, length_m: float, id_mm: float = 4.0, od_mm: float = 6.0) -> float:
    """Steady outlet temperature of a warm tube."""
    ntu = tube_ua_per_m(id_mm, od_mm) * length_m / (max(flow_gps, 1e-3) * CP_WATER)
    return AMBIENT + (t_in - AMBIENT) * math.exp(-ntu)


def suction_margin(temp_c: float, altitude_m: float, lift_mm: float, friction_kpa: float) -> float:
    """kPa between the lowest suction-line pressure and boiling. Must be > 0."""
    static = 0.962 * 9.81 * lift_mm / 1000
    return atmospheric_pressure(altitude_m) - static - friction_kpa - vapor_pressure(temp_c)


def wall_temperature(inner_c: float, thickness_mm: float, k: float, h_in: float, h_out: float) -> tuple[float, float]:
    """Hot-face and cold-face temperature of a flat wall at steady state."""
    r_in, r_wall, r_out = 1 / h_in, thickness_mm / 1000 / k, 1 / h_out
    q = (inner_c - AMBIENT) / (r_in + r_wall + r_out)
    return inner_c - q * r_in, AMBIENT + q * r_out
