"""Physics models: conservation laws, limits and known reference values."""

import math

import numpy as np
import pytest

from cofbot.sim import hydraulics as h
from cofbot.sim import kinematics as k
from cofbot.sim import thermal as th
from cofbot.sim.extraction import FAST_FRACTION, SLOW_FRACTION, BedConfig, BrewBed, PourPlan, simulate_pour


def test_boiling_points_match_reference():
    assert th.boiling_point(0) == pytest.approx(100, abs=0.1)
    assert th.boiling_point(1500) == pytest.approx(95.0, abs=0.4)


def test_vapor_pressure_matches_steam_tables():
    assert th.vapor_pressure(95) == pytest.approx(84.6, abs=0.5)


def test_kettle_energy_balance():
    s = th.Kettle(loss_wk=0.0)
    for _ in range(2000):
        s = s.step(0.05, True)
    gained = (s.water_g * th.CP_WATER + s.shell_jk) * (s.temp - th.AMBIENT) + s.element_jk * (s.element_temp - th.AMBIENT)
    assert gained == pytest.approx(1500 * 100, rel=0.01)


def test_tube_loss_vanishes_at_high_flow():
    assert th.tube_outlet_temp(95, 1000, 1) == pytest.approx(95, abs=0.01)
    assert th.tube_outlet_temp(95, 2, 1) < th.tube_outlet_temp(95, 5, 1) < 95


def test_wall_temperature_is_bounded():
    hot, cold = th.wall_temperature(90, 3, 0.2, 200, 10)
    assert th.AMBIENT < cold < hot < 90


def test_pump_flow_is_monotonic_and_zero_when_starved():
    flows = [h.pump_flow(d, 200) for d in np.linspace(0, 1, 11)]
    assert flows[0] == 0 and all(b >= a for a, b in zip(flows, flows[1:]))


def test_laminar_friction_matches_hagen_poiseuille():
    q, d, length = 1.0, 4.0, 1000.0
    expected = 128 * h.MU * (length / 1e3) * (q / 1e3 / h.RHO) / (math.pi * (d / 1e3) ** 4) / 1e3
    assert h.friction_kpa(q, d, length) == pytest.approx(expected, rel=1e-6)


def test_jet_stays_whole_over_the_fall():
    assert h.jet_state(5, 4, 90)["breakup_mm"] > 90


def test_bed_conserves_water_and_solids():
    bed = BrewBed(BedConfig())
    for i in range(1500):
        bed.step(0.1, (5, -3), 5.0 if i < 600 else 0.0, 94)
    assert bed.in_water == pytest.approx(bed.bed_water + bed.out_water, rel=1e-9)
    left = (bed.fast + bed.slow).sum() + bed.solute.sum() + bed.out_solids
    assert left == pytest.approx(20 * (FAST_FRACTION + SLOW_FRACTION), rel=1e-9)


def test_extraction_moves_the_right_way():
    base = simulate_pour(PourPlan())
    assert simulate_pour(PourPlan(temp=80))["extraction_pct"] < base["extraction_pct"]
    assert simulate_pour(PourPlan(water=240))["extraction_pct"] < base["extraction_pct"]


def test_forward_inverts_inverse():
    arm = k.Arm.from_spec()
    for p in k.disc_grid(32):
        assert k.forward(arm, k.inverse(arm, p)) == pytest.approx(p, abs=1e-6)


def test_unreachable_raises():
    with pytest.raises(k.Unreachable):
        k.inverse(k.Arm.from_spec(), (400, 0))
