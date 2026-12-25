"""Iced-drinks kit: riser, milk bracket with one-tube valve, whisk collar, cup booster.

The riser lifts everything above the base by `iced.riser`. Parts that bolt to the
column are modelled at the un-raised height and moved up with it.
"""

from __future__ import annotations

import cadquery as cq

from cofbot.cad.common import CLEAR_M3, CLEAR_M4, TAP_M3, Part, box, cyl, cyl_x, tube_section
from cofbot.cad.frame import BRACKET_Y, BRACKET_Z
from cofbot.spec import load_spec

SPEC = load_spec()
ICED, E, W = SPEC["iced"], SPEC["envelope"], SPEC["water"]
RISER = ICED["riser"]
BX, BY = ICED["bottle_xy"]
TUBE_OD = W["tube_od"]
CLOSED_TUBE = W["tube_od"] - W["tube_id"] - 0.1  # two flattened walls, lightly squeezed
ROLLER = 7.0  # M3 screw with a 7 mm steel spacer
ANVIL_X = BX + TUBE_OD / 2
CRANK_X = ANVIL_X - CLOSED_TUBE - ROLLER / 2 - ICED["crank_radius"]
VALVE_Z = 168.0
PLATE_Y = 116.0  # front face of the servo plate; the tube hangs behind it
SPOUT_FLOOR = 133.0
GRIP = 18.0  # must stay below the dripper fork so the jar can slide in
JAR_TOP = E["platform_top_z"] + ICED["jar_height"]


def riser() -> Part:
    z = E["base_z"]
    s = tube_section(z, z + RISER, CLEAR_M4)
    return Part("riser", s, "PETG", "iced", (0, 0, 0), note="goes between base and column; needs M4 x 70 screws")


def milk_bracket() -> Part:
    """One piece: column plate, bottle ring, servo plate, anvil and spout arm."""
    side = E["column_x"] / 2
    floor = ICED["bottle_shoulder_z"]
    s = box(side, side + 5, 98, 142, 62, floor + 6)
    r_in, r_out = ICED["bottle_diameter"] / 2 + 0.8, ICED["bottle_diameter"] / 2 + 4
    s = s.union(cyl(BX, BY, floor - 5, floor + 26, 2 * r_out).union(box(side, BX, BY - 12, BY + 12, floor - 5, floor + 6)))
    s = s.cut(cyl(BX, BY, floor, floor + 40, 2 * r_in)).cut(cyl(BX, BY, floor - 6, floor + 1, ICED["bottle_cap"] + 2))
    for y in (98.0, 137.0):  # gussets under the ring
        s = s.union(cq.Workplane("XZ", origin=(0, y + 5, 0)).polyline(
            [(side, floor - 45), (side, floor), (BX - 33, floor), (BX - 33, floor - 5)]).close().extrude(5))
    s = s.union(box(side, side + 18, 137, 142, 62, floor))  # full-height ribs keep the milk tube off the fork
    s = s.union(box(side, side + 18, 98, 103, 142.5, floor))
    # Servo plate, normal to y, tied back to the column plate.
    z0, z1 = VALVE_Z - 24, VALVE_Z + 24
    s = s.union(box(side, ANVIL_X + 8, PLATE_Y - 5, PLATE_Y, z0, z1))
    s = s.union(box(ANVIL_X, ANVIL_X + 8, PLATE_Y - 5, PLATE_Y + 24, VALVE_Z - 13, VALVE_Z + 13))  # anvil
    s = s.union(box(side, side + 5, PLATE_Y - 5, 142, z0 - 20, z1))
    s = s.cut(box(CRANK_X - 7.9, CRANK_X + 7.9, PLATE_Y - 6, PLATE_Y + 1, VALVE_Z - 6.2, VALVE_Z + 17.2))  # +/-1.5 mm to set the squeeze
    for dz in (-8.4, 19.4):
        s = s.cut(box(CRANK_X - 2.5, CRANK_X + 2.5, PLATE_Y - 6, PLATE_Y + 1, VALVE_Z + dz - 0.85, VALVE_Z + dz + 0.85))  # the servo's own screws bite top and bottom
    s = s.union(_spout_arm(side))
    for y in BRACKET_Y:
        for z in BRACKET_Z:
            s = s.cut(cyl_x(y, z, side - 1, side + 6, CLEAR_M4))
    return Part("milk_bracket", s, "PETG", "iced", (0, -90, 0), note="print on the column plate, supports under the ring")


