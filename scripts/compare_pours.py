"""Does the bed care how the spout moves? Compare pour patterns over the
model's uncertain assumptions (how far water spreads sideways, bed permeability,
bloom size) instead of at one flattering setting.
"""

from __future__ import annotations

import itertools

import numpy as np

from cofbot.sim.extraction import BedConfig, PourPlan, simulate_pour
from cofbot.spec import save_result

SPREAD = ((3.0, 4.0), (5.0, 2.0), (7.0, 1.0), (10.0, 0.5))  # (sigma mm, time s)
BLOOM = (40.0, 60.0)
CONDUCTIVITY = (0.12, 0.17, 0.24)


def main() -> None:
    rows = {}
    for pattern in ("center", "sweep", "spiral"):
        runs = []
        for (sig, tau), bloom, k in itertools.product(SPREAD, BLOOM, CONDUCTIVITY):
            runs.append(simulate_pour(PourPlan(pattern=pattern, bloom=bloom, period=4.0 if pattern == "sweep" else 6.0),
                                      BedConfig(spread_sigma=sig, level_time=tau, conductivity=k), dt=0.15))
        rows[pattern] = {key: {"mean": round(float(np.mean([r[key] for r in runs])), 2),
                               "worst": round(float((np.min if key == "extraction_pct" else np.max)([r[key] for r in runs])), 2)}
                         for key in ("extraction_pct", "column_spread_pct", "dry_after_bloom_pct")}
        print(pattern, rows[pattern])
    save_result("pour_patterns", {"cases_per_pattern": len(SPREAD) * len(BLOOM) * len(CONDUCTIVITY), "patterns": rows})


if __name__ == "__main__":
    main()
