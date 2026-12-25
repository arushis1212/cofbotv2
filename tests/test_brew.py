"""End-to-end brews: the compiled firmware against the simulated machine."""

import pytest

from cofbot.sim.plant import Scenario, run


@pytest.fixture(scope="module")
def nominal():
    return run(Scenario(), trace=True)


def test_nominal_brew_finishes_without_fault(nominal):
    assert (nominal["state"], nominal["fault"]) == ("done", "none")


def test_nominal_brew_hits_ratio_and_strength(nominal):
    assert nominal["grounds_g"] == pytest.approx(20, abs=0.6)
    assert nominal["water_in_g"] / nominal["grounds_g"] == pytest.approx(16, abs=0.35)
    assert 18 <= nominal["extraction_pct"] <= 22


def test_no_water_misses_the_dripper_or_funnel(nominal):
    assert nominal["spill_g"] < 0.05


def test_water_reaches_the_bed_in_the_sca_window(nominal):
    tr = nominal["trace"]
    pouring = [c for c, s, f in zip(tr.nozzle_c, tr.state, tr.flow) if s == "pour" and f > 3]
    assert min(pouring) >= 90 and max(pouring) <= 96


def test_kettle_never_heats_on_a_stale_probe(nominal):
    tr = nominal["trace"]
    grinding = [p for p, s in zip(tr.plug, tr.state) if s == "grind"]
    assert not any(grinding[10:])  # allow the off command to arrive


def test_everything_is_off_after_the_brew(nominal):
    assert not nominal["plug_on"] and nominal["pump_after"] == 0 and nominal["grinder_after"] == 0


def test_preground_mode_skips_the_grinder():
    r = run(Scenario(settings=(18, 16, 94, 330, 0), preground_g=18, beans_g=0, dripper_g=130.2))
    assert r["state"] == "done" and r["durations"]["grind"] == 0
    assert r["water_in_g"] / 18 == pytest.approx(16, abs=0.6)


def test_short_hopper_scales_water_to_the_real_dose():
    r = run(Scenario(beans_g=16))
    assert r["state"] == "done"
    assert r["water_in_g"] / r["grounds_g"] == pytest.approx(16, abs=0.4)


def test_a_clearable_jam_is_reversed_out():
    r = run(Scenario(jam_at_rev=20))
    assert r["state"] == "done" and r["grounds_g"] == pytest.approx(20, abs=0.7)


def test_slow_filter_is_reported_not_hidden():
    r = run(Scenario(clog=0.12))
    assert r["state"] == "done" and r["slow_drain"]


def test_light_roast_torque_still_grinds():
    assert run(Scenario(torque=3.0))["state"] == "done"


def test_high_altitude_kettle_does_not_wait_for_an_impossible_temperature():
    r = run(Scenario(altitude_m=1500, settings=(20, 16, 92.5, 330, 1)))
    assert r["state"] == "done" and r["latched"]


def test_water_test_runs_everything_without_coffee():
    from cofbot.sim.firmware import Settings, drink_settings

    s = drink_settings("water_test")
    values = tuple(getattr(s, n) for n, _ in Settings._fields_)
    r = run(Scenario(settings=values, beans_g=0, preground_g=0))
    assert r["state"] == "done" and r["durations"]["grind"] == 0
    assert 225 <= r["water_in_g"] <= 250 and r["spill_g"] < 0.1


def test_overfilled_dripper_is_refused():
    r = run(Scenario(settings=(18, 16, 94, 330, 0), preground_g=40, beans_g=0))
    assert r["fault"] == "no_dripper" and r["water_in_g"] == 0
