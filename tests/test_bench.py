"""The bench tests must catch a bad plug, pump or grinder."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

from bench import verdict
from bench.plug import LEASE_S, RENEW_S, Plug, PlugError, run_checks
from cofbot.spec import ROOT


class FakeShelly:
    """A plug with switchable faults, running on a real local web server."""

    def __init__(self, ignore_timer=False, no_restart=False, initial="off", stuck_on=False, junk=False):
        self.off_at, self.on, self.commands = None, False, []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                url = urlparse(self.path)
                q = {k: v[0] for k, v in parse_qs(url.query).items()}
                fake.expire()
                if url.path.endswith("Switch.Set"):
                    fake.commands.append(q["on"])
                    was = fake.on
                    fake.on = q["on"] == "true" or stuck_on
                    if fake.on and not ignore_timer and "toggle_after" in q and not (no_restart and was):
                        fake.off_at = time.monotonic() + float(q["toggle_after"])
                    body = {"was_on": was}
                elif url.path.endswith("GetConfig"):
                    body = {"initial_state": initial, "auto_off": True, "auto_off_delay": 30}
                else:
                    body = [1] if junk else {"output": fake.on}
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.plug = Plug(f"127.0.0.1:{self.server.server_port}")

    def expire(self):
        if self.on and self.off_at and time.monotonic() >= self.off_at:
            self.on, self.off_at = False, None


def check(**faults):
    fake = FakeShelly(**faults)
    try:
        return {c.name: c.passed for c in run_checks(fake.plug, lease=0.6, renew=0.2, poll=0.02, slack=0.4)}, fake
    finally:
        fake.server.shutdown()


def test_good_plug_passes_and_is_left_off():
    results, fake = check()
    assert all(results.values()) and len(results) == 7 and fake.commands[-1] == "false"


def test_plug_that_ignores_the_timer_fails():
    results, _ = check(ignore_timer=True)
    assert not results["Switches itself off when we go silent"]


def test_plug_that_does_not_restart_the_timer_is_reported():
    results, _ = check(no_restart=True)
    assert not results["Stays on while we keep asking"]


def test_wrong_power_on_setting_fails():
    assert not check(initial="restore_last")[0]["Stays off after a power cut"]


def test_plug_stuck_on_fails():
    assert not check(stuck_on=True, ignore_timer=True)[0]["Switches off when told"]


def test_unreachable_plug_gives_a_clear_error():
    with pytest.raises(PlugError, match="No usable answer"):
        run_checks(Plug("127.0.0.1:9", timeout=0.2))


def test_bench_uses_the_firmware_lease():
    header = (ROOT / "firmware/lib/brewcore/plug.h").read_text()
    assert f"kLeaseSeconds = {LEASE_S:.0f};" in header and f"kRenewMs = {RENEW_S * 1000:.0f};" in header


@pytest.mark.parametrize(("pulls", "result"), [([1.5, 1.6, 1.4], "PASS"), ([1.9, 2.1, 2.2], "CAUTION"), ([3, 3, 3], "FAIL")])
def test_grinder_verdicts(pulls, result):
    assert verdict.grinder(150, pulls).result == result


@pytest.mark.parametrize(("args", "result"), [
    ((300, 295, 15, 60, 86, False), "PASS"), ((300, 200, 15, 60, 86, False), "FAIL"), ((300, 295, 15, 60, 86, True), "FAIL"),
    ((90, 90, 15, 60, 86, False), "FAIL"), ((300, 295, 15, 30, 86, False), "CAUTION"), ((300, 0, 15, 60, 86, False), "FAIL")])
def test_pump_verdicts(args, result):
    assert verdict.pump(*args).result == result


@pytest.mark.parametrize("call", [lambda: verdict.grinder(150, [1, 1]), lambda: verdict.grinder(0, [1, 1, 1]),
                                  lambda: verdict.grinder(150, [1, float("nan"), 1]), lambda: verdict.pump(300, 290, 0, 60, 90, False)])
def test_nonsense_measurements_are_refused(call):
    with pytest.raises(ValueError):
        call()
