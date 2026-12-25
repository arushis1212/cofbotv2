"""Smart-plug dead-man test. Talks to a Shelly Gen2+ plug over your network."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

LEASE_S, RENEW_S = 15.0, 5.0  # must match firmware/lib/brewcore/plug.h


class PlugError(RuntimeError):
    """The plug did not answer, or answered with something unexpected."""


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class Plug:
    host: str
    timeout: float = 2.0

    def call(self, method: str, **params) -> dict:
        query = urllib.parse.urlencode({k: str(v).lower() if isinstance(v, bool) else v for k, v in {"id": 0, **params}.items()})
        try:
            with urllib.request.urlopen(f"http://{self.host}/rpc/{method}?{query}", timeout=self.timeout) as reply:
                data = json.loads(reply.read())
        except (urllib.error.URLError, OSError, ValueError) as error:
            raise PlugError(f"No usable answer from the plug at {self.host} ({error}).") from error
        if not isinstance(data, dict):
            raise PlugError("The plug sent something unexpected. Is this a Shelly Gen2 or newer?")
        return data

    def is_on(self) -> bool:
        state = self.call("Switch.GetStatus").get("output")
        if not isinstance(state, bool):
            raise PlugError("The plug did not report on or off. Is this a Shelly Gen2 or newer?")
        return state


def seconds_until_off(plug: Plug, since: float, limit: float, poll: float) -> float | None:
    while time.monotonic() - since < limit:
        if not plug.is_on():
            return time.monotonic() - since
        time.sleep(poll)
    return None


def _expiry(name: str, took: float | None, lease: float, slack: float) -> Check:
    if took is None:
        return Check(name, False, f"still ON after {lease * 2:.0f} s. Do NOT use this plug with the kettle.")
    ok = lease * 0.8 <= took <= lease + slack
    return Check(name, ok, f"switched off after {took:.1f} s (want about {lease:.0f} s)")


def run_checks(plug: Plug, lease: float = LEASE_S, renew: float = RENEW_S, poll: float = 0.25, slack: float = 2.0) -> list[Check]:
    """Every check the kettle's safety relies on. Always leaves the plug off."""
    results = []
    try:
        config = plug.call("Switch.GetConfig")
        results.append(Check("Stays off after a power cut", config.get("initial_state") == "off",
                             f"power-on setting is '{config.get('initial_state')}' (want 'off')"))
        results.append(Check("Has its own backup timer", config.get("auto_off") is True and float(config.get("auto_off_delay", 1e9)) <= 60,
                             f"auto-off is {config.get('auto_off')} at {config.get('auto_off_delay')} s (want on, 30 s)"))

        plug.call("Switch.Set", on=True, toggle_after=lease)
        start = time.monotonic()
        came_on = plug.is_on()
        results.append(Check("Switches on when told", came_on, "on" if came_on else "never switched on"))
        if not came_on:
            return results
        results.append(_expiry("Switches itself off when we go silent", seconds_until_off(plug, start, lease * 2, poll), lease, slack))

        begin, dropped = time.monotonic(), False
        last = begin
        plug.call("Switch.Set", on=True, toggle_after=lease)
        while time.monotonic() - begin < lease * 1.6:  # longer than one lease, so renewals must be working
            if time.monotonic() - last >= renew:
                renewed = plug.call("Switch.Set", on=True, toggle_after=lease)
                dropped = dropped or renewed.get("was_on") is False  # catches a gap too short to poll
                last = time.monotonic()
            dropped = dropped or not plug.is_on()
            time.sleep(poll)
        results.append(Check("Stays on while we keep asking", not dropped, "stayed on" if not dropped else
                             "switched off mid-way: heating would be slow, but not dangerous"))
        plug.call("Switch.Set", on=True, toggle_after=lease)
        results.append(_expiry("Switches off after the LAST request", seconds_until_off(plug, time.monotonic(), lease * 2, poll), lease, slack))

        plug.call("Switch.Set", on=True, toggle_after=lease)
        plug.call("Switch.Set", on=False)
        off = not plug.is_on()
        results.append(Check("Switches off when told", off, "off" if off else "ignored the off command"))
        return results
    finally:
        try:
            plug.call("Switch.Set", on=False)
        except PlugError:
            print("Could not confirm the plug is off. Pull it out of the wall now.")
