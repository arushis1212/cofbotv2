# Test and simulation results

Raw numbers are in [`results/`](../results). `scripts/reproduce.sh` regenerates all of them.

## Method

The controller is portable C++. The tests compile that exact code and connect it to a simulated machine: kettle, plug, pump, hose, arm, grinder, coffee bed and noisy scales. The ESP32 build uses the same files.

The simulator does **not** cover the ESP32 layer: pins, Wi-Fi, web page and sensor drivers. That code compiles with the real toolchain and was reviewed, but has not run on a board.

## Brewing: 200 randomized brews

Each brew varied motor load, grind speed, pump strength, restrictor setting, kettle power and fill, bed permeability, scale gain, servo trim, probe error, and dripper and cup weight.

| | 5th percentile | Median | 95th percentile |
|---|---|---|---|
| Coffee ground (g, target 20) | 19.5 | 19.7 | 19.9 |
| Water per gram (target 16) | 15.8 | 15.9 | 16.1 |
| Mean water temperature at the bed (°C) | 92.6 | 93.2 | 93.8 |
| Extraction (%) | 19.4 | 20.1 | 21.3 |
| Total time (min) | 7.2 | 8.5 | 10.6 |

All 200 finished and none spilled. The narrow extraction range reflects process variation only. Real beans and grinds will spread it further.

## Faults

| Fault | What happens |
|---|---|
| No cup, no dripper, old grounds, cup still full | Refuses to start |
| Cup or dripper lifted mid-brew | Stops |
| Wi-Fi lost, or controller dead, while heating | Plug switches itself off within 15 s |
| Thermometer unplugged or stuck | Stops before the kettle boils |
| Kettle switched off, empty or running dry | Stops |
| Hose blocked | Stops within about 7 s |
| Arm stuck away from the funnel | Stops after under 40 g lands on the scales |
| Grinder jam | Reverses up to four times, then stops |
| Beans run out | Brews with less water, or stops if under 60 % of the dose |
| Slow filter | Finishes and warns you to grind coarser |

## Bugs the tests and review caught

- The controller reheated the kettle from a stale reading while the pump was off.
- The nozzle left the funnel and the dripper before the stream had stopped.
- Water cooled in the hose between pours. The robot now flushes it back to the kettle first.
- A cup within the stated size limit hit the dripper holder. The limit is now 104 mm.
- The core robot tipped at 2.5 N. Bagged sand in the base raises that to 5.4 N.
- The stress solver under-reported by 21 % against beam theory. It now matches within the test tolerance.
- An independent review found 12 defects, including a beep that would have disabled the arm servos. All are fixed, and those the simulator can reach have regression tests.

## Structure

Quadratic finite elements on the CAD geometry, modelled as solid plastic. Allowable stress is reduced for layer direction, heat and fatigue; those reductions are assumptions.

| Load | Stress (MPa) | Allowed | Margin | Movement (mm) |
|---|---|---|---|---|
| Dripper holder, brewing (0.8 kg) | 2.1 | 11 | 5.3x | 0.46 |
| Dripper holder, pressed with 40 N | 10.4 | 22 | 2.1x | 2.30 |
| Grinder clamp at 6 N·m | 2.5 | 11 | 4.4x | 0.28 |
| Motor bridge at 6 N·m | 3.2 | 11 | 3.5x | 0.32 |

## Arm

MuJoCo, using separate equations from the controller's: 1.5 mm typical error and 2.3 mm worst on the pour spiral. The servos average 9 % of their stall torque. This assumes 1° of gear lash.

## Other checks

| Check | Result |
|---|---|
| Suction margin before the water boils in the hose | 14.8 kPa at sea level, 5.1 kPa at 2,000 m |
| Heat lost in 1.1 m of hose at 5 g/s | 1.0 °C |
| Pump setting for 5 g/s | about 51 % power with the restrictor set |
| Tilt before tipping, with sand | 49° core, 24° with grinder |
| Estimated print time | about 21 h core, 9 h grinder kit (volume estimate, not sliced) |

## What still needs measuring

In order of risk:

1. **Pump at 95 °C.** Run it for an hour on hot water before trusting it. Its rating is a seller's claim.
2. **Shelly lease.** Confirm that `toggle_after=15` switches off, and that repeating the call extends it.
3. **Grinder torque** with your lightest roast. The design assumes 3 N·m with limited evidence.
4. **Part sizes** before printing: grinder body, dripper base, motor bolt circle, pump body and load-cell holes. Update `spec/machine.json` to match.
5. **Printed parts after 20 brews.** Check the ASA dripper holder and links for sagging.
6. **A real cup.** Measure strength with a refractometer, then recalibrate the bed model.
