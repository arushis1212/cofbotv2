# Design decisions

Goal: the best cup per dollar, printed wherever printing makes sense, without asking anyone to wire mains voltage or drink from a 3D print.

## Choices

| Problem | Chosen | Rejected, and why |
|---|---|---|
| Heating | Stock kettle on a smart plug | Inline or bare heater: mains wiring near water. Servo pressing the kettle switch: saves $20 but can hold the switch down and defeat the kettle's own shut-off |
| Moving hot water | 12 V diaphragm pump sold for 100 °C liquid | Hobby peristaltic pump: bodies are rated 0 to 40 °C. Raised kettle and gravity: a litre of near-boiling water on a printed tower |
| Moving the spout | Two-servo five-bar arm | Fixed spout or one-servo sweep: see below. Stepper gantry: costs more and puts motors in the steam |
| Coffee dose | Grind into the dripper on a scale | Timed grinding: drifts with bean and roast |
| Grinder | Stock steel-burr hand grinder, motor pushes its crank | Printed grinder around loose burrs: cheaper, but burr alignment decides cup quality |
| Structure | Two bolted printed box sections | Aluminium extrusion: stiffer than needed. Stress margins are already 2x or better |
| Scales | Two 1 kg load cells | One cell: cannot tell water held in the bed from coffee in the cup, so it cannot see a clogged filter or a missing cup |

## Is the moving arm worth it?

The first version of the bed model said no: a fixed spout did as well as a spiral. That answer depended on how easily water spreads sideways through the coffee, which nobody has measured for this setup. So the comparison was repeated over 24 combinations of water spread, bed permeability and bloom size.

![Worst-case extraction and dry coffee for three pour patterns](images/pour_patterns.png)

When water spreads easily, all three patterns tie. When it does not, only the spiral avoids dry pockets. It costs one more servo than a sweep, and that servo is already in the four-pack. It is cheap insurance, not a proven improvement in taste.

## Rules the design follows

- **No printed part touches water or brewed coffee.** The wet path is silicone, stainless steel, the pump head and the bought dripper. Layer lines hold residue and cannot be cleaned reliably. Dry beans and grounds touch only the grinder and dripper; the shutter sits under the outlet and is closed when no coffee is falling.
- **Hot parts are ASA, not PETG.** Six parts sit near hot water or steam. Five of them reach 80 to 89 °C in the steady-state estimate, and PETG softens at about 68 °C.
- **Electronics sit in the column,** above any spill. The only electrical part under the deck is the cup load cell, closed in by a bottom plate.
- **Silence means off.** See [safety](safety.md).

## Arm geometry

`scripts/optimize_arm.py` tried 2,268 link combinations. 180 cover the pour circle, reach the funnel, keep clear of the column and stay away from positions where a five-bar loses control. The chosen one (36 mm spacing, 48 mm and 74 mm links) is within 0.02 mm of the smallest error, with less servo travel and more distance from those positions than the top-ranked result.

## Known compromises

- With the grinder it is 541 mm tall, too tall for most wall cabinets. The core robot is 326 mm.
- You still load the filter, beans and water by hand, and empty the dripper afterwards.
- One cup at a time, up to 25 g of coffee.
- The grinder's stock crank must be shortened to 45 mm, which cannot be undone.
