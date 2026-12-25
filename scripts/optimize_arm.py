"""Search five-bar link sizes for the smallest worst-case nozzle error.

Constraints: covers the pour disc, reaches the purge funnel, stays away from
singularities and the column, and clears falling grounds when parked.
"""

from __future__ import annotations

import itertools

import numpy as np

from cofbot.sim import kinematics as k
from cofbot.spec import load_spec, save_result

SERVO_ERR_DEG = 1.5  # assumed: deadband (5 us = 0.45 deg) plus gear lash
MIN_TRANSMISSION, MAX_TRANSMISSION = 35.0, 145.0
GROUNDS_RADIUS = 22.0


def evaluate(arm: k.Arm, purge, radius: float):
    spec = load_spec()
    front = spec["envelope"]["column_y_front"]
    half_w = spec["arm"]["link_width"] / 2
    pts = k.disc_grid(radius, rings=3, spokes=16)
    try:
        path = np.vstack([pts, np.linspace(pts[0], purge, 12)])
        q = np.unwrap(np.array([k.inverse(arm, p) for p in path]), axis=0)
        el = np.array([k.elbows(arm, a) for a in q])
        mu = [k.transmission_angle(arm, p) for p in path]
        err = max(k.worst_error(arm, p, SERVO_ERR_DEG) for p in pts)
        consistent = all(np.hypot(*(k.forward(arm, a) - p)) < 1e-6 for a, p in zip(q, path))
    except k.Unreachable:
        return None
    if not consistent or min(mu) < MIN_TRANSMISSION or max(mu) > MAX_TRANSMISSION:
        return None
    if el[:, :, 1].max() > front - half_w - 1:
        return None
    travel = np.degrees(np.ptp(q, axis=0)).max()
    if travel > 150:
        return None
    clear = min(k.segment_distance((0, 0), a, b) for a, b in k.link_segments(arm, purge)) - half_w
    if clear < GROUNDS_RADIUS:
        return None
    return {"error_mm": err, "travel_deg": travel, "min_mu": min(mu), "max_mu": max(mu), "park_clearance": clear}


def main() -> None:
    spec = load_spec()["arm"]
    best = []
    for s, y, l1, l2 in itertools.product(range(20, 45, 4), (72, 76, 80), range(42, 65, 2), range(58, 91, 4)):
        arm = k.Arm(s, y, l1, l2)
        r = evaluate(arm, spec["purge_xy"], spec["pour_radius_max"])
        if r:
            best.append((r["error_mm"], (s, y, l1, l2), r))
    best.sort(key=lambda b: b[0])
    print(f"{len(best)} feasible designs")
    for b in best[:6]:
        print(b[1], {k_: round(float(v), 2) for k_, v in b[2].items()})
    if best:
        save_result("arm_optimization", {
            "feasible_designs": len(best),
            "assumed_servo_error_deg": SERVO_ERR_DEG,
            "best": {"servo_spacing": best[0][1][0], "servo_y": best[0][1][1], "proximal": best[0][1][2],
                     "distal": best[0][1][3], **{k_: round(float(v), 3) for k_, v in best[0][2].items()}},
        })


if __name__ == "__main__":
    main()
