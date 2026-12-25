"""Compile the real C++ brew controller and call it from Python."""

from __future__ import annotations

import ctypes as ct
import hashlib
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from cofbot.spec import ROOT

CORE = ROOT / "firmware" / "lib" / "brewcore"
STATES = ("idle", "check", "heat", "grind", "temper", "pour", "wait", "drain", "done", "fault",
          "ask", "ice", "whisk", "milk")
FAULTS = ("none", "scale_fault", "no_dripper", "no_cup", "cup_moved", "temp_fault", "plug_offline", "kettle_off", "no_heat",
          "over_temp", "grinder_jam", "beans_empty", "lid_open", "no_flow", "overflow", "timeout", "stopped", "cup_full", "no_milk", "valve_leak", "wrong_setup")
PROMPTS = ("none", "add_ice", "fit_dripper", "add_cold_water", "whisk_by_hand", "lift_lid", "add_milk", "wash_up")
DRINKS = ("pour_over", "cereal_latte", "matcha_latte", "water_test")
f, i, u = ct.c_float, ct.c_int32, ct.c_uint32


class Settings(ct.Structure):
    _fields_ = [("dose_g", f), ("ratio", f), ("temp_c", f), ("cup_limit_g", f), ("use_grinder", i),
                ("drink", i), ("shot_g", f), ("ice_g", f), ("milk_g", f), ("auto_milk", i), ("auto_whisk", i)]


class Inputs(ct.Structure):
    _fields_ = [("ms", u), *((n, f) for n in ("bed_g", "cup_g", "water_c", "plug_w", "grind_a")),
                *((n, i) for n in ("bed_ok", "cup_ok", "water_ok", "plug_ok", "plug_on", "lid_closed", "start", "stop", "next"))]


class Outputs(ct.Structure):
    _fields_ = [*((n, f) for n in ("servo_left_us", "servo_right_us", "pump", "grinder", "whisk")),
                *((n, i) for n in ("shutter_open", "valve_open", "heat", "beep", "state", "fault", "slow_drain", "prompt", "waiting")),
                *((n, f) for n in ("poured_g", "target_g", "dose_g", "flow_gps", "nozzle_x", "nozzle_y", "remaining_g"))]


class PanelIn(ct.Structure):
    _fields_ = [("ms", u), *((n, i) for n in ("button", "web_start", "web_stop", "web_next", "state", "waiting"))]


class PanelOut(ct.Structure):
    _fields_ = [(n, i) for n in ("start", "stop", "remote", "armed", "next")]


@lru_cache(maxsize=1)
def library() -> ct.CDLL:
    sources = sorted(CORE.glob("*.cpp"))
    digest = hashlib.sha256(b"".join(p.read_bytes() for p in sorted(CORE.glob("*.[ch]*")))).hexdigest()[:16]
    out = Path(tempfile.gettempdir()) / f"libbrewcore-{digest}.so"
    if not out.exists():
        tmp = Path(tempfile.mkdtemp()) / out.name
        subprocess.run(["c++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-fPIC", *map(str, sources), "-o", str(tmp)], check=True)
        tmp.replace(out)  # atomic, so parallel test workers cannot load half a file
    lib = ct.CDLL(str(out))
    lib.cofbot_new.restype = lib.cofbot_plug_new.restype = ct.c_void_p
    lib.cofbot_new.argtypes = [ct.POINTER(Settings)]
    lib.cofbot_free.argtypes = lib.cofbot_plug_free.argtypes = [ct.c_void_p]
    lib.cofbot_step.argtypes = [ct.c_void_p, ct.POINTER(Inputs), ct.POINTER(Outputs)]
    lib.cofbot_solve.argtypes = [f, f, ct.POINTER(f), ct.POINTER(f)]
    lib.cofbot_plug_update.argtypes = [ct.c_void_p, u, ct.c_int, ct.c_int]
    lib.cofbot_panel_new.restype = ct.c_void_p
    lib.cofbot_panel_free.argtypes = [ct.c_void_p]
    lib.cofbot_panel_update.argtypes = [ct.c_void_p, ct.POINTER(PanelIn), ct.POINTER(PanelOut)]
    lib.cofbot_configure.argtypes = [ct.c_void_p, ct.POINTER(Settings)]
    lib.cofbot_valid.argtypes = [ct.POINTER(Settings)]
    lib.cofbot_drink.argtypes = [ct.c_int, ct.c_int, ct.c_int, ct.POINTER(Settings)]
    return lib


def drink_settings(name: str, auto_milk: bool = False, auto_whisk: bool = False) -> Settings:
    s = Settings()
    library().cofbot_drink(DRINKS.index(name), int(auto_milk), int(auto_whisk), ct.byref(s))
    return s


class Controller:
    def __init__(self, settings: Settings | None = None):
        self._lib = library()
        self._m = self._lib.cofbot_new(ct.byref(settings) if settings else None)

    def step(self, inputs: Inputs) -> Outputs:
        out = Outputs()
        self._lib.cofbot_step(self._m, ct.byref(inputs), ct.byref(out))
        return out

    def configure(self, settings: Settings) -> bool:
        return bool(self._lib.cofbot_configure(self._m, ct.byref(settings)))

    def __del__(self):
        if getattr(self, "_m", None):
            self._lib.cofbot_free(self._m)


class PlugLease:
    """0 nothing, 1 send on (with lease), 2 send off."""

    LEASE_S = 15.0

    def __init__(self):
        self._lib = library()
        self._p = self._lib.cofbot_plug_new()

    def update(self, ms: int, want: bool, reported_on: bool = False) -> int:
        return self._lib.cofbot_plug_update(self._p, ms, int(want), int(reported_on))

    def __del__(self):
        if getattr(self, "_p", None):
            self._lib.cofbot_plug_free(self._p)


class Panel:
    def __init__(self):
        self._lib = library()
        self._p = self._lib.cofbot_panel_new()

    def update(self, ms: int, state: str = "idle", button: int = 0, web_start: int = 0, web_stop: int = 0,
               web_next: int = 0, waiting: bool = False) -> PanelOut:
        out = PanelOut()
        self._lib.cofbot_panel_update(self._p, ct.byref(PanelIn(ms, button, web_start, web_stop, web_next, STATES.index(state), int(waiting or state == "ask"))), ct.byref(out))
        return out

    def __del__(self):
        if getattr(self, "_p", None):
            self._lib.cofbot_panel_free(self._p)


def solve(x: float, y: float) -> tuple[float, float] | None:
    left, right = f(), f()
    ok = library().cofbot_solve(x, y, ct.byref(left), ct.byref(right))
    return (left.value, right.value) if ok else None


def valid(settings: Settings) -> bool:
    return bool(library().cofbot_valid(ct.byref(settings)))
