"""Closed-form checks: heat at the printed parts, boiling margin, jet, tipping, print mass."""

from __future__ import annotations

import math

import cadquery as cq
import numpy as np

from cofbot.cad import assembly, bought
from cofbot.sim import hydraulics as h
from cofbot.sim import thermal as th
from cofbot.spec import load_spec, save_result

SPEC = load_spec()
DENSITY = {"PETG": 1.27, "ASA": 1.07}
HDT = {"PETG": 68.0, "ASA": 90.0}  # Prusament PETG at 0.45 MPa; AnyCubic ASA datasheet
WALL_MM, INFILL, FLOW_MM3_S = 1.6, 0.20, 9.0
BOUGHT_G = {"pump": 130, "servo_left": 14, "servo_right": 14, "cell_cup": 30, "cell_dripper": 30, "dripper": 130,
            "grinder_body": 330, "crank": 60, "motor": 380, "coupling": 25}


def print_estimate(part) -> dict:
    v, a = part.solid.val().Volume(), part.solid.val().Area()
    shell = min(v, a * WALL_MM * 0.9)
    plastic = shell + INFILL * (v - shell)
    return {"grams": plastic / 1000 * DENSITY[part.material] * part.qty, "hours": plastic * part.qty / FLOW_MM3_S / 3600}


SAND_G, SAND_AT = 900.0, cq.Vector(0, 35, 12)


def stability(with_grinder: bool, sand: bool = True) -> dict:
    items = [(SAND_G, SAND_AT)] if sand else []
    for p in assembly.all_parts():
        if p.kit == "core" and not (with_grinder and p.name == "cap") or p.kit == "grinder" and with_grinder:
            items.append((print_estimate(p)["grams"], p.solid.val().Center()))
    kit = {**bought.core(), **(bought.grinder_kit() if with_grinder else {})}
    items += [(BOUGHT_G[n], s.val().Center()) for n, s in kit.items() if n in BOUGHT_G]
    mass = sum(m for m, _ in items)
    x, y, z = (sum(m * getattr(c, a) for m, c in items) / mass for a in "xyz")
    e = SPEC["envelope"]
    edge = min(e["base_x"] / 2 - abs(x), y - e["base_y_front"], e["base_y_back"] - y)
    top = max(s.val().BoundingBox().zmax for s in kit.values()) if with_grinder else e["head_top_z"] + 4
    return {"mass_kg": mass / 1000, "height_mm": top, "cg_mm": [x, y, z], "tip_angle_deg": math.degrees(math.atan2(edge, z)),
            "push_at_top_to_tip_n": mass / 1000 * 9.81 * edge / top}


def main() -> None:
    w = SPEC["water"]
    parts = {p.name: {**print_estimate(p), "material": p.material, "kit": p.kit, "qty": p.qty} for p in assembly.all_parts()}
    tube_outer = th.AMBIENT + (95 - th.AMBIENT) * (1 / (15 * math.pi * 0.006)) * th.tube_ua_per_m(w["tube_id"], w["tube_od"])
    dripper_outer = th.wall_temperature(90, 2.5, 0.2, 200, 10)[1]
    hot = {"dripper_fork": dripper_outer, "distal_left": tube_outer, "distal_right": tube_outer, "funnel_arm": tube_outer, "pinch_valve": tube_outer}
    totals = {}
    for kit in ("core", "grinder"):
        for m in DENSITY:
            totals[f"{kit}_{m}_g"] = sum(p["grams"] for p in parts.values() if p["kit"] == kit and p["material"] == m)
        totals[f"{kit}_hours"] = sum(p["hours"] for p in parts.values() if p["kit"] == kit)
    result = {
        "print": totals, "parts": parts,
        "hot_parts": {n: {"surface_c": t, "petg_ok": t < HDT["PETG"] - 5, "asa_ok": t < HDT["ASA"], "material": parts[n]["material"]} for n, t in hot.items()},
        "boiling_margin_kpa": {f"{alt} m": th.suction_margin(min(95, th.boiling_point(alt) - 2.5), alt, 180, h.friction_kpa(5, 4, 500)) for alt in (0, 1000, 2000)},
        "jet_at_5gps": h.jet_state(5, w["tube_id"], 90), "duty_for_5gps": next(d for d in np.linspace(0.2, 1, 81) if h.pump_flow(d, 150) >= 5),
        "tube_loss_c": 95 - th.tube_outlet_temp(95, 5, w["tube_length"] / 1000),
        "stability_core": stability(False), "stability_full": stability(True), "stability_full_no_sand": stability(True, sand=False),
    }

    def tidy(v):
        if isinstance(v, dict):
            return {k: tidy(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [tidy(x) for x in v]
        if isinstance(v, (bool, np.bool_)):
            return bool(v)
        return round(float(v), 3) if isinstance(v, (float, np.floating)) else v

    result = tidy(result)
    for key, v in result.items():
        if key != "parts":
            print(key, v)
    save_result("bench", result)


if __name__ == "__main__":
    main()
