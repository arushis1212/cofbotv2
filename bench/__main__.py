"""Bench tests for the three riskiest parts. Run: python -m bench"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from bench import verdict
from bench.plug import Plug, PlugError, run_checks

LOG = Path(__file__).parent / "my_results.jsonl"


def ask_number(question: str) -> float:
    while True:
        text = input(f"{question} ").strip().replace(",", ".")
        try:
            return float(text)
        except ValueError:
            print("  Just a number, please. For example: 12.5")


def ask_yes(question: str) -> bool:
    while True:
        text = input(f"{question} (yes/no) ").strip().lower()
        if text in ("y", "yes", "n", "no"):
            return text.startswith("y")
        print("  Please type yes or no.")


def save(test: str, result: str, detail) -> None:
    with LOG.open("a") as f:
        f.write(json.dumps({"when": datetime.now().isoformat(timespec="seconds"), "test": test, "result": result, "detail": detail}) + "\n")


def show(test: str, v: verdict.Verdict) -> None:
    print(f"\n  {v.result}\n  {v.summary}\n  {v.advice}\n")
    save(test, v.result, v.summary)


def test_plug() -> None:
    print("\nPlug a LAMP into the smart plug, not the kettle. Switch the lamp on at its own switch.")
    if not ask_yes("Is a lamp plugged in, and no kettle?"):
        return print("Do that first, then come back.")
    host = input("Plug's address, from the Shelly app (looks like 192.168.1.50): ").strip()
    print("Testing. This takes about a minute and a half, and the lamp will switch on and off...\n")
    checks = run_checks(Plug(host))
    for c in checks:
        print(f"  {'PASS' if c.passed else 'FAIL'}  {c.name}: {c.detail}")
    good = all(c.passed for c in checks)
    print("\n  PASS: this plug is safe to use with the robot.\n" if good else "\n  FAIL: fix the lines above and run this again before using the kettle.\n")
    save("plug", "PASS" if good else "FAIL", [f"{c.name}: {c.detail}" for c in checks])


def test_pump() -> None:
    print("\nFollow 'Test 2' in bench/README.md, then type in what you wrote down.")
    seconds = ask_number("How many seconds was each cold fill?")
    before = ask_number("Grams of water in the jug BEFORE the hot hour?")
    minutes = ask_number("How many minutes did hot water run?")
    lowest = ask_number("Lowest water temperature you saw, in °C?")
    after = ask_number("Grams in the same time AFTER the hot hour?")
    show("pump", verdict.pump(before, after, seconds, minutes, lowest, ask_yes("Did it leak anywhere, even a drip?")))


def test_grinder() -> None:
    print("\nFollow 'Test 3' in bench/README.md, then type in what you wrote down.")
    arm = ask_number("Crank length from the center to where the scale hooks on, in mm?")
    pulls = [ask_number(f"Highest reading on pull {i} (kg)?") for i in (1, 2, 3)]
    show("grinder", verdict.grinder(arm, pulls))


TESTS = {"1": ("Smart plug (do this one first)", test_plug), "2": ("Pump", test_pump), "3": ("Grinder", test_grinder)}


def main() -> int:
    print("Cofbot bench tests\n")
    for key, (name, _) in TESTS.items():
        print(f"  {key}  {name}")
    choice = input("\nWhich one? ").strip()
    if choice not in TESTS:
        print("Type 1, 2 or 3.")
        return 1
    try:
        TESTS[choice][1]()
    except (PlugError, ValueError) as error:
        print(f"\n  {error}\n")
        return 1
    print(f"Saved to {LOG.name}.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
        sys.exit(130)
