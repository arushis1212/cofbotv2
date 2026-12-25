"""Base, scale platform, column, head and dripper fork."""

from __future__ import annotations

import cadquery as cq

from cofbot.cad.common import CELL_HEAD, CELL_HOLE, CLEAR_M3, CLEAR_M4, CORNERS, TAP_M3, TAP_M4, Part, box, cyl, cyl_x, cyl_y, tube_section
from cofbot.spec import load_spec

SPEC = load_spec()
E, C, A = SPEC["envelope"], SPEC["load_cell"], SPEC["arm"]
DECK = E["base_z"]
FORK_T = 8.0
CELL_TOP = E["dripper_seat_z"] - FORK_T
CELL_BOTTOM = CELL_TOP - C["section"]
CELL_Y = (58.0, 58.0 + C["length"])  # dripper cell spans fork to column shelf
CUP_CELL_TOP = 19.0
BUTTON = (68.0, -34.0)  # front right, away from the hoses
PLATE_T = 2.0
PLATE_SCREWS = tuple((x, y) for x in (-79.0, 79.0) for y in (-50.0, 40.0, 120.0))
BRACKET_Y, BRACKET_Z = (109.0, 131.0), (72.0, 110.0)  # nuts go inside, through the back door
SHELF_Z = 286.0  # underside of the servo shelf


