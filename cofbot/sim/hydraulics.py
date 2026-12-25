"""Pump, tube friction and free-jet models at about 95 C."""

from __future__ import annotations

import math

from cofbot.spec import load_spec

RHO = 962.0  # kg/m3
MU = 3.0e-4  # Pa s
SIGMA = 0.0599  # N/m


def velocity(flow_gps: float, d_mm: float) -> float:
    return flow_gps / 1000 / RHO / (math.pi / 4 * (d_mm / 1000) ** 2)


def reynolds(flow_gps: float, d_mm: float) -> float:
    return RHO * velocity(flow_gps, d_mm) * d_mm / 1000 / MU


def friction_kpa(flow_gps: float, d_mm: float, length_mm: float) -> float:
    if flow_gps <= 0:
        return 0.0
    re, v = reynolds(flow_gps, d_mm), velocity(flow_gps, d_mm)
    f = 64 / re if re < 2300 else 0.316 / re**0.25
    return f * length_mm / d_mm * 0.5 * RHO * v * v / 1000


def pump_flow(duty: float, head_mm: float, restrictor_scale: float = 1.0, health: float = 1.0) -> float:
    """Steady flow (g/s) of a DC diaphragm pump through the restrictor and tube.

    Linear pump line Q = Q0 (u - dP/Pmax). The adjustable pinch restrictor is a
    square-law loss that turns the usable range into about 30-80 % duty.
    """
    w = load_spec()["water"]
    q0, pmax = w["pump_free_flow"] * health, w["pump_max_kpa"]
    k = w["restrictor_kpa_at_5gps"] / 25 * restrictor_scale
    static = RHO * 9.81 * head_mm / 1e6

    def excess(q: float) -> float:
        loss = static + k * q * q + friction_kpa(q, w["tube_id"], w["tube_length"])
        return q0 * (duty - loss / pmax) - q

    if excess(0.0) <= 0:
        return 0.0
    lo, hi = 0.0, q0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if excess(mid) > 0 else (lo, mid)
    return lo


def jet_state(flow_gps: float, d_mm: float, fall_mm: float) -> dict[str, float]:
    """Impact speed, thinned diameter and Rayleigh-Plateau breakup length."""
    v0 = velocity(flow_gps, d_mm)
    v = math.sqrt(v0**2 + 2 * 9.81 * fall_mm / 1000)
    we = RHO * v0**2 * d_mm / 1000 / SIGMA
    oh = MU / math.sqrt(RHO * SIGMA * d_mm / 1000)
    return {
        "exit_mps": v0,
        "impact_mps": v,
        "impact_diameter_mm": d_mm * math.sqrt(v0 / v),
        "breakup_mm": 19.5 * math.sqrt(we) * (1 + 3 * oh) ** 0.85 * d_mm,
        "force_gf": flow_gps / 1000 * v / 9.81 * 1000,
    }