def _spout_arm(side: float) -> cq.Workplane:
    """Open-topped channel that carries the milk tube over the glass."""
    sx, sy = ICED["spout_xy"]
    path = cq.Workplane("XY", origin=(0, 0, SPOUT_FLOOR))
    start, corner = (side + 9.0, 122.0), (side + 9.0, 74.0)
    dx, dy = sx - corner[0], sy - corner[1]
    n = (dx * dx + dy * dy) ** 0.5
    ux, uy, w = dx / n, dy / n, 6.0
    outline = [(start[0] - 9, start[1]), (start[0] + w, start[1]), (corner[0] + w, corner[1] - 2),
               (sx - uy * w, sy + ux * w), (sx + uy * w, sy - ux * w), (corner[0] - w, corner[1] + 2), (corner[0] - w, 98), (corner[0] - 9, 98)]
    arm = path.polyline(outline).close().extrude(8.5)
    groove = cq.Workplane("XY", origin=(0, 0, SPOUT_FLOOR + 2.4)).polyline(
        [(start[0], start[1] + 5), corner, (sx + ux * 5, sy + uy * 5)]).offset2D(TUBE_OD / 2 + 0.15).extrude(20)
    return arm.cut(groove)


def whisk_collar() -> Part:
    """Sits on a bought plastic jar cap, on the dry side, and grips the frother."""
    z = JAR_TOP + ICED["cap_height"]
    r = ICED["cap_diameter"] / 2
    fx, fy = ICED["frother_xy"]
    gx, gy = ICED["funnel_xy"]
    d = ICED["frother_diameter"]
    s = cyl(0, 0, z, z + 4, 2 * r + 5).union(cyl(0, 0, z - 9, z, 2 * r + 5).cut(cyl(0, 0, z - 10, z, 2 * r + 0.6)))
    s = s.union(cyl(fx, fy, z, z + GRIP, d + 7)).union(box(fx - 9, fx + 9, fy + d / 2 + 2, fy + d / 2 + 14, z, z + GRIP))
    s = s.cut(cyl(fx, fy, z - 1, z + 30, d + 0.6)).cut(box(fx - 1.2, fx + 1.2, fy, fy + 40, z + 4, z + 30))
    s = s.cut(cyl(gx, gy, z - 1, z + 5, 14))
    s = s.cut(cyl_x(fy + d / 2 + 8.5, z + 11, fx - 12, fx, TAP_M3)).cut(cyl_x(fy + d / 2 + 8.5, z + 11, fx, fx + 12, CLEAR_M3))
    return Part("whisk_collar", s, "PETG", "iced", (0, 0, 0), note="never touches the drink; supports under the disc")


def cup_booster() -> Part:
    """Lifts short cups back up when the riser is fitted."""
    # Must weigh well under 60 g: the robot treats anything heavier as a cup.
    z = E["platform_top_z"]
    s = cyl(0, 0, z, z + RISER, 88).cut(cyl(0, 0, z - 1, z + RISER + 1, 85.6))
    for w in (box(-43.4, 43.4, -0.6, 0.6, z, z + RISER), box(-0.6, 0.6, -43.4, 43.4, z, z + RISER)):
        s = s.union(w)
    return Part("cup_booster", s, "PETG", "iced", (180, 0, 0), note="loose; under 45 g so the robot never mistakes it for a cup")


def parts() -> list[Part]:
    return [riser(), milk_bracket(), whisk_collar(), cup_booster()]
