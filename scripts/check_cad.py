"""Bed fit, solid validity and interference checks on the real geometry."""

from __future__ import annotations

import itertools
import sys

from cofbot.cad import arm, assembly, bought, grinder
from cofbot.spec import load_spec, save_result

SPEC = load_spec()
POSES = {"center": (0.0, 0.0), "left": (-32.0, 0.0), "right": (32.0, 0.0), "front": (0.0, -32.0), "back": (0.0, 32.0),
         "transit": (-55.0, 8.0), "purge": tuple(SPEC["arm"]["purge_xy"])}
# Pairs designed to touch or thread together; small overlaps there are intended.
CONTACT = {frozenset(p) for p in (("servo_left", "proximal_left"), ("servo_right", "proximal_right"),
                                  ("motor", "coupling"), ("motor", "motor_bridge"))}
LIMIT = 1.0  # mm3


def overlap(a, b) -> float:
    ba, bb = a.val().BoundingBox(), b.val().BoundingBox()
    if (ba.xmax <= bb.xmin or bb.xmax <= ba.xmin or ba.ymax <= bb.ymin or bb.ymax <= ba.ymin
            or ba.zmax <= bb.zmin or bb.zmax <= ba.zmin):
        return 0.0
    return sum(s.Volume() for s in a.intersect(b).vals() if hasattr(s, "Volume"))


def clashes() -> list[tuple[str, str, str, float]]:
    fixed = {**assembly.static_parts(True), **bought.core(), **bought.grinder_kit()}
    found = []
    for (na, a), (nb, b) in itertools.combinations(fixed.items(), 2):
        v = overlap(a, b)
        if v > LIMIT and frozenset((na, nb)) not in CONTACT:
            found.append(("static", na, nb, round(v, 1)))
    for pose, xy in POSES.items():
        links = arm.links_at(xy)
        pairs = itertools.chain(itertools.product(links.items(), fixed.items()), itertools.combinations(links.items(), 2))
        for (na, a), (nb, b) in pairs:
            v = overlap(a, b)
            if v > LIMIT and frozenset((na, nb)) not in CONTACT:
                found.append((pose, na, nb, round(v, 1)))
    px, py = grinder.SHUTTER_PIVOT
    for deg in range(0, 101, 20):  # shutter swing, with the arm parked as the firmware requires
        flap = grinder.shutter().solid.rotate((px, py, 0), (px, py, 1), deg)
        others = {k: v for k, v in {**fixed, **arm.links_at(POSES["purge"])}.items() if k != "shutter"}
        for name, solid in others.items():
            v = overlap(flap, solid)
            if v > LIMIT:
                found.append((f"shutter {deg} deg", "shutter", name, round(v, 1)))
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
    rows, bad = printability(), clashes()
    for r in rows:
        print(f"{r['part']:16} {str(r['size_mm']):24} {r['volume_cm3']:7.1f} cm3  solids={r['solids']} valid={r['valid']} fits={r['fits']}")
    print("clashes:", *bad, sep="\n  ") if bad else print("no clashes in", len(POSES), "poses")
    save_result("cad_checks", {"parts": rows, "clashes": bad, "poses_checked": sorted(POSES)})
    return int(bool(bad) or any(not (r["fits"] and r["valid"] and r["solids"] == 1) for r in rows))


if __name__ == "__main__":
    sys.exit(main())
