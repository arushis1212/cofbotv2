"""Total the bill of materials, using print mass from the CAD."""

from __future__ import annotations

import csv
import json

from cofbot.spec import RESULTS, ROOT, save_result

XBLOOM_USD = 599.0  # automatic pour-over machine with grinder, retail
PRICE_PER_KG = {"PETG": 14.99, "ASA": 30.0}
WASTE = 1.10


def main() -> None:
    grams = json.loads((RESULTS / "bench.json").read_text())["print"]
    rows = list(csv.DictReader((ROOT / "hardware" / "bom.csv").open()))
    plastic = {kit: sum(grams[f"{kit}_{m}_g"] / 1000 * PRICE_PER_KG[m] * WASTE for m in PRICE_PER_KG) for kit in ("core", "grinder")}
    used = {kit: sum(float(r["used_usd"] or 0) for r in rows if r["kit"] == kit) + plastic[kit] for kit in ("core", "grinder")}
    cart = {kit: sum(float(r["checkout_usd"]) for r in rows if r["kit"] == kit) for kit in ("core", "grinder")}
    owned = sum(float(r["used_usd"]) for r in rows if "skip if you own" in r["note"])
    guessed = sum(float(r["used_usd"]) for r in rows if r["basis"] == "estimate")
    result = {
        "parts_used_usd": {"core": used["core"], "grinder_kit": used["grinder"], "full": sum(used.values())},
        "first_order_usd": {"core": cart["core"], "full": sum(cart.values())},
        "printed_plastic_usd": plastic, "already_owned_saving_usd": owned, "estimated_share_usd": guessed,
        "full_vs_xbloom_pct": 100 * sum(used.values()) / XBLOOM_USD,
    }
    result = {k: ({a: round(b, 2) for a, b in v.items()} if isinstance(v, dict) else round(v, 2)) for k, v in result.items()}
    for k, v in result.items():
        print(k, v)
    save_result("cost", result)


if __name__ == "__main__":
    main()
