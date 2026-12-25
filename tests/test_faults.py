"""Every injected fault must end with heat, pump and grinder off."""

import pytest

from cofbot.sim.plant import Scenario, run

CASES = {
    "no_cup": Scenario(cup_g=0.0),
    "no_dripper": Scenario(dripper_g=0.0),
    "old_grounds": Scenario(dripper_g=195.0),
    "cup_removed_pouring": Scenario(cup_removed_at_state="pour"),
    "cup_removed_draining": Scenario(cup_removed_at_state="drain"),
    "wifi_lost_heating": Scenario(wifi_lost_at=60),
    "probe_unplugged": Scenario(probe_fails_at=60),
    "probe_stuck": Scenario(probe_stuck_at=70),
    "scale_dead": Scenario(scale_fails_at=300),
    "kettle_switch_off": Scenario(kettle_latched=False),
    "kettle_empty": Scenario(kettle_g=50.0),
    "kettle_runs_dry": Scenario(kettle_g=250.0),
    "tube_blocked": Scenario(tube_blocks_at_state="pour"),
    "grinder_jammed": Scenario(jam_at_rev=20, jam_clears=False),
    "no_beans": Scenario(beans_g=0.0),
    "lid_open": Scenario(lid_open=True),
    "user_stop": Scenario(stop_at=100),
}
EXPECTED = {
    "no_cup": {"no_cup"}, "no_dripper": {"no_dripper"}, "old_grounds": {"no_dripper"}, "cup_removed_pouring": {"cup_moved"},
    "cup_removed_draining": {"cup_moved"}, "wifi_lost_heating": {"plug_offline"}, "probe_unplugged": {"temp_fault"},
    "probe_stuck": {"no_heat"}, "scale_dead": {"scale_fault"}, "kettle_switch_off": {"kettle_off"}, "kettle_empty": {"no_heat", "kettle_off"},
    "kettle_runs_dry": {"no_flow"}, "tube_blocked": {"no_flow"}, "grinder_jammed": {"grinder_jam"}, "no_beans": {"beans_empty"},
    "lid_open": {"lid_open"}, "user_stop": {"stopped"},
}


@pytest.mark.parametrize("name", CASES)
def test_fault_is_detected_and_machine_is_safe(name):
    r = run(CASES[name])
    assert r["state"] == "fault" and r["fault"] in EXPECTED[name], r["fault"]
    assert not r["plug_on"] and r["pump_after"] == 0 and r["grinder_after"] == 0
    assert r["plug_on_after_end_s"] <= 15.5  # worst case is one lease


@pytest.mark.parametrize("frozen_at", [70, 120, 160, 186])
def test_stuck_probe_always_ends_with_the_plug_off(frozen_at):
    r = run(Scenario(probe_stuck_at=frozen_at))
    assert r["state"] in ("fault", "done") and not r["plug_on"] and r["plug_on_after_end_s"] <= 15.5
    if frozen_at == 70:  # caught early enough to beat the kettle's own steam switch
        assert r["max_kettle_c"] < 99


def test_dead_controller_cannot_leave_the_kettle_on():
    r = run(Scenario(mcu_dies_at=60))
    assert not r["plug_on"] and r["plug_on_after_end_s"] <= 15.1


def test_spill_when_cup_is_pulled_is_small():
    assert run(CASES["cup_removed_pouring"])["spill_g"] < 60
