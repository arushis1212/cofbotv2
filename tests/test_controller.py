"""Unit tests of the C++ core through its C interface."""

import math

import numpy as np
import pytest

from cofbot.sim import kinematics as k
from cofbot.sim.firmware import Controller, Inputs, PlugLease, Settings, solve, valid
from cofbot.spec import load_spec
from scripts import gen_config


def quiet(ms, **kw):
    base = dict(ms=ms, bed_g=131, cup_g=300, water_c=22, bed_ok=1, cup_ok=1, water_ok=1, plug_ok=1, lid_closed=1)
    return Inputs(**{**base, **kw})


def test_generated_config_is_current():
    assert gen_config.HEADER.read_text() == gen_config.render()


@pytest.mark.parametrize("xy", [(0, 0), (22, 5), (-20, -12), (0, 30), (-84, 14)])
def test_cpp_and_python_kinematics_agree(xy):
    arm = k.Arm.from_spec()
    expected = k.servo_pulse(arm, k.inverse(arm, xy), gen_config.joint_centers())
    assert solve(*xy) == pytest.approx(tuple(expected), abs=0.6)


@pytest.mark.parametrize("xy", [(0, 400), (300, 0), (math.nan, 0), (-18, 76)])
def test_unreachable_targets_are_refused(xy):
    assert solve(*xy) is None


def test_every_pose_stays_inside_servo_travel():
    spec = load_spec()["arm"]
    path = [*k.disc_grid(spec["pour_radius_max"]), *np.linspace((0, 0), spec["purge_xy"], 40)]
    pulses = np.array([solve(*p) for p in path], float)
    assert pulses.min() > 600 and pulses.max() < 2400


def test_outputs_are_off_until_start():
    out = Controller().step(quiet(0))
    assert (out.pump, out.grinder, out.heat) == (0, 0, 0)


def test_stop_clears_a_fault():
    c = Controller()
    c.step(quiet(0))
    c.step(quiet(50, start=1))
    assert c.step(quiet(100, stop=1)).state == 9
    assert c.step(quiet(150, stop=1)).state == 0


def test_nan_weight_is_a_scale_fault():
    c = Controller()
    c.step(quiet(0))
    c.step(quiet(50, start=1))
    assert c.step(quiet(100, bed_g=math.nan)).fault == 1


@pytest.mark.parametrize("bad", [(0, 16, 95, 330, 1), (20, 50, 95, 330, 1), (20, 16, 130, 330, 1), (25, 20, 95, 200, 1),
                                 (math.nan, 16, 95, 330, 1)])
def test_bad_settings_are_rejected(bad):
    assert not valid(Settings(*bad))


def test_plug_lease_renews_early_and_repeats_off():
    p = PlugLease()
    actions = [p.update(ms, True) for ms in range(0, 20001, 1000)]
    on_times = [i for i, a in enumerate(actions) if a == 1]
    assert max(np.diff(on_times)) <= 5 < PlugLease.LEASE_S
    assert [p.update(ms, False) for ms in range(21000, 40000, 1000)].count(2) == 3
