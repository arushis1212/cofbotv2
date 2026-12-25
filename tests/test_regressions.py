"""Defects found in code review. Each test failed before its fix."""

import pytest

from cofbot.sim.firmware import Controller, Panel, PlugLease, Settings
from cofbot.sim.plant import Scenario, run

LATER = 2_000_000  # ms: a second brew on the same controller


def test_hot_water_landing_on_the_scales_during_heating_stops_the_pump():
    r = run(Scenario(arm_stuck_over_bed=True))
    assert r["fault"] == "overflow" and r["water_in_g"] < 40


def test_second_brew_refuses_a_cup_that_was_never_emptied():
    ctl = Controller()
    assert run(Scenario(cup_g=150), ctl=ctl)["state"] == "done"
    second = run(Scenario(cup_g=430, clock_start_ms=LATER), ctl=ctl)
    assert second["fault"] == "cup_full" and second["water_in_g"] == 0


def test_second_brew_is_accepted_after_the_cup_was_lifted():
    ctl = Controller()
    run(Scenario(cup_g=150), ctl=ctl)
    run(Scenario(cup_g=0, stop_at=0.6, clock_start_ms=LATER), ctl=ctl, limit_s=0.9)
    assert run(Scenario(cup_g=150, clock_start_ms=2 * LATER), ctl=ctl)["state"] == "done"


def test_full_mug_is_refused_even_after_a_reboot():
    assert run(Scenario(cup_g=600))["fault"] == "no_cup"


@pytest.mark.parametrize("seconds_before_wrap", [100, 215, 300])
def test_clock_wrap_mid_brew_is_harmless(seconds_before_wrap):
    r = run(Scenario(clock_start_ms=2**32 - 1000 * seconds_before_wrap, jam_at_rev=20))
    assert r["state"] == "done" and r["time_s"] < 620


def test_restart_after_abort_waits_for_a_fresh_probe_reading():
    ctl = Controller()
    assert run(Scenario(stop_at=100), ctl=ctl)["fault"] == "stopped"
    tr = run(Scenario(stop_at=0.25, clock_start_ms=LATER), ctl=ctl, trace=True)["trace"]
    began = tr.state.index("heat")
    assert not any(tr.plug[began:began + 5])  # first 2.5 s of circulation


def hold(panel, start_ms, seconds, **kw):
    outs = [panel.update(start_ms + ms, button=1, **kw) for ms in range(0, int(seconds * 1000), 50)]
    return [*outs, panel.update(start_ms + int(seconds * 1000), **kw)]


def armed_panel():
    p = Panel()
    p.update(0)
    assert hold(p, 100, 2.5)[-1].armed
    return p


def test_short_press_starts_once():
    p = Panel()
    p.update(0)
    assert sum(o.start for o in hold(p, 100, 0.2)) == 1


def test_stop_acts_on_press_not_release():
    p = Panel()
    p.update(0, state="pour")
    outs = hold(p, 100, 3, state="pour")
    assert outs[0].stop == 1 and not any(o.start or o.armed for o in outs)


def test_remote_start_needs_the_physical_hold_and_works_once():
    assert Panel().update(100, web_start=1).start == 0
    p = armed_panel()
    first = p.update(9000, web_start=1)
    assert first.start and first.remote and not first.armed
    assert p.update(9050, web_start=1).start == 0


def test_web_stop_disarms_and_beats_a_start_in_the_same_tick():
    p = armed_panel()
    both = p.update(9000, web_start=1, web_stop=1)
    assert not both.start and not both.armed


def test_web_cannot_clear_a_fault_and_faults_disarm():
    p = armed_panel()
    out = p.update(9000, state="fault", web_stop=1)
    assert out.stop == 0 and out.armed == 0
    assert p.update(9050, state="fault", button=1).stop == 1


def test_arming_expires():
    assert not armed_panel().update(13 * 3600 * 1000).armed


def test_plug_switched_on_by_hand_is_switched_off_again():
    p = PlugLease()
    for ms in range(0, 10_000, 1000):
        p.update(ms, False)
    assert p.update(10_000, False) == 0
    assert p.update(13_000, False, reported_on=True) == 2


def test_settings_cannot_change_mid_brew():
    ctl = Controller()
    assert ctl.configure(Settings(18, 15, 92, 330, 1))
    assert not ctl.configure(Settings(18, 15, 130, 330, 1))
    run(Scenario(stop_at=1e9), ctl=ctl, limit_s=20)
    assert not ctl.configure(Settings(18, 15, 92, 330, 1))
