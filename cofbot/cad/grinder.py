"""Optional grinder kit: mast, clamp, motor bridge, crank fork and shutter."""

from __future__ import annotations

import math

import cadquery as cq

from cofbot.cad.common import CLEAR_M3, CLEAR_M4, CORNERS, TAP_M3, TAP_M4, Part, box, cyl, cyl_y, tube_section
from cofbot.spec import load_spec

SPEC = load_spec()
G, E = SPEC["grinder"], SPEC["envelope"]
MAST_Z = (E["head_top_z"], G["outlet_z"] + G["body_height"] + 36)
CLAMP_Z = (334.0, 352.0)
MOTOR_FACE = MAST_Z[1] + 8
CRANK_TOP = G["outlet_z"] + G["body_height"] + 14
SHUTTER_PIVOT = (46.0, 26.0)
SHUTTER_SCREWS = (14.0, 30.0)  # x positions; both must land in the clamp floor
SHUTTER_Z = 294.0
FRONT = E["column_y_front"]


def mast() -> Part:
    z0, z1 = MAST_Z
    s = tube_section(z0 + 8, z1, 0.1).union(
        box(-45, 45, FRONT, E["column_y_back"], z0, z0 + 8).edges("|Z").fillet(4))
    s = s.cut(box(-20, 20, 108, 132, z0 - 1, z0 + 9))
    for x, y in CORNERS:  # bolt heads sit on the 8 mm floor, inside the posts
        s = s.cut(cyl(x, y, z0 - 1, z1 + 1, CLEAR_M4)).cut(cyl(x, y, z0 + 8, z1 + 1, 8.4))
    for x in (-28, 28):
        for z in (CLAMP_Z[0] + 5, CLAMP_Z[1] + 11):
            s = s.cut(cyl_y(x, z, FRONT - 1, FRONT + 5, CLEAR_M4))
            s = s.cut(cyl_y(x, z, E["column_y_back"] - 5, E["column_y_back"] + 1, 10))  # screwdriver access
    s = s.cut(box(-7, 7, E["column_y_back"] - 5, E["column_y_back"] + 1, z1 - 24, z1 + 1))
    return Part("mast", s, "PETG", "grinder", (0, 0, 0))


def clamp() -> Part:
    z0, z1 = CLAMP_Z
    r = G["body_diameter"] / 2
    s = cyl(0, 0, z0, z1, 2 * r + 16).union(box(-34, 34, 0, FRONT, z0, z0 + 6))
    s = s.union(box(-34, 34, FRONT - 7, FRONT, z0, z1 + 18))
    for x in (-34, 28):
        s = s.union(cq.Workplane("YZ", origin=(x, 0, 0)).polyline(
            [(0, z0), (FRONT, z0), (FRONT, z1 + 18), (FRONT - 8, z1 + 18), (20, z1), (0, z1)]).close().extrude(6))
    s = s.union(box(-r - 18, r + 18, 0, 9, z0, z1))
    s = s.cut(cyl(0, 0, z0 - 1, z1 + 30, 2 * r + 1.0)).cut(box(-80, 80, -80, 0.6, z0 - 1, z1 + 1))
    for x in (-r - 12, r + 12):
        s = s.cut(cyl_y(x, (z0 + z1) / 2, -1, 12, CLEAR_M4))
    for x in (-28, 28):
        for z in (z0 + 5, z1 + 11):
            s = s.cut(cyl_y(x, z, FRONT - 14, FRONT + 1, TAP_M4))
    for x in SHUTTER_SCREWS:
        s = s.cut(cyl(x, SHUTTER_PIVOT[1] + 36, z0 - 1, z0 + 7, TAP_M3))
    return Part("grinder_clamp", s, "PETG", "grinder", (0, 0, 0), note="line the bore with 1 mm rubber tape")


def clamp_cap() -> Part:
    z0, z1 = CLAMP_Z
    r = G["body_diameter"] / 2
    s = cyl(0, 0, z0, z1, 2 * r + 16).union(box(-r - 18, r + 18, -9, 0, z0, z1))
    s = s.cut(cyl(0, 0, z0 - 1, z1 + 1, 2 * r + 1.0)).cut(box(-80, 80, -0.6, 80, z0 - 1, z1 + 1))
    for x in (-r - 12, r + 12):
        s = s.cut(cyl_y(x, (z0 + z1) / 2, -12, 1, CLEAR_M4))
    return Part("clamp_cap", s, "PETG", "grinder", (0, 0, 0))


