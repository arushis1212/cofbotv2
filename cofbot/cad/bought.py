"""Simplified stand-ins for purchased parts, used for fit and collision checks."""

from __future__ import annotations

import cadquery as cq

from cofbot.cad import frame, grinder
from cofbot.cad.common import box, cyl
from cofbot.spec import load_spec

SPEC = load_spec()
E, G, D, A = SPEC["envelope"], SPEC["grinder"], SPEC["dripper"], SPEC["arm"]


def cone(z0: float, d0: float, z1: float, d1: float) -> cq.Workplane:
    return cq.Workplane("XY", origin=(0, 0, z0)).circle(d0 / 2).workplane(offset=z1 - z0).circle(d1 / 2).loft()


def servo(x: float, y: float) -> cq.Workplane:
    tab = frame.SHELF_Z + 4
    s = box(x - 6.1, x + 6.1, y - 16.9, y + 5.9, tab - 4, tab + 18.4)
    return s.union(box(x - 6.1, x + 6.1, y - 21.6, y + 10.6, tab, tab + 2.5)).union(cyl(x, y, A["link_z"] + 2.6, tab, 6))


def core() -> dict[str, cq.Workplane]:
    seat, sec = E["dripper_seat_z"], SPEC["load_cell"]["section"] / 2
    cup_z = E["platform_top_z"] + 0.0
    dripper = cyl(0, 0, seat, seat + 5, D["base_diameter"]).union(cone(seat + 5, 44, seat + D["height"], D["rim_diameter"]))
    dripper = dripper.cut(cone(seat - 1, 14, seat + D["height"] + 0.1, D["rim_diameter"] - 6))
    h = E["max_cup_height"]
    return {
        "dripper": dripper,
        "cup": cyl(0, 0, cup_z, cup_z + h, 86).cut(cyl(0, 0, cup_z + 4, cup_z + h + 1, 78)),
        "cell_cup": box(-sec, sec, -40, 40, frame.CUP_CELL_TOP - 2 * sec, frame.CUP_CELL_TOP),
        "cell_dripper": box(-sec, sec, *frame.CELL_Y, frame.CELL_BOTTOM, frame.CELL_TOP),
        "servo_left": servo(-A["servo_spacing"] / 2, A["servo_y"]),
        "servo_right": servo(A["servo_spacing"] / 2, A["servo_y"]),
        "pump": box(-85.5, -50, 100, 138.5, E["base_z"] + 4, E["base_z"] + 94),
    }


def iced_kit(with_whisk: bool) -> dict[str, cq.Workplane]:
    """Bought iced-drink parts, at final height (riser fitted)."""
    c, up = SPEC["iced"], SPEC["iced"]["riser"]
    z, r = E["platform_top_z"], c["jar_diameter"] / 2
    top = z + c["jar_height"]
    bx, by = c["bottle_xy"]
    neck, tip = c["bottle_shoulder_z"] + up, c["bottle_tip_z"] + up
    funnel = cq.Workplane("XY", origin=(bx, by, tip)).circle(4).workplane(offset=neck - 22 - tip).circle(12).loft()
    out = {
        "jar": cyl(0, 0, z, top, 2 * r).cut(cyl(0, 0, z + 8, top + 1, c["jar_mouth"])),
        "bottle": cyl(bx, by, neck + 0.2, neck + 150, c["bottle_diameter"]).cut(cyl(bx, by, neck + 3, neck + 151, c["bottle_diameter"] - 3))
        .union(cyl(bx, by, neck - 22, neck + 0.2, c["bottle_cap"])).union(funnel),
        "servo_valve": _valve_servo(up),
    }
    if with_whisk:
        fx, fy = c["frother_xy"]
        gx, gy = c["funnel_xy"]
        cap = top + c["cap_height"]
        low = z + 13  # 5 mm above the inside of the jar's base
        grip = low + c["frother_shaft"]  # handle starts here, inside the jar, well above the liquid
        mouth = cap + 34
        lid = cyl(0, 0, top + 0.1, cap, c["cap_diameter"]).cut(cyl(fx, fy, top, cap + 1, c["frother_diameter"] + 3))
        out["jar_lid"] = lid.cut(cyl(gx, gy, top, cap + 1, 10))
        out["frother"] = cyl(fx, fy, low, grip, 5).union(cyl(fx, fy, low, low + 4, 20)).union(
            cyl(fx, fy, grip, low + c["frother_length"], c["frother_diameter"]))
        out["steel_funnel"] = cyl(gx, gy, top - 25, mouth - 22, 8).union(
            cq.Workplane("XY", origin=(gx, gy, mouth - 22)).circle(4).workplane(offset=22).circle(c["funnel_mouth"] / 2).loft())
    return out


def _valve_servo(up: float) -> cq.Workplane:
    """MG90S behind the bracket plate, shaft toward +y, body hanging toward +z."""
    from cofbot.cad.iced import CRANK_X as x
    from cofbot.cad.iced import PLATE_Y, VALVE_Z

    z, face = VALVE_Z + up, PLATE_Y - 5
    return box(x - 6.1, x + 6.1, face - 18.4, face + 4, z - 5.9, z + 16.9).union(
        box(x - 6.1, x + 6.1, face - 2.5, face, z - 10.6, z + 21.6))


def grinder_kit() -> dict[str, cq.Workplane]:
    top = G["outlet_z"] + G["body_height"]
    face = grinder.MOTOR_FACE
    crank = box(-7, G["crank_radius"], -6, 6, top + 2, top + 9).union(cyl(0, 0, top, top + 11, 14))
    return {
        "grinder_body": cyl(0, 0, G["outlet_z"], top, G["body_diameter"]),
        "crank": crank,
        "motor": cyl(0, 0, face, face + 95, 36).union(cyl(0, 0, face - 20, face, 8)),
        "coupling": cyl(0, 0, grinder.CRANK_TOP + 6, grinder.CRANK_TOP + 18, 22),
    }
