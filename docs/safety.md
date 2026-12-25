# Safety

This machine moves water near 95 °C and switches a 1,500 W kettle. It is an unbuilt prototype design with no certification. Stay in the room while it runs.

## The kettle cannot stay on by accident

Four layers, each independent of the ones above it:

1. **Controller checks.** Heat is allowed only while water is circulating past the thermometer.
2. **Dead-man lease.** The plug is only ever told "on for 15 seconds". The controller renews that every 5 seconds. If it crashes, hangs or loses Wi-Fi, the plug switches off.
3. **Plug settings.** You also set the plug's own auto-off timer and make it stay off after a power cut.
4. **The kettle itself.** Its steam switch and boil-dry cut-out still work, because the kettle is not modified.

## Rules

- Use an unmodified kettle with a mechanical switch, automatic shut-off and boil-dry protection. The switch must stay down with the power off, or the plug cannot start it. Keep the lid closed; the hose goes in through the spout.
- Never open the kettle, the plug or the 12 V supply.
- Buy a pump whose seller states 100 °C liquid and food contact. Test it over a sink first.
- Wire the grinder lid switch in series with the BTS7960 enable pins. Software alone is not enough: the crank turns with up to 6 N·m.
- Fit 10 kΩ pull-down resistors on the pump and both grinder control pins so they stay off while the ESP32 restarts.
- Put the sand in the base. It roughly doubles the push needed to tip the core robot.
- Keep the robot on your home network only. The web page has no password. A remote start works once, and only after someone holds the button on the machine for 2 seconds.

## What it cannot detect

- A leak that misses both scales. Look at the hose joints before each brew.
- A cup that was already part full when you first switched on, if it weighs under 500 g.
- A funnel that is missing or not draining back into the kettle.
