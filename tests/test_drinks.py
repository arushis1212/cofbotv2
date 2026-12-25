"""Iced drinks made by the real firmware on the simulated machine."""

import pytest

from cofbot.sim.drinks import JAR_BRIM_ML, Kitchen, make, milk_flow, settle
from cofbot.sim.firmware import Panel, Settings, drink_settings, valid
from cofbot.sim.plant import Scenario
from cofbot.spec import load_spec

DRINKS = load_spec()["drinks"]
MODES = [(d, m, w) for d in ("cereal_latte", "matcha_latte") for m in (True, False) for w in ((True, False) if d == "matcha_latte" else (False,))]


@pytest.fixture(scope="module")
def made():
    return {mode: make(Kitchen(mode[0], auto_milk=mode[1], auto_whisk=mode[2])) for mode in MODES}


@pytest.mark.parametrize("mode", MODES)
def test_every_mode_finishes_on_target(made, mode):
    r, want = made[mode], DRINKS["matcha" if mode[0] == "matcha_latte" else "latte"]
    assert (r["state"], r["fault"]) == ("done", "none")
    assert r["milk_g"] == pytest.approx(want["milk"], abs=8)
    assert want["ice"] <= r["ice_g"] < want["ice"] + 30
    assert r["spill_g"] < 0.1 and r["milk_on_lid_g"] == 0


@pytest.mark.parametrize("mode", MODES)
def test_drink_is_cold_and_fits_the_jar(made, mode):
    r = made[mode]
    assert r["drink_c"] < 4 and r["ice_left_g"] > 25 and r["fill_ml"] < JAR_BRIM_ML - 30


@pytest.mark.parametrize("mode", MODES)
def test_everything_is_off_afterwards(made, mode):
    r = made[mode]
    assert not r["plug_on"] and r["pump_after"] == 0 and not r["valve_open_at_end"]


def test_latte_has_about_a_double_espresso_of_coffee(made):
    assert 2.8 <= made["cereal_latte", True, False]["coffee_solids_g"] <= 3.8


def test_matcha_water_is_near_80_and_whisked(made):
    r = made["matcha_latte", True, True]
    assert 77 <= r["water_mean_c"] <= 84 and r["water_in_g"] == pytest.approx(60, abs=4) and r["whisk_s"] == pytest.approx(20, abs=1)


def test_order_of_prompts(made):
    assert made["cereal_latte", False, False]["prompts"] == ["add_ice", "fit_dripper", "add_milk", "wash_up"]
    assert made["matcha_latte", True, True]["prompts"] == ["lift_lid", "add_ice", "wash_up"]
    assert made["matcha_latte", False, False]["prompts"] == ["whisk_by_hand", "add_milk", "add_ice", "wash_up"]


def test_matcha_straight_after_coffee_asks_for_cold_water():
    r = make(Kitchen("matcha_latte", kettle_start_c=95))
    assert r["state"] == "done" and r["prompts"][0] == "add_cold_water" and r["water_mean_c"] <= 86


def test_ignoring_the_cold_water_request_times_out_safely():
    r = make(Kitchen("matcha_latte", kettle_start_c=99, adds_cold_water=False))
    assert r["water_in_g"] == 0 or r["water_mean_c"] <= 86
    assert not r["plug_on"] and r["pump_after"] == 0


FAULTS = {
    "milk_bottle_empty": (Kitchen("cereal_latte", bottle_g=40), "no_milk"),
    "valve_stuck_open": (Kitchen("cereal_latte", valve_stuck_open=True), "valve_leak"),
    "dripper_under_whisk_lid": (Kitchen("matcha_latte", dripper_left_on=True), "wrong_setup"),
    "jar_pulled_during_milk": (Kitchen("matcha_latte", pulls_jar_during_milk=True), "cup_moved"),
    "person_walks_away": (Kitchen("cereal_latte", walks_away=True), "timeout"),
    "person_leaves_whisk_lid": (Kitchen("matcha_latte", walks_away=True), "timeout"),
}


