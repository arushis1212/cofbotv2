# Build guide

Allow a weekend, plus about 21 hours of printing for the core, 30 with the grinder kit and 36 with the iced kit too. Read [safety](safety.md) first.

## 1. Measure, then print

Measure your grinder, dripper, pump, motor and load cells. If anything differs from [`spec/machine.json`](../spec/machine.json), change it there, then run `scripts/gen_config.py` and `scripts/export_cad.py`. The pump and motor stand-ins are in `cofbot/cad/bought.py`.

| Setting | Value |
|---|---|
| Printer bed | at least 220 x 220 mm, 220 mm tall |
| Layer height | 0.2 mm |
| Walls | 4, and 6 for `dripper_fork` |
| Infill | 20 %, and 40 % for `dripper_fork` and `crank_fork` |
| PETG | everything not listed below |
| Supports | `cup_platform`, `motor_bridge`, `milk_bracket`, `whisk_collar` |
| ASA or ABS | `dripper_fork`, `distal_left`, `distal_right`, `funnel_arm`, `pinch_valve`, `shutter` |

Print two of `proximal_link` and one of everything else. The STL files are already turned the right way up. Skip `cap` if you are building the grinder kit.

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
| 21 | Iced kit: milk valve servo signal |
| 2 | Iced kit: whisk MOSFET gate, 10 kΩ to ground |
| 13 | Button, other side to ground |
| 14 | Buzzer |

- The 12 V supply feeds the pump MOSFET, the BTS7960 and the 5 V converter. The converter feeds the ESP32 and the servos. Join all grounds.
- Put a diode across the pump (stripe to +12 V) and 470 µF across the servo supply.
- Use two lid switches: one from pin 33 to ground, one in series with the BTS7960 enable pins so an open lid cuts the motor without software.
- Both wires of the pump, whisk and grinder motor go only to their own board's outputs, never to ground.

## 3. Assemble

1. Bolt the cup load cell under the base (M4 x 12, or M5 if that end of your bar is M5; the holes fit both). The printed platform takes x 20, the column shelf x 20 and the dripper fork x 10. Leave the end under the platform free. Glue in `drip_collar` and bolt on `cup_platform`.
2. Bolt the column to the base from below (M4 x 25). Fit the 12 mm button in the front right of the base.
3. Slide the dripper load cell through the column window. Bolt its rear to the shelf and `dripper_fork` to the front.
4. Mount the boards on `back_panel` with cable ties.
5. Seat both servos in the head, shafts down. Clamp the head and `cap` (or `mast`) to the column with four M4 x 100 screws.
6. Join the arm links from below with an M3 x 12 screw (left) and an M3 x 16 (right). They thread into the upper link; back them off a quarter turn so they swing freely. Slide the right link's ring over the nozzle tube before its screw goes in. Leave the servo horns off for now.
7. Fit `funnel_arm`, the steel funnel and `pump_cradle`. Tie in the pump.
8. Run the hose outside the column, padded where it touches PETG: kettle spout, pump inlet, pump outlet, `pinch_valve`, steel tee with the thermometer, then up to the nozzle. Leave slack for the arm. Run the funnel drain back into the kettle spout.
9. Bag 0.9 kg of sand and lay it in the base, clear of the load cell. Screw on `base_plate`.

**Grinder kit:** remove the catch cup and shorten the crank to 45 mm. Stand the motor on top of `motor_bridge`, screwed from underneath (M3 x 12). The shutter needs a servo horn in its slot. Line the clamp with rubber tape and clamp the grinder with its outlet at the height in the spec. Bolt `crank_fork` to the steel coupling on the motor shaft. Drop `motor_bridge` into the mast so the fork straddles the crank. Lift it out to add beans.

**Iced kit:** put `riser` between base and column with four M4 x 70 screws. Bolt `milk_bracket` to the right side of the column with four M4 x 16 screws and nuts. The valve servo carries an M3 x 20 screw with a steel spacer (7 mm diameter, 13 mm long) at 10 mm radius and closes with that finger pointing straight at the anvil. Clamp the frother in `whisk_collar` on a drilled plastic jar cap (35 mm and 10 mm holes), whisk 5 mm above the bottom. Details: [iced drinks](drinks.md).

## 4. Load the firmware

```bash
cp firmware/include/secrets.example.h firmware/include/secrets.h
```

Edit that file with your Wi-Fi details and the plug's address, then:

```bash
pio run -d firmware -t upload
```

In the Shelly app, set **power-on state: off** and **auto-off: 30 seconds**, and give the plug a fixed address.

Open the robot's address in a browser and tick what is fitted: grinder, milk bracket, whisk lid. All are off by default.

## 5. First power-up

Do these in order. Stop if any step fails.

1. **Dry, kettle unplugged.** In the serial monitor (115200 baud) type `arm funnel`, then fit the horns so the nozzle sits over the funnel. Type `arm center`: it should swing over the dripper. If it goes the other way, set `servo_direction` to `1` in `spec/machine.json` and regenerate. Any other word lists the test commands.
2. **Scales.** With both platforms empty type `zero`. Put 200 g on each scale and type `cal bed 200`, then `cal cup 200`. Put on the empty dripper with a paper filter and type `dripper`.
3. **Plug, with a lamp instead of the kettle.** USB cable out, robot on its wall adapter. Hoses in a bowl of cold water, empty dripper with a paper filter, empty cup. Choose **Test run with plain water** on the web page and press the button. The lamp comes on after about 15 seconds. **Within 10 seconds, pull the wall adapter.** The lamp must go out within 15 seconds. If you wait longer, the robot switches a lamp off itself and the test does not count.
4. **Cold water, over a sink.** Type `pump` and check every joint. Set the pinch screw to about 5 g/s.
5. **Hot water, no coffee.** Kettle in the smart plug, then the same water test. Watch every joint.
6. **Coffee.** Start at a medium grind. If it warns about slow draining, grind coarser.

## Daily use

Fill the kettle to about 700 g and press its own switch down. Fit a filter, add beans (or 20 g of ground coffee) and put an empty cup on the platform. Short press to start, any press to stop. To start later from your phone, hold the button for 2 seconds, then open the robot's address in a browser.
