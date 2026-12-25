"""Geometry rules that must hold for every printed part."""

import pytest

from cofbot.cad import arm, assembly, frame
from cofbot.spec import load_spec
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
