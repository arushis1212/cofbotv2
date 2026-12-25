"""Geometry rules that must hold for every printed part."""

import pytest

from cofbot.cad import arm, assembly, frame, grinder, iced
from cofbot.spec import ROOT, load_spec
from scripts.check_cad import overlap, printability


def test_every_part_is_one_valid_solid_that_fits_the_bed():
    bad = [r["part"] for r in printability() if not (r["valid"] and r["solids"] == 1 and r["fits"])]
    assert bad == []


def test_part_names_are_unique():
    names = [p.name for p in assembly.all_parts()]
    assert len(names) == len(set(names))


def test_hot_zone_parts_are_not_petg():
    material = {p.name: p.material for p in assembly.all_parts()}
    assert {material[n] for n in ("dripper_fork", "distal_left", "distal_right", "funnel_arm", "pinch_valve", "shutter")} == {"ASA"}


def test_cup_clears_the_dripper_fork():
    e = load_spec()["envelope"]
    assert e["platform_top_z"] + e["max_cup_height"] < e["dripper_seat_z"] - frame.FORK_T - 2


@pytest.mark.parametrize("xy", [(0, 0), (22, 0), (-22, 0), (0, 22), (0, -22)])
def test_links_do_not_hit_each_other(xy):
    links = list(arm.links_at(xy).values())
    assert all(overlap(a, b) < 1 for i, a in enumerate(links) for b in links[i + 1:])


def test_overlap_detects_a_collision():
    column = frame.column().solid
    assert overlap(column, column.translate((5, 0, 0))) > 100


def drill(solid, x, y, z0, z1, d=2.0):
    """Volume a straight rod removes: zero means the hole is open all the way."""
    from cofbot.cad.common import cyl

    return overlap(solid, cyl(x, y, z0, z1, d))


def test_shutter_screws_pass_the_mount_and_land_in_the_clamp():
    y = grinder.SHUTTER_PIVOT[1] + 36
    z = grinder.CLAMP_Z[0]
    for x in grinder.SHUTTER_SCREWS:
        assert drill(grinder.shutter_mount().solid, x, y, z - 8, z) == 0
        clamp = grinder.clamp().solid
        assert drill(clamp, x, y, z, z + 5) == 0 and drill(clamp, x, y, z, z + 5, d=8) > 50  # hole, with plastic round it


def test_grinder_bracket_screws_can_be_reached_from_behind():
    from cofbot.cad.common import cyl_y

    e = load_spec()["envelope"]
    for x in (-28, 28):
        for z in (grinder.CLAMP_Z[0] + 5, grinder.CLAMP_Z[1] + 11):
            assert overlap(grinder.mast().solid, cyl_y(x, z, e["column_y_front"], e["column_y_back"] + 2, 4)) == 0


def test_long_head_bolts_pass_straight_through():
    from cofbot.cad.common import CORNERS

    e = load_spec()["envelope"]
    for x, y in CORNERS:
        assert drill(frame.head().solid, x, y, e["column_top_z"], e["head_top_z"], 4) == 0
        assert drill(iced.riser().solid, x, y, e["base_z"], e["base_z"] + iced.RISER, 4) == 0


def test_shutter_pulses_swing_it_away_from_the_arm_servos():
    """Shaft-down servos turn clockwise (from above) as the pulse grows; check_cad clears the anticlockwise swing."""
    import re

    source = (ROOT / "firmware/src/main.cpp").read_text()
    opened, closed = (float(re.search(rf"{name} = (\d+)", source)[1]) for name in ("kShutterOpenUs", "kShutterClosedUs"))
    assert load_spec()["arm"]["servo_direction"] * (opened - closed) > 0


def test_milk_hose_is_shut_at_dead_centre_and_free_when_open():
    import math
    import re

    source = (ROOT / "firmware/src/main.cpp").read_text()
    opened, closed = (float(re.search(rf"{name} = (\d+)", source)[1]) for name in ("kValveOpenUs", "kValveClosedUs"))
    w, c = load_spec()["water"], load_spec()["iced"]
    wall = w["tube_od"] - w["tube_id"]

    def gap(us):
        turn = math.radians((us - closed) * 180 / 2000)
        return iced.ANVIL_X - (iced.CRANK_X + c["crank_radius"] * math.cos(turn) + iced.ROLLER / 2)

    assert wall * 0.85 < gap(closed) <= wall and gap(opened) > w["tube_od"]


def test_booster_is_too_light_to_pass_for_a_cup():
    grams = sum(s.Volume() for s in iced.cup_booster().solid.solids().vals()) / 1000 * 1.27  # solid PETG, worst case
    assert grams < 45


def test_whisk_reaches_the_bottom_but_the_handle_stays_out_of_the_drink():
    c = load_spec()["iced"]
    handle = 13 + c["frother_shaft"]  # above the platform
    assert handle > 8 + 20 + 30  # base glass, 20 mm of liquid, 30 mm of air
    assert handle + 40 < c["jar_height"] + c["cap_height"] + iced.GRIP + 40 <= 13 + c["frother_length"]
