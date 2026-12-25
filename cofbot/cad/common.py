"""Shared CAD helpers and the part record."""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

CLEAR_M3, TAP_M3 = 3.4, 2.8  # M3 screws cut their own thread in 2.8 mm holes
CLEAR_M4, TAP_M4 = 4.5, 3.6
CELL_HOLE, CELL_HEAD = 5.5, 9.8  # load-cell screws: some bars are M4, some M5, so fit either (washer under M4)
CORNERS = tuple((x, y) for x in (-40.0, 40.0) for y in (100.0, 140.0))


@dataclass(frozen=True)
class Part:
    """One printed part, modelled in its installed position."""

    name: str
    solid: cq.Workplane
    material: str
    kit: str  # "core" or "grinder"
    turn: tuple[float, float, float] = (0, 0, 0)  # degrees about x, y, z for printing
    qty: int = 1
    note: str = ""

    def printable(self) -> cq.Workplane:
        s = self.solid
        for axis, deg in zip(((1, 0, 0), (0, 1, 0), (0, 0, 1)), self.turn):
            if deg:
                s = s.rotate((0, 0, 0), axis, deg)
        bb = s.val().BoundingBox()
        return s.translate((-bb.xmin - bb.xlen / 2, -bb.ymin - bb.ylen / 2, -bb.zmin))


def box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> cq.Workplane:
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl(x: float, y: float, z0: float, z1: float, d: float) -> cq.Workplane:
    return cq.Workplane("XY", origin=(x, y, z0)).circle(d / 2).extrude(z1 - z0)


def cyl_y(x: float, z: float, y0: float, y1: float, d: float) -> cq.Workplane:
    """Cylinder along +y, used for horizontal screw holes."""
    return cq.Workplane("XZ", origin=(x, y0, z)).circle(d / 2).extrude(-(y1 - y0))


def cyl_x(y: float, z: float, x0: float, x1: float, d: float) -> cq.Workplane:
    return cq.Workplane("YZ", origin=(x0, y, z)).circle(d / 2).extrude(x1 - x0)


def tube_section(z0: float, z1: float, hole: float) -> cq.Workplane:
    """The 90 x 50 column profile with four solid corner posts and bolt holes."""
    from cofbot.spec import load_spec

    e = load_spec()["envelope"]
    hx, y0, y1, w = e["column_x"] / 2, e["column_y_front"], e["column_y_back"], e["column_wall"]
    body = box(-hx, hx, y0, y1, z0, z1).edges("|Z").fillet(4)
    cavity = box(-hx + w, hx - w, y0 + w, y1 - w, z0, z1)
    for x, y in CORNERS:
        cavity = cavity.cut(box(x - 5, x + 5, y - 5, y + 5, z0, z1))
    body = body.cut(cavity)
    for x, y in CORNERS:
        body = body.cut(cyl(x, y, z0, z1, hole))
    return body
