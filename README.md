# Cofbot

**A coffee robot you can mostly 3D print.** Pour-over coffee, iced cereal milk lattes and iced lavender matcha lattes, from about $176 in parts.

<img src="docs/images/cofbot_full.png" alt="CAD render of the robot with its grinder: a printed column, a two-servo pour arm, a cone dripper and a cup" width="330"> <img src="docs/images/iced_matcha.png" alt="CAD render of the robot with the green iced-drinks kit: a hanging milk bottle and a jar with a whisk lid" width="370">

> **Designed and simulated, not yet built.** The firmware compiles for the ESP32 and runs whole drinks in a simulator, but nobody has made a real one yet. It handles near-boiling water, so read [safety](docs/safety.md) first.

## What it does

- Heats water with an ordinary kettle on a smart plug. No mains wiring.
- Grinds straight into the dripper and stops at the right weight.
- Pours in a spiral with two $4 servos.
- Weighs the dripper and the cup separately, so it notices a missing cup, a clogged filter or an empty kettle.
- Is designed to turn the kettle off within 15 seconds if the controller crashes or loses Wi-Fi. Test your plug first.
- Makes [iced drinks](docs/drinks.md): by itself with the iced kit, or with beeps to guide your hands without it.

| | Core | + Grinder | + Iced kit |
|---|---|---|---|
| Parts used | $176 | $245 | $266 |
| First order, with full packs and spools | $219 | $285 | $320 |
| Printed plastic | 0.86 kg | 1.22 kg | 1.46 kg |
| Height | 326 mm | 541 mm | 586 mm |

## Build one

1. [Test the plug, pump and grinder](bench/README.md) before you buy the rest.
2. Order from the [parts list](hardware/bom.csv).
3. Print the [STL files](hardware/stl). There is also a [STEP assembly](hardware/step/cofbot_v2_assembly.step).
4. Follow the [build guide](docs/build.md).

## Change it

Every dimension is in [`spec/machine.json`](spec/machine.json). The CAD and the firmware both read it. You need Python 3.12 or newer and a C++ compiler.

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
PYTHONPATH=. .venv/bin/python scripts/gen_config.py
```

```bash
PYTHONPATH=. .venv/bin/python scripts/export_cad.py
```

```bash
.venv/bin/python -m pytest
```

The tests compile the real controller and run it against a simulated kitchen, including faults such as a stuck milk valve or a lost network.

## Before you trust it

These are still unproven on real hardware: the pump at 95 °C, the plug's 15-second timer, how hard your grinder is to turn, whether the milk valve seals, and how it all tastes. If you build one, please open an issue and say what happened.

## License

[MIT](LICENSE), for everything here: code, CAD, print files and documents. Use it, change it, sell it; just keep the license notice. It comes with no warranty.
