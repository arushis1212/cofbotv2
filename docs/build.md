# Build guide

Allow a weekend, plus about 30 hours of printing. Read [safety](safety.md) first.

## 1. Measure, then print

Measure your grinder, dripper, pump, motor and load cells. If anything differs from [`spec/machine.json`](../spec/machine.json), change it there and run `scripts/reproduce.sh`. The pump and motor stand-ins are in `cofbot/cad/bought.py`.

| Setting | Value |
|---|---|
| Printer bed | at least 220 x 220 mm, 220 mm tall |
| Layer height | 0.2 mm |
| Walls | 4, and 6 for `dripper_fork` |
| Infill | 20 %, and 40 % for `dripper_fork` and `crank_fork` |
| PETG | everything not listed below |
| ASA or ABS | `dripper_fork`, `distal_left`, `distal_right`, `funnel_arm`, `pinch_valve`, `shutter` |

Print two of `proximal_link` and one of everything else. The STL files are already turned the right way up. `cup_platform` and `motor_bridge` need supports. Skip `cap` if you are building the grinder kit.

## 2. Wire

| ESP32 pin | Goes to |
|---|---|
| 16, 17 | Dripper HX711: DT, SCK |
| 18, 19 | Cup HX711: DT, SCK |
| 4 | DS18B20 data, with 4.7 kΩ to 3.3 V |
| 25, 26 | Left and right arm servo signal |
| 27 | Shutter servo signal |
| 32 | Pump MOSFET gate, 10 kΩ to ground |
| 22, 23 | BTS7960 RPWM and LPWM, 10 kΩ to ground each |
| 34 | BTS7960 R_IS and L_IS joined. Keep it under 3.3 V |
| 33 | Lid switch, other side to ground |
| 13 | Button, other side to ground |
| 14 | Buzzer |

- The 12 V supply feeds the pump MOSFET, the BTS7960 and the 5 V converter. The converter feeds the ESP32 and the servos. Join all grounds.
- Put a diode across the pump (stripe to +12 V) and 470 µF across the servo supply.
- Use a two-pole lid switch, or a small relay, so it also cuts the BTS7960 enable pins.

## 3. Assemble

1. Bolt the cup load cell under the base with M4 screws. Leave the end under the platform free. Glue in `drip_collar` and bolt on `cup_platform`.
2. Bolt the column to the base from below.
3. Slide the dripper load cell through the column window. Bolt its rear to the shelf and `dripper_fork` to the front.
4. Mount the boards on `back_panel` with cable ties.
5. Seat both servos in the head, shafts down. Clamp the head and `cap` (or `mast`) to the column with four M4 x 100 screws.
6. Join the arm links with M3 screws and lock nuts. They should turn freely without wobble. Leave the servo horns off for now.
7. Fit `funnel_arm`, the steel funnel and `pump_cradle`. Tie in the pump.
8. Run the hose: kettle spout, pump inlet, pump outlet, `pinch_valve`, steel tee with the thermometer, then up to the nozzle. Leave slack for the arm. Run the funnel drain back into the kettle spout.
9. Bag 0.9 kg of sand and lay it in the base, clear of the load cell. Screw on `base_plate`.

**Grinder kit:** remove the catch cup and shorten the crank to 45 mm. Line the clamp with rubber tape and clamp the grinder with its outlet at the height in the spec. Bolt `crank_fork` to the steel coupling on the motor shaft. Drop `motor_bridge` into the mast so the fork straddles the crank. Lift it out to add beans.

## 4. Load the firmware

```bash
cp firmware/include/secrets.example.h firmware/include/secrets.h
```

Edit that file with your Wi-Fi details and the plug's address, then:

```bash
pio run -d firmware -t upload
```

In the Shelly app, set **power-on state: off** and **auto-off: 30 seconds**, and give the plug a fixed address.

## 5. First power-up

Do these in order. Stop if any step fails.

1. **Dry, kettle unplugged.** The arm should move to the funnel side. Fit the servo horns so the nozzle sits over the funnel.
2. **Scales.** Open a serial monitor at 115200 baud. With both platforms empty type `zero`. Put 200 g on each scale and type `cal bed 200`, then `cal cup 200`. Put on the empty dripper with a paper filter and type `dripper`.
3. **Plug, with a lamp instead of the kettle.** Start a brew, then unplug the ESP32. The lamp must go out within 15 seconds.
4. **Cold water, over a sink.** Check every joint. During a pour, set the pinch screw so the flow settles near 5 g/s at about half pump power.
5. **Hot water, no coffee.** Run a full brew and watch every joint.
6. **Coffee.** Start at a medium grind. If it warns about slow draining, grind coarser.

## Daily use

Fill the kettle to about 700 g and switch it on at its own switch. Fit a filter, add beans and put an empty cup on the platform. Short press to start, any press to stop. To start later from your phone, hold the button for 2 seconds, then open the robot's address in a browser.