@pytest.mark.parametrize("name", FAULTS)
def test_drink_fault_is_caught_and_safe(name):
    kitchen, fault = FAULTS[name]
    r = make(kitchen)
    assert (r["state"], r["fault"]) == ("fault", fault)
    assert not r["plug_on"] and r["pump_after"] == 0
    assert r["fill_ml"] < JAR_BRIM_ML  # one drink in the bottle can never overflow the jar


def test_forgetting_the_lid_or_dripper_does_not_ruin_the_drink():
    lid = make(Kitchen("matcha_latte", forgets_lid_once=True))
    dripper = make(Kitchen("cereal_latte", forgets_dripper_once=True))
    assert lid["state"] == dripper["state"] == "done" and lid["milk_on_lid_g"] == 0


@pytest.mark.parametrize("at", [100, 430, 460])
def test_dead_controller_mid_drink_cannot_overflow_the_jar(at):
    r = make(Kitchen("cereal_latte"), Scenario(cup_g=320, mcu_dies_at=at))
    assert not r["plug_on"] and r["fill_ml"] < JAR_BRIM_ML


def test_unsafe_drink_settings_are_refused():
    good = drink_settings("matcha_latte", True, True)
    assert valid(good)
    for change in ({"temp_c": 100}, {"shot_g": 300}, {"milk_g": 900}, {"ice_g": float("nan")}, {"drink": 7}):
        fields = {n: getattr(good, n) for n, _ in Settings._fields_} | change
        assert not valid(Settings(**fields)), change


def test_button_means_go_on_only_while_waiting():
    p = Panel()
    p.update(0, state="ask")
    p.update(100, state="ask", button=1)
    out = p.update(300, state="ask")
    assert out.next and not out.stop
    p.update(400, state="ask", button=1)
    held = [p.update(t, state="ask", button=1) for t in range(450, 2600, 50)]
    assert sum(o.stop for o in held) == 1 and not p.update(2700, state="ask").next
    assert p.update(2800, state="ask", web_next=1).next and not p.update(2850, state="milk", web_next=1).next


def test_ice_melts_with_conserved_heat():
    melted, temp = settle([(100, 50)], 1000)
    assert melted == pytest.approx(100 * 4.1 * 50 / 334) and temp == pytest.approx(0, abs=1e-9)
    assert settle([(100, 50)], 0) == (0, pytest.approx(50))


def test_milk_flow_falls_as_the_bottle_empties():
    assert milk_flow(200) > milk_flow(50) > milk_flow(0) == 0


def test_pressing_early_keeps_the_drink():
    r = make(Kitchen("cereal_latte", presses_early_g=80))
    assert r["state"] == "done" and 80 <= r["ice_g"] < 110


def test_grabbing_the_jar_during_spin_down_is_fine():
    r = make(Kitchen("matcha_latte", grabs_jar_early=True))
    assert r["state"] == "done" and r["milk_on_lid_g"] == 0


def test_latte_refuses_to_start_with_the_dripper_on():
    r = make(Kitchen("cereal_latte", dripper_left_on=True))
    assert r["fault"] == "wrong_setup" and r["ice_g"] == 0


@pytest.mark.parametrize(("grams", "ok"), [(20, True), (0, False), (35, False)])
def test_hand_ground_latte_checks_the_coffee_before_heating(grams, ok):
    settings = drink_settings("cereal_latte", True)
    settings.use_grinder = 0
    r = make(Kitchen("cereal_latte"), Scenario(cup_g=320, preground_g=grams), settings)
    assert (r["state"] == "done") is ok
    if not ok:
        assert r["durations"]["heat"] == 0 and r["fault"] == "timeout"


def test_press_while_adding_ice_is_never_a_stop():
    p = Panel()
    p.update(0, state="ice", waiting=True)
    p.update(100, state="ice", button=1, waiting=True)
    out = p.update(300, state="ice", waiting=True)
    assert out.next and not out.stop