def cell_holes(y_free: float, y_fixed: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """Hole y-positions (free pair, fixed pair) for a bar running from free to fixed."""
    s = 1 if y_fixed > y_free else -1
    a, p = C["hole_from_end"], C["hole_pitch"]
    return (y_free + s * a, y_free + s * (a + p)), (y_fixed - s * a, y_fixed - s * (a + p))


CUP_FREE, CUP_FIXED = cell_holes(-C["length"] / 2, C["length"] / 2)
DRIP_FREE, DRIP_FIXED = cell_holes(*CELL_Y)


def base() -> Part:
    hx, y0, y1 = E["base_x"] / 2, E["base_y_front"], E["base_y_back"]
    s = box(-hx, hx, y0, y1, 0, DECK).edges("|Z").fillet(12)
    s = s.cut(box(-hx + 2.8, hx - 2.8, y0 + 2.8, y1 - 2.8, 0, DECK - 3.2).edges("|Z").fillet(9))
    s = s.union(box(-12, 12, CUP_FIXED[1] - 6, y1 - 2, CUP_CELL_TOP, DECK - 3))  # cell seat, runs back as a rib
    for x in (-50, 50):
        s = s.union(box(x - 1.5, x + 1.5, y0 + 2, y1 - 2, 12, DECK - 3))
    s = s.union(box(-hx + 2, hx - 2, 88, 91, 12, DECK - 3))
    for x, y in CORNERS:
        s = s.union(cyl(x, y, DECK - 9, DECK - 3, 13)).cut(cyl(x, y, 0, DECK, CLEAR_M4))
    for y in CUP_FIXED:
        s = s.cut(cyl(0, y, 0, DECK, CELL_HOLE)).cut(cyl(0, y, DECK - 3.4, DECK, CELL_HEAD))
    s = s.cut(box(-9, 9, CUP_FREE[0] - 7, CUP_FREE[1] + 7, 0, DECK))  # platform stem slot
    s = s.cut(box(-14, 14, 108, 132, 0, DECK))  # cable pass into the column
    for x, y in PLATE_SCREWS:
        s = s.union(cyl(x, y, PLATE_T, DECK - 3, 9)).cut(cyl(x, y, 0, DECK - 6, TAP_M3))
    s = s.cut(cyl(*BUTTON, 0, DECK + 1, 12.3))  # 12 mm panel push button
    for x in (-82, -52):
        for y in (104, 136):
            s = s.cut(cyl(x, y, 0, DECK, TAP_M3))
    return Part("base", s, "PETG", "core", (180, 0, 0), note="deck face down, no supports")


def base_plate() -> Part:
    """Closes the base: protects the cup scale and holds bagged-sand ballast."""
    hx, y0, y1 = E["base_x"] / 2 - 3.2, E["base_y_front"] + 3.2, E["base_y_back"] - 3.2
    s = box(-hx, hx, y0, y1, 0, PLATE_T).edges("|Z").fillet(8.5)
    for x, y in PLATE_SCREWS:
        s = s.cut(cyl(x, y, -1, PLATE_T + 1, CLEAR_M3))
    for x, y in CORNERS:  # reach the column bolts without removing the plate
        s = s.cut(cyl(x, y, -1, PLATE_T + 1, 10))
    return Part("base_plate", s, "PETG", "core", (0, 0, 0), note="add up to 0.9 kg of bagged sand above it")


def drip_collar() -> Part:
    """Raised lip glued round the stem slot so spills cannot reach the cell."""
    y0, y1 = CUP_FREE[0] - 7, CUP_FREE[1] + 7
    s = box(-11, 11, y0 - 2, y1 + 2, DECK, DECK + 2.6).union(box(-8.8, 8.8, y0 + 0.2, y1 - 0.2, DECK - 3, DECK))
    s = s.cut(box(-7.2, 7.2, y0 + 1.8, y1 - 1.8, 0, DECK + 5))
    return Part("drip_collar", s, "PETG", "core", (180, 0, 0), note="print lip down")


def platform() -> Part:
    top = E["platform_top_z"]
    s = cyl(0, 0, top - 3.6, top, 112).union(cyl(0, 0, top - 6, top, 112).cut(cyl(0, 0, top - 7, top, 108)))
    s = s.union(cyl(0, 0, top, top + 1.6, 112).cut(cyl(0, 0, top - 1, top + 2, 109)))
    y0, y1 = CUP_FREE[0] - 4.2, CUP_FREE[1] + 4.2
    s = s.union(box(-6, 6, y0, y1, CUP_CELL_TOP, top - 3))
    for y in CUP_FREE:
        s = s.cut(cyl(0, y, 0, top + 5, CELL_HOLE)).cut(cyl(0, y, top - 4, top + 5, CELL_HEAD))
    return Part("cup_platform", s, "PETG", "core", (0, 0, 0), note="supports under the disc, or print stem separately")


def column() -> Part:
    top, yf, yb, w = E["column_top_z"], E["column_y_front"], E["column_y_back"], E["column_wall"]
    s = tube_section(DECK, top, TAP_M4)
    pad = CELL_BOTTOM
    shelf = box(-17, 17, yf + 1, yb - 1, pad - 13, pad - C["overload_gap"])
    shelf = shelf.union(box(-17, 17, DRIP_FIXED[1] - 8, yb - 1, pad - 13, pad))
    s = s.union(shelf)
    for y in DRIP_FIXED:
        s = s.cut(cyl(0, y, pad - 20, pad + 1, CELL_HOLE))
    s = s.cut(box(-8.5, 8.5, yf - 1, yf + w + 1, pad - C["overload_gap"], CELL_TOP + 3))  # bar window
    s = s.cut(box(-33, 33, yb - w - 1, yb + 1, DECK + 10, pad - 16))  # electronics door
    s = s.cut(box(-12, 12, yb - w - 1, yb + 1, CELL_TOP + 8, CELL_TOP + 40))  # cell screw access
    for x in (-37, 37):
        for z in (DECK + 16, pad - 24):
            s = s.cut(cyl_y(x, z, yb - 12, yb + 1, TAP_M3))
    for y in BRACKET_Y:  # right-hand holes for the optional milk bracket
        for z in BRACKET_Z:
            s = s.cut(cyl_x(y, z, E["column_x"] / 2 - w - 1, E["column_x"] / 2 + 1, CLEAR_M4))
    for z in (50, 58, 90, 98):  # vents, also cable-tie points
        s = s.cut(box(-46, 46, 112, 128, z, z + 3))
    return Part("column", s, "PETG", "core", (0, 0, 0), note="bridges 43 mm at the cell shelf")


def back_panel() -> Part:
    yb, z0, z1 = E["column_y_back"], DECK + 6, CELL_BOTTOM - 14
    s = box(-42, 42, yb, yb + 2.4, z0, z1)
    for x in (-37, 37):
        for z in (DECK + 16, CELL_BOTTOM - 24):
            s = s.cut(cyl_y(x, z, yb - 1, yb + 4, CLEAR_M3))
    for x in range(-24, 25, 12):
        for z in range(int(z0) + 12, int(z1) - 10, 14):
            s = s.cut(box(x - 1.75, x + 1.75, yb - 1, yb + 4, z, z + 7))
    return Part("back_panel", s, "PETG", "core", (90, 0, 0), note="slots take cable ties for the boards")


def servo_cut(x: float, y: float, z0: float, z1: float) -> cq.Workplane:
    """MG90S pocket: shaft at (x, y) pointing down, body running toward -y."""
    s = box(x - 6.4, x + 6.4, y - 17.2, y + 6.2, z0, z1)
    for dy in (8.4, -19.4):
        s = s.union(cyl(x, y + dy, z0, z1, 1.8))
    return s


def head() -> Part:
    z0, z1, yf, w = E["column_top_z"], E["head_top_z"], E["column_y_front"], E["column_wall"]
    s = tube_section(z0, z1, CLEAR_M4)
    s = s.union(box(-1.5, 1.5, yf + 1, E["column_y_back"] - 1, z0, z1))  # halves the bridge span
    s = s.union(box(-42, 42, 48, yf + 1, SHELF_Z, SHELF_Z + 4))
    for x in (-42, 38.8):
        gusset = cq.Workplane("YZ", origin=(x, 0, 0)).polyline(
            [(yf + 1, SHELF_Z), (48, SHELF_Z), (48, SHELF_Z + 8), (yf + 1, z1 - 3)]).close().extrude(w)
        s = s.union(gusset)
    half = A["servo_spacing"] / 2
    for x in (-half, half):
        s = s.cut(servo_cut(x, A["servo_y"], SHELF_Z - 1, SHELF_Z + 5))
    for z in (z0 + 8, z0 + 20):
        s = s.cut(cyl_x(112, z, -46, -33, TAP_M3))
    s = s.cut(box(-20, -8, yf - 1, yf + w + 1, SHELF_Z + 8, SHELF_Z + 20))  # tube and cable exits
    s = s.cut(box(8, 20, yf - 1, yf + w + 1, SHELF_Z + 8, SHELF_Z + 20))
    return Part("head", s, "PETG", "core", (-90, 0, 0), note="print on its back; longest bridge 41 mm")


def cap() -> Part:
    z = E["head_top_z"]
    s = box(-45, 45, E["column_y_front"], E["column_y_back"], z, z + 4).edges("|Z").fillet(4)
    for x, y in CORNERS:
        s = s.cut(cyl(x, y, z - 1, z + 5, CLEAR_M4))
    return Part("cap", s, "PETG", "core", (0, 0, 0), note="core build only; the grinder mast replaces it")


def dripper_fork() -> Part:
    d = SPEC["dripper"]
    z1 = E["dripper_seat_z"]
    z0 = z1 - FORK_T
    r_out, r_in = d["base_diameter"] / 2 + 5, d["nose_diameter"] / 2 + 2
    s = cyl(0, 0, z0, z1, 2 * r_out).union(box(-17, 17, 0, DRIP_FREE[1] + 8, z0, z1))
    s = s.cut(cyl(0, 0, z0 - 1, z1 + 1, 2 * r_in)).cut(box(-r_in, r_in, -r_out - 1, 0, z0 - 1, z1 + 1))
    lip = cyl(0, 0, z1 - 1, z1 + 2.5, 2 * r_out).cut(cyl(0, 0, z1 - 2, z1 + 3, 2 * r_out - 6))
    lip = lip.cut(box(-r_in, r_in, -r_out - 1, 0, z1 - 2, z1 + 4))
    s = s.union(lip)
    for y in DRIP_FREE:
        s = s.cut(cyl(0, y, z0 - 1, z1 + 4, CELL_HOLE)).cut(cyl(0, y, z1 - 4, z1 + 4, CELL_HEAD))
    return Part("dripper_fork", s, "ASA", "core", (0, 0, 0), note="hot zone: ASA or ABS, 6 walls")


def parts() -> list[Part]:
    return [base(), base_plate(), drip_collar(), platform(), column(), back_panel(), head(), cap(), dripper_fork()]