def motor_bridge() -> Part:
    """Lift-off lid: the tongue drops into the mast, so filling needs no tools."""
    z = MAST_Z[1]
    s = cyl(0, 0, z, z + 8, 58).union(box(-29, 29, 0, E["column_y_back"], z, z + 8))
    for x in (-29, 24):
        s = s.union(box(x, x + 5, 26, E["column_y_back"], z + 8, z + 22))
    s = s.union(box(-29, 29, 99, 141, z - 30, z).cut(box(-25, 25, 103, 137, z - 31, z)))
    s = s.cut(cyl(0, 0, z - 1, z + 9, 22.6))
    s = s.cut(cq.Workplane("XY", origin=(0, 0, z - 1)).polarArray(14, 45, 360, 4).circle(CLEAR_M3 / 2).extrude(10))
    return Part("motor_bridge", s, "PETG", "grinder", (180, 0, 0), note="print upside down with supports, or split at the tongue")


def crank_fork() -> Part:
    z1 = CRANK_TOP + 6
    s = cyl(0, 0, CRANK_TOP, z1, 84)
    for a in (0, 180):
        for y in (-13.5, 7.5):
            s = s.union(box(26, 40, y, y + 6, CRANK_TOP - 16, CRANK_TOP).rotate((0, 0, 0), (0, 0, 1), a))
    s = s.cut(cyl(0, 0, CRANK_TOP - 1, z1 + 1, 12))
    s = s.cut(cq.Workplane("XY", origin=(0, 0, CRANK_TOP - 1)).polarArray(8, 45, 360, 4).circle(CLEAR_M3 / 2).extrude(10))
    return Part("crank_fork", s, "PETG", "grinder", (180, 0, 0), note="bolts to an 8 mm steel flange coupling")


def shutter() -> Part:
    px, py = SHUTTER_PIVOT
    s = cyl(0, 0, SHUTTER_Z, SHUTTER_Z + 3, 54)
    s = s.union(cq.Workplane("XY", origin=(0, 0, SHUTTER_Z)).polyline(
        [(10, -8), (px + 4, py - 7), (px - 4, py + 7), (-2, 16)]).close().extrude(3))
    # Hub with a recess for the servo horn's arm, pointing along the flap.
    top = SHUTTER_Z + 6
    hub = cyl(0, 0, SHUTTER_Z, top, 16).union(box(0, 20, -6, 6, SHUTTER_Z, top))
    hub = hub.cut(cyl(0, 0, SHUTTER_Z - 1, top + 1, 7.4)).cut(box(0, 17, -2.9, 2.9, top - 1.8, top + 1))
    for x in (8, 12, 16):
        hub = hub.cut(cyl(x, 0, SHUTTER_Z - 1, top + 1, 1.7))
    s = s.cut(cyl(px, py, SHUTTER_Z - 1, top, 14))
    s = s.union(hub.rotate((0, 0, 0), (0, 0, 1), math.degrees(math.atan2(-py, -px))).translate((px, py, 0)))
    return Part("shutter", s, "ASA", "grinder", (0, 0, 0), note="hot zone: keeps steam out of the burrs")


def shutter_mount() -> Part:
    """Hangs the third servo from the clamp, shaft down, over the shutter pivot."""
    px, py = SHUTTER_PIVOT
    z = CLAMP_Z[0]
    s = box(px - 10, px + 10, py - 9, py + 24, 306, 310).cut(
        box(px - 6.4, px + 6.4, py - 6.2, py + 17.2, 305, 311))
    s = s.union(box(px - 10, px + 10, py + 24, py + 30, 306, z)).union(box(8, px + 10, py + 24, py + 42, z - 5, z))
    for dy in (-7.6, 19.4):
        s = s.cut(cyl(px, py + dy, 305, 311, 1.8))
    for x in SHUTTER_SCREWS:
        s = s.cut(cyl(x, py + 36, z - 6, z + 1, CLEAR_M3))
    return Part("shutter_mount", s, "PETG", "grinder", (180, 0, 0))


def parts() -> list[Part]:
    return [mast(), clamp(), clamp_cap(), motor_bridge(), crank_fork(), shutter(), shutter_mount()]
