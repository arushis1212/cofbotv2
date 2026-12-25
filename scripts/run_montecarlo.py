"""Many simulated brews with randomly varied parts, all run by the real firmware."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import numpy as np

from cofbot.sim.plant import Scenario, run
from cofbot.spec import save_result

BREWS = 200
RANGES = {  # uniform ranges; wide on purpose because cheap parts vary
    "torque": (0.8, 3.0), "revs_per_gram": (2.4, 3.6), "pump_health": (0.7, 1.2), "restrictor": (0.6, 1.6),
    "kettle_watts": (1000, 1800), "kettle_g": (550, 1000), "conductivity": (0.11, 0.26), "probe_offset_c": (-0.5, 0.5),
    "dripper_g": (127, 135), "cup_g": (100, 480),
}


def scenario(seed: int) -> Scenario:
    rng = np.random.default_rng(10_000 + seed)
    return Scenario(seed=seed, scale_gain=tuple(rng.normal(1, 0.003, 2)), servo_offset_deg=tuple(rng.uniform(-3, 3, 2)),
                    **{k: float(rng.uniform(*v)) for k, v in RANGES.items()})


def brew(seed: int) -> dict:
    r = run(scenario(seed), after_s=5)
    return {k: v for k, v in r.items() if k != "durations"} | {"ratio": r["water_in_g"] / max(r["grounds_g"], 1e-6)}


def main() -> None:
    with ProcessPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(brew, range(BREWS), chunksize=5))
    good = [r for r in rows if r["state"] == "done"]
    faults = sorted(r["fault"] for r in rows if r["state"] != "done")
    stats = {}
    for key in ("grounds_g", "water_in_g", "ratio", "water_mean_c", "extraction_pct", "tds_pct", "time_s", "spill_g", "max_kettle_c"):
        v = np.array([r[key] for r in good])
        stats[key] = {n: round(float(x), 3) for n, x in
                      (("p5", np.percentile(v, 5)), ("median", np.median(v)), ("p95", np.percentile(v, 95)), ("min", v.min()), ("max", v.max()))}
        print(f"{key:15}", stats[key])
    print(f"{len(good)}/{BREWS} finished; faults: {faults}")
    save_result("montecarlo", {"brews": BREWS, "finished": len(good), "faults": faults, "ranges": {k: list(v) for k, v in RANGES.items()},
                               "stats": stats, "in_18_22_pct": sum(18 <= r["extraction_pct"] <= 22 for r in good)})


if __name__ == "__main__":
    main()
