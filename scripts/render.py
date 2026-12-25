"""Render README images from the CAD."""

from __future__ import annotations

import sys

import numpy as np
import pyvista as pv

from cofbot.cad import arm, assembly, bought
from cofbot.spec import ROOT, load_spec

INK = {"PETG": "#E9E2D3", "ASA": "#D9764A"}
BOUGHT = {"dripper": ("#B9D9E8", 0.45), "cup": ("#FFFFFF", 0.5), "grinder_body": ("#3A3D42", 1.0), "crank": ("#8C9096", 1.0),
          "motor": ("#6E7378", 1.0), "pump": ("#4F6D7A", 1.0)}


def mesh(shape) -> pv.PolyData:
    verts, tris = shape.val().tessellate(0.15, 0.25)
    faces = np.hstack([[3, *t] for t in tris])
    return pv.PolyData(np.array([v.toTuple() for v in verts]), faces)


def scene(grinder: bool, xy, path, camera, zoom=1.0, size=(1100, 1400)) -> None:
    material = {p.name: p.material for p in assembly.all_parts()}
    pl = pv.Plotter(off_screen=True, window_size=size)
    pl.set_background("#F7F6F3")
    for name, solid in assembly.static_parts(grinder).items():
        pl.add_mesh(mesh(solid), color=INK[material[name]], smooth_shading=True, split_sharp_edges=True)
    for name, solid in arm.links_at(xy).items():
        pl.add_mesh(mesh(solid), color=INK["ASA"] if "distal" in name else "#C9BFA8", smooth_shading=True, split_sharp_edges=True)
    for name, solid in {**bought.core(), **(bought.grinder_kit() if grinder else {})}.items():
        color, alpha = BOUGHT.get(name, ("#7D8288", 1.0))
        pl.add_mesh(mesh(solid), color=color, opacity=alpha, smooth_shading=True, split_sharp_edges=True)
    pl.enable_anti_aliasing("ssaa")
    pl.camera_position = camera
    pl.camera.zoom(zoom)
    pl.screenshot(str(path))
    pl.close()


def main() -> None:
    out = ROOT / "docs" / "images"
    out.mkdir(parents=True, exist_ok=True)
    purge = load_spec()["arm"]["purge_xy"]
    jobs = {
        "full": lambda: scene(True, (0, 0), out / "cofbot_full.png", [(-820, -1050, 640), (0, 40, 262), (0, 0, 1)], zoom=1.17, size=(1000, 1500)),
        "core": lambda: scene(False, (12, -8), out / "cofbot_core.png", [(620, -800, 480), (0, 40, 158), (0, 0, 1)], zoom=1.55, size=(1100, 1100)),
        "arm": lambda: scene(False, purge, out / "arm_parked.png", [(-330, -420, 560), (-10, 40, 262), (0, 0, 1)], size=(1200, 900)),
    }
    for name in sys.argv[1:] or jobs:
        jobs[name]()


if __name__ == "__main__":
    main()
