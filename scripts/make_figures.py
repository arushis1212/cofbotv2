"""Figures for the docs, drawn from the simulator."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from cofbot.sim.plant import Scenario, run
from cofbot.spec import RESULTS, ROOT

INK, SOFT, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE = "#257de0", "#f47230"
STAGES = {"heat": "Heat", "grind": "Grind", "temper": "", "pour": "Bloom and three pours", "drain": "Drain"}
OUT = ROOT / "docs" / "images"


def style(ax, title: str) -> None:
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=8)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=SOFT, length=0, labelsize=9)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)


def brew_timeline() -> None:
    tr = run(Scenario(), trace=True, after_s=0)["trace"]
    minutes = [t / 60 for t in tr.t]
    fig, (top, low) = plt.subplots(2, 1, figsize=(9, 5.8), sharex=True, height_ratios=(1, 1.1))
    first: dict[str, float] = {}
    for m, s in zip(minutes, tr.state, strict=True):
        first.setdefault(s, m)
    top.plot(minutes, tr.kettle_c, color=BLUE, lw=2, label="Kettle")
    top.plot(minutes, tr.slurry_c, color=ORANGE, lw=2, label="Coffee bed")
    top.axhline(95, color=SOFT, lw=1.2, dashes=(6, 4), zorder=1)
    top.text(1.25, 87.5, "Target 95 °C", fontsize=9, color=SOFT)
    top.set_ylim(20, 118)
    top.set_yticks([20, 40, 60, 80, 100])
    style(top, "Temperature (°C)")
    low.plot(minutes, tr.poured, color=BLUE, lw=2, label="Water poured")
    low.plot(minutes, tr.cup, color=ORANGE, lw=2, label="Coffee in the cup")
    low.set_ylim(0, 350)
    style(low, "Weight (g)")
    low.set_xlabel("Minutes from pressing start", fontsize=9, color=SOFT)
    for ax in (top, low):
        for s in STAGES:
            ax.axvline(first[s], color=GRID, lw=0.8, zorder=0)
        ax.legend(frameon=False, fontsize=9, labelcolor=SOFT, loc="center left", bbox_to_anchor=(0.02, 0.62))
    for s, name in STAGES.items():
        top.text(first[s] + 0.05, 110, name, fontsize=9, color=SOFT)
    low.text(minutes[-1], tr.cup[-1] + 9, f"{tr.cup[-1]:.0f} g", fontsize=9, color=INK, ha="right")
    fig.suptitle("One simulated brew, run by the real firmware", x=0.065, ha="left", fontsize=13, color=INK)
    fig.tight_layout()
    fig.savefig(OUT / "brew_timeline.png", dpi=160)


def pour_patterns() -> None:
    data = json.loads((RESULTS / "pour_patterns.json").read_text())["patterns"]
    names = {"center": "Fixed center\n(no arm)", "sweep": "One-servo sweep", "spiral": "Two-servo spiral\n(this design)"}
    fig, axes = plt.subplots(1, 2, figsize=(9, 2.9), sharey=True)
    panels = (("extraction_pct", "Lowest extraction (%), higher is better", 1), ("dry_after_bloom_pct", "Most coffee left dry after bloom (%)", 0))
    for ax, (key, title, digits) in zip(axes, panels, strict=True):
        values = [data[p][key]["worst"] for p in names]
        ax.barh(list(names.values()), values, height=0.42, color=BLUE)
        ax.invert_yaxis() if ax is axes[0] else None
        for i, v in enumerate(values):
            ax.text(v + max(values) * 0.015, i, f"{v:.{digits}f}", va="center", fontsize=9, color=INK)
        style(ax, title)
        ax.grid(visible=False)
        ax.set_xlim(0, max(values) * 1.15)
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
        ax.tick_params(axis="y", labelcolor=INK)
    fig.suptitle("Worst case over 24 simulated bed conditions", x=0.02, ha="left", fontsize=13, color=INK)
    fig.tight_layout()
    fig.savefig(OUT / "pour_patterns.png", dpi=160)


if __name__ == "__main__":
    brew_timeline()
    pour_patterns()
