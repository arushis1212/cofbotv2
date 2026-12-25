# Cofbot v2

**A pour-over coffee robot you can mostly print.** It heats the water, grinds the beans by weight, blooms and pours in a spiral, and stops itself when something is wrong.

<img src="docs/images/cofbot_full.png" alt="CAD render of Cofbot v2: a printed column holding a motor-driven hand grinder above a two-servo pour arm, a cone dripper and a cup, with a pump at the side" width="420">

| | Core robot | With grinder |
|---|---|---|
| Cost of the parts used | **$168** | **$245** |
| Cost of the first order (packs and full spools) | $210 | $284 |
| Printed plastic | 0.86 kg | 1.22 kg |
| Height | 326 mm | 541 mm |

Subtract about $32 if you already own a kettle and a V60. For comparison, the xBloom Studio, an automatic pour-over machine with a grinder, sells for [$599](https://www.seattlecoffeegear.com/products/xbloom-studio-smart-coffee-machine).

> **Status: designed and simulated, not yet built.** Every number here comes from CAD, simulation or a cited source. Nothing has been measured on hardware. Read [what still needs measuring](docs/results.md#what-still-needs-measuring) before you order parts, and [safety](docs/safety.md) before you power it.

## How it works

1. An ordinary electric kettle sits next to the robot, plugged into a smart plug. Nobody wires mains voltage.
2. A small pump circulates water from the kettle, past a thermometer, out of the nozzle and back through a funnel. This heats the whole hose, so the first pour is already hot.
3. The grinder drops coffee straight into the dripper, which hangs on a scale. It stops at the target weight.
4. Two $4 servos move the nozzle in a spiral while a second scale under the cup tracks what drains through.
5. The water target follows the weight of coffee actually ground, so a short dose still gets the right ratio.

![Simulated brew: kettle and coffee-bed temperature on top, water poured and coffee in the cup below](docs/images/brew_timeline.png)

## What the simulations show

| Question | Result |
|---|---|
| Does it make a sensible cup? | Nominal brew: 20.2 % extraction, 1.42 % strength, about 8 minutes from cold |
| Does it cope with cheap, uneven parts? | 200 of 200 randomized brews finished; water-to-coffee ratio stayed within 15.7 to 16.2 (target 16) |
| Is it safe when things fail? | 17 injected faults plus a dead controller all ended with heat, pump and grinder off |
| Are the prints strong enough? | Lowest safety margin 3.5x in use, 2.1x with 4 kg pressed on the dripper holder |
| Do parts collide? | No clashes in 7 arm poses and a full shutter swing |

The extraction model is calibrated to typical brews. It is good for comparing designs, not for promising how your cup will taste. Details: [results](docs/results.md).

## Start here

- [Build guide](docs/build.md): printing, wiring, assembly, first power-up
- [Bill of materials](hardware/bom.csv) with sources
- [Printable STL files](hardware/stl) and the [full STEP assembly](hardware/step/cofbot_v2_assembly.step)
- [Design decisions](docs/design.md) and [research notes](docs/research.md)
- [Firmware](firmware)

## Reproduce everything

Needs Python 3.12 and a C++ compiler.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python -m pytest
```

```bash
PATH=".venv/bin:$PATH" ./scripts/reproduce.sh
```

To change a dimension, edit [`spec/machine.json`](spec/machine.json). The CAD, the simulations and the firmware all read it. Then rerun `reproduce.sh`.

## Layout

| Folder | Contents |
|---|---|
| `spec/` | Every shared dimension and recipe setting |
| `cofbot/cad/` | Parametric CadQuery models |
| `cofbot/sim/` | Heat, flow, extraction, arm and whole-machine models |
| `firmware/lib/brewcore/` | The controller. The same code runs on the ESP32 and in the simulator |
| `firmware/src/` | ESP32 pins, scales, Wi-Fi and web page |
| `scripts/` | Studies, exports and figures |
| `results/` | Raw study output |
