# Iced drinks

Two drinks beyond coffee: an **iced cereal milk latte** and an **iced lavender matcha latte**. Both work on the plain robot with your help and a glass no taller than 104 mm that holds 470 ml. The iced kit (four prints, about $21 of parts) adds automatic milk and whisking.

![The robot with the green iced kit, ready to make matcha](images/iced_matcha.png)

## Who does what

| Step | Plain robot | With the iced kit |
|---|---|---|
| Heat, measure and pour hot water | Robot | Robot |
| Grind and brew the coffee | Robot | Robot |
| Weigh the ice | You add it, the robot beeps | Same |
| Whisk the matcha | You, for 20 seconds | Robot |
| Add the milk | You pour, the robot beeps | Robot |
| Make cereal milk and lavender syrup | You, ahead of time | Same |
| Wash up | Jar, whisk | Jar, whisk, lid, bottle, hose |

## Recipes

| | Cereal milk latte | Lavender matcha latte |
|---|---|---|
| Hot part | 20 g coffee, 140 g water at 95 °C | 4 g matcha, 18 g syrup, 60 g water near 80 °C |
| Milk | 130 g cereal milk | 170 g milk |
| Ice | 160 g | 130 g |
| Fill the milk bottle to | 150 g | 190 g |
| Simulated time from a cold kettle | about 9 min | about 5.5 min |

**Cereal milk** (2 to 3 drinks, the evening before): toast 72 g cornflakes at 150 °C for 15 minutes and cool them. Steep in 600 g cold milk for 20 minutes. Press through a fine sieve twice. Whisk in 22 g brown sugar and a pinch of salt. This is scaled from [Milk Bar's recipe](https://milkbarstore.com/blogs/recipes/cereal-milk).

**Lavender syrup:** equal weights of sugar and water, warmed, with 1 tablespoon of culinary lavender steeped for 30 minutes and strained. Keep it 1:1. At fridge temperature a 2:1 syrup is over 20 times thicker.

## Why it is built this way

- **One hose, one bottle.** Syrup goes in the jar by spoon. A second line for one tablespoon would double the washing up.
- **Gravity, not a pump.** Milk touches a squeeze bottle and 25 cm of hose, both quick to wash. A servo pinches the hose shut and is meant to hold with the power off.
- **The bottle holds one drink.** If the valve jams open, a bottle filled to its line should still fit in the jar.
- **The frother hangs from the jar's lid.** An earlier design hung it from the dripper holder and could not physically be fitted.
- **The riser** lifts the machine 45 mm so a pint jar fits. The robot grows to 371 mm, or 586 mm with the grinder.
- **No milk drinks by remote control.** Milk must not sit waiting.

## How it tested

| Question | Simulated result |
|---|---|
| Do uneven parts and forgetful people break it? | 120 of 120 randomized drinks finished, none spilled |
| Does it fit the jar? | Fullest drink 419 ml in a 473 ml jar |
| Is it cold? | At least 55 g of ice left in every one |
| Is there enough coffee? | About 3.2 g dissolved coffee, against about 3.6 g in a double espresso |
| Valve stuck, bottle empty, jar pulled away, person gone, wrong setup | All stopped safely |

The latte is milder than a café's: about 0.9 % coffee once the ice has melted, against roughly 1.9 % for one made with espresso.

## Not proven yet

1. That the valve seals this hose, and stays shut unpowered.
2. That a fixed whisk leaves no lumps.
3. That sieved cereal milk does not clog a 4 mm hose.
4. The frother's current and the length of its whisk.
5. Taste.

Test these by hand before printing the kit: whisk matcha in the jar with the frother, and run cereal milk through 25 cm of the hose.
