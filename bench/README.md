# Test these three parts first

Three parts decide whether this robot works and is safe. Test them before you buy or print anything else. You need no soldering and no ESP32.

## Buy this first

| Part | About | Used in the robot later? |
|---|---|---|
| Shelly Plug (Gen2 or newer, with power metering) | $20 | Yes |
| 12 V pump rated for 100 °C liquid | $17 | Yes |
| 12 V 5 A power supply | $20 | Yes |
| Barrel jack to screw terminal adapter | $1 | Yes |
| Food-grade silicone hose, 4 x 6 mm, 2 m | $14 | Yes |
| Hand grinder (only if you want the grinder kit) | $22 | Yes |
| Luggage scale (only for the grinder test) | $8 | No |

You also need a lamp, your electric kettle, a kitchen scale, a jug, a kitchen thermometer and a phone timer. The adapter and luggage-scale prices are guesses; the rest are in the [parts list](../hardware/bom.csv).

Start the helper from the project folder. It asks questions and tells you PASS or FAIL.

```bash
python3 -m bench
```

## Test 1: the smart plug (5 minutes)

**Why:** this plug is what turns the kettle off if the robot crashes.

1. Set up the plug in the Shelly app. Set **power-on state** to **off** and **auto-off** to **30 seconds**.
2. Plug a **lamp** into it. Not the kettle.
3. Find the plug's address in the app under Device information. It looks like `192.168.1.50`.
4. Run the helper and pick **1**. The lamp switches on and off by itself for about 90 seconds.

**If it fails:** do not use that plug with the kettle.

## Test 2: the pump (90 minutes, stay in the room)

**Why:** sellers say it survives near-boiling water. Nobody has proved it.

> Hot water burns. Work in the sink or on a tray, and keep the power supply up high and away from the water.

1. Connect the pump's red wire to **+** and black wire to **-** on the adapter. Do not plug it in yet.
2. Push a hose onto each side of the pump. Put the inlet hose in a bowl of cold water and the outlet hose in the empty jug.
3. Put the jug on the kitchen scale and press zero.
4. Plug in the power for exactly **15 seconds**. Write down the grams. This is **BEFORE**.
5. Boil the kettle. With its lid closed, put **both** hoses in through the spout, so water goes round and round.
6. Run the pump for **60 minutes**. Check the temperature every 10 minutes and press the kettle's switch whenever it drops near 85 °C. Write down the lowest number you see.
7. Look for drips at every joint.
8. Unplug the pump and let it cool for 15 minutes. Repeat steps 2 to 4 with cold water. This is **AFTER**.
9. Run the helper and pick **2**.

## Test 3: the grinder (10 minutes)

**Why:** the motor was chosen from thin evidence about how hard grinders are to turn.

1. Fill the grinder with your **lightest, hardest** roast at your usual pour-over setting.
2. Measure the crank from the center of the shaft to the knob, in mm.
3. Hook the luggage scale onto the crank next to the knob. Have someone hold the grinder still.
4. Pull **sideways, square to the crank**, slowly, so it keeps turning. Write down the highest number.
5. Do it three times, then run the helper and pick **3**.
