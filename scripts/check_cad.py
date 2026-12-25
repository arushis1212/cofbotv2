"""Bed fit, solid validity and interference checks on the real geometry."""

from __future__ import annotations

import itertools
import sys
from concurrent.futures import ProcessPoolExecutor

from cofbot.cad import arm, assembly, bought, grinder
from cofbot.spec import load_spec, save_result

SPEC = load_spec()
POSES = {"center": (0.0, 0.0), "left": (-32.0, 0.0), "right": (32.0, 0.0), "front": (0.0, -32.0), "back": (0.0, 32.0),
         "transit": (-55.0, 8.0), "purge": tuple(SPEC["arm"]["purge_xy"])}
# Pairs designed to touch or thread together; small overlaps there are intended.
CONTACT = {frozenset(p) for p in (("servo_left", "proximal_left"), ("servo_right", "proximal_right"),
                                  ("motor", "coupling"), ("motor", "motor_bridge"),
                                  ("jar_lid", "jar"))}
ICED = {"riser", "milk_bracket", "whisk_collar", "jar", "bottle", "servo_valve", "jar_lid", "frother", "steel_funnel"}
LIMIT = 1.0  # mm3


def overlap(a, b) -> float:
    ba, bb = a.val().BoundingBox(), b.val().BoundingBox()
    if (ba.xmax <= bb.xmin or bb.xmax <= ba.xmin or ba.ymax <= bb.ymin or bb.ymax <= ba.ymin
            or ba.zmax <= bb.zmin or bb.zmax <= ba.zmin):
        return 0.0
    return sum(s.Volume() for s in a.intersect(b).vals() if hasattr(s, "Volume"))


def clash_pairs(pose: str, pairs) -> list[tuple[str, str, str, float]]:
    found = []
    for (na, a), (nb, b) in pairs:
        if frozenset((na, nb)) in CONTACT:
            continue
        v = overlap(a, b)
        if v > LIMIT:
            found.append((pose, na, nb, round(v, 1)))
    return found


def standard_clashes() -> list[tuple[str, str, str, float]]:
    """Machine with the grinder: every pose of the arm and shutter."""
    fixed = {**assembly.static_parts(True), **bought.core(), **bought.grinder_kit()}
    found = clash_pairs("static", itertools.combinations(fixed.items(), 2))
    for pose, xy in POSES.items():
        links = arm.links_at(xy)
        found += clash_pairs(pose, itertools.chain(itertools.product(links.items(), fixed.items()), itertools.combinations(links.items(), 2)))
    px, py = grinder.SHUTTER_PIVOT
    others = {k: v for k, v in {**fixed, **arm.links_at(POSES["purge"])}.items() if k != "shutter"}
    for deg in range(0, 101, 20):  # opens anticlockwise seen from above; the firmware's pulses must match
        flap = grinder.shutter().solid.rotate((px, py, 0), (px, py, 1), deg)
        found += clash_pairs(f"shutter {deg} deg", itertools.product([("shutter", flap)], others.items()))
    return found


def iced_clashes() -> list[tuple[str, str, str, float]]:
    """Machine with grinder, riser and milk bracket: coffee setup, then matcha setup."""
    found = []
    for whisk in (False, True):
        drop = {"cup", "dripper"} if whisk else {"cup"}
        upper = {**bought.core(), **bought.grinder_kit()}
        solids = {k: assembly.raised("pump_cradle" if k in ("pump", "cell_cup") else k, v) for k, v in upper.items() if k not in drop}
        fixed = {**assembly.iced_parts(True, whisk), **solids, **bought.iced_kit(whisk)}
        kit = {k: v for k, v in fixed.items() if k in ICED}
        rest = {k: v for k, v in fixed.items() if k not in ICED}
        label = "matcha" if whisk else "latte"
        found += clash_pairs(label, itertools.chain(itertools.combinations(kit.items(), 2), itertools.product(kit.items(), rest.items())))
        for pose, xy in {**POSES, "funnel": tuple(SPEC["iced"]["funnel_xy"])}.items():
            links = {k: assembly.raised(k, v) for k, v in arm.links_at(xy).items()}
            found += clash_pairs(f"{label} {pose}", itertools.product(links.items(), kit.items()))
    return found


def printability() -> list[dict]:
    bed = SPEC["envelope"]["bed_limit"]
    rows = []
    for p in assembly.all_parts():
        bb, solids = p.printable().val().BoundingBox(), p.solid.solids().size()
        rows.append({"part": p.name, "size_mm": [round(v, 1) for v in (bb.xlen, bb.ylen, bb.zlen)],
                     "volume_cm3": round(sum(s.Volume() for s in p.solid.solids().vals()) / 1000, 2), "solids": solids,
                     "valid": bool(p.solid.val().isValid()), "fits": max(bb.xlen, bb.ylen) <= bed and bb.zlen <= 250})
    return rows


def main() -> int:
    with ProcessPoolExecutor(max_workers=2) as pool:
        halves = [pool.submit(standard_clashes), pool.submit(iced_clashes)]
        rows, bad = printability(), [c for half in halves for c in half.result()]
    for r in rows:
        print(f"{r['part']:16} {str(r['size_mm']):24} {r['volume_cm3']:7.1f} cm3  solids={r['solids']} valid={r['valid']} fits={r['fits']}")
    print("clashes:", *bad, sep="\n  ") if bad else print("no clashes: standard and iced machines,", len(POSES), "arm poses each")
    save_result("cad_checks", {"parts": rows, "clashes": bad, "poses_checked": sorted(POSES)})
    return int(bool(bad) or any(not (r["fits"] and r["valid"] and r["solids"] == 1) for r in rows))


if __name__ == "__main__":
    sys.exit(main())
