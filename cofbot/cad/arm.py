"""Five-bar pour arm, purge funnel holder, pump cradle and pinch restrictor."""

from __future__ import annotations

import math

import cadquery as cq

from cofbot.cad.common import CLEAR_M3, TAP_M3, TAP_M4, Part, box, cyl, cyl_x
from cofbot.sim.kinematics import Arm, elbows, inverse
from cofbot.spec import load_spec

SPEC = load_spec()
A, E = SPEC["arm"], SPEC["envelope"]
T = 5.0  # link thickness
PROX_Z = A["link_z"] - T / 2
LEFT_Z = PROX_Z - 1 - T  # distal links run on two levels so they can cross
RIGHT_Z = LEFT_Z - 0.6 - T
TUBE_BORE = SPEC["water"]["tube_od"] + 0.2
BOSS = 11.0


def _link(length: float, z: float, d0: float, d1: float) -> cq.Workplane:
    """Flat link from the origin along +x."""
    w = A["link_width"] - 4
    return cyl(0, 0, z, z + T, d0).union(cyl(length, 0, z, z + T, d1)).union(box(0, length, -w / 2, w / 2, z, z + T))


def proximal_local() -> cq.Workplane:
    s = _link(A["proximal"], PROX_Z, 16, 11)
    s = s.cut(cyl(0, 0, PROX_Z - 1, PROX_Z + T + 1, 7.4))  # horn hub
    s = s.cut(box(0, 17, -2.9, 2.9, PROX_Z + T - 1.8, PROX_Z + T + 1))  # horn arm recess
    for x in (8, 12, 16):
        s = s.cut(cyl(x, 0, PROX_Z - 1, PROX_Z + T + 1, 1.7))
    return s.cut(cyl(A["proximal"], 0, PROX_Z - 1, PROX_Z + T + 1, TAP_M3))


def distal_left_local() -> cq.Workplane:
    n = A["distal"]
    s = _link(n, LEFT_Z, 11, 15).union(cyl(n, 0, A["nozzle_z"] + 0.5, LEFT_Z, BOSS))
    s = s.cut(cyl(n, 0, 0, LEFT_Z + T + 1, TUBE_BORE))
    return s.cut(cyl(0, 0, LEFT_Z - 1, LEFT_Z + T + 1, CLEAR_M3))


def distal_right_local() -> cq.Workplane:
    n = A["distal"]
    s = _link(n, RIGHT_Z, 11, 19).union(cyl(0, 0, RIGHT_Z, PROX_Z - 1, 9))
    s = s.cut(cyl(n, 0, RIGHT_Z - 1, RIGHT_Z + T + 1, BOSS + 0.4))
    return s.cut(cyl(0, 0, RIGHT_Z - 1, PROX_Z, CLEAR_M3))


def place(local: cq.Workplane, origin, angle: float) -> cq.Workplane:
    return local.rotate((0, 0, 0), (0, 0, 1), math.degrees(angle)).translate((origin[0], origin[1], 0))


def links_at(xy) -> dict[str, cq.Workplane]:
    """The four links posed so the nozzle sits at xy."""
    arm = Arm.from_spec()
    q = inverse(arm, xy)
    el = elbows(arm, q)
    aim = [math.atan2(xy[1] - e[1], xy[0] - e[0]) for e in el]
    return {
        "proximal_left": place(proximal_local(), arm.pivots[0], q[0]),
        "proximal_right": place(proximal_local(), arm.pivots[1], q[1]),
        "distal_left": place(distal_left_local(), el[0], aim[0]),
        "distal_right": place(distal_right_local(), el[1], aim[1]),
    }


def funnel_arm() -> Part:
    """Holds a stainless mini funnel under the parked nozzle."""
    px, py = A["purge_xy"]
    z0, z1 = E["column_top_z"] + 2, E["column_top_z"] + 9
    s = cyl(px, py, z0, z1, 46)
    s = s.union(cq.Workplane("XY", origin=(0, 0, z0)).polyline(
        [(px - 14, py + 8), (px + 12, py + 8), (-50, 104), (-50, 121), (-60, 121)]).close().extrude(z1 - z0))
    s = s.union(box(-51, -45.2, 103, 121, z0, z0 + 26))
    s = s.cut(cyl(px, py, z0 - 1, z1 + 1, 38))
    for z in (z0 + 6, z0 + 18):
        s = s.cut(cyl_x(112, z, -64, -44, CLEAR_M3))
    s = s.cut(cyl_x(112, z0 + 6, -64, -51, 6.5))
    return Part("funnel_arm", s, "ASA", "core", (0, 0, 0), note="hot zone: touches the steel funnel")


def pump_cradle() -> Part:
    z = E["base_z"]
    s = box(-89, -47, 98, 142, z, z + 3.2).union(box(-89, -86, 98, 142, z, z + 55)).union(box(-89, -47, 139, 142, z, z + 55))
    for x in (-82, -52):
        for y in (104, 136):
            s = s.cut(cyl(x, y, z - 1, z + 4, CLEAR_M3))
    for h in (18, 44):
        s = s.cut(box(-90, -85, 106, 110, z + h, z + h + 4)).cut(box(-90, -85, 128, 132, z + h, z + h + 4))
        s = s.cut(box(-80, -76, 138, 143, z + h, z + h + 4)).cut(box(-58, -54, 138, 143, z + h, z + h + 4))
    return Part("pump_cradle", s, "PETG", "core", (0, 0, 0), note="cable ties hold the pump")


def pinch_valve() -> Part:
    """M4 thumbscrew squeezes the silicone tube: a clog-clearable restrictor."""
    s = box(60, 80, 104, 126, 28, 42)
    s = s.cut(cq.Workplane("YZ", origin=(59, 111, 35)).circle(3.2).extrude(22)).cut(box(59, 81, 111, 116, 31.8, 38.2))
    s = s.cut(cq.Workplane("XZ", origin=(70, 127, 35)).circle(TAP_M4 / 2).extrude(14))
    return Part("pinch_valve", s, "ASA", "core", (0, 0, 0), note="hot zone; use an M4 x 20 screw with a rounded tip")


def parts() -> list[Part]:
    posed = links_at((0.0, 0.0))
    return [
        Part("proximal_link", posed["proximal_left"], "PETG", "core", (180, 0, 0), qty=2),
        Part("distal_left", posed["distal_left"], "ASA", "core", (180, 0, 0), note="hot zone"),
        Part("distal_right", posed["distal_right"], "ASA", "core", (0, 0, 0), note="hot zone"),
        funnel_arm(), pump_cradle(), pinch_valve(),
    ]
