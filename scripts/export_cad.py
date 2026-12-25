"""Write STL (print orientation) and STEP (installed position) files."""

from __future__ import annotations

import cadquery as cq

from cofbot.cad import arm, assembly, bought
from cofbot.spec import ROOT


def main() -> None:
    stl, step = ROOT / "hardware" / "stl", ROOT / "hardware" / "step"
    for d in (stl, step):
        d.mkdir(parents=True, exist_ok=True)
    asm = cq.Assembly(name="cofbot_v2")
    for p in assembly.all_parts():
        cq.exporters.export(p.printable(), str(stl / f"{p.kit}_{p.name}.stl"), tolerance=0.05, angularTolerance=0.2)
    for name, solid in {**assembly.static_parts(True), **arm.links_at((0.0, 0.0))}.items():
        asm.add(solid, name=name, color=cq.Color(0.93, 0.90, 0.84))
    for name, solid in {**bought.core(), **bought.grinder_kit()}.items():
        asm.add(solid, name=f"bought_{name}", color=cq.Color(0.45, 0.47, 0.5))
    asm.export(str(step / "cofbot_v2_assembly.step"))


if __name__ == "__main__":
    main()
