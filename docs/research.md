# Research notes

What was looked up, what it changed, and how far to trust it.

| Finding | Effect on the design | Confidence |
|---|---|---|
| Hobby peristaltic pumps are specified for [0 to 40 °C](https://m.media-amazon.com/images/I/81sFtvb8fNL.pdf) or [0 to 45 °C](https://www.adafruit.com/products/1150) | Dropped the original pump choice | High: maker documents |
| Some 12 V diaphragm pumps are sold for [5 to 100 °C liquid](https://www.amazon.com/self-priming-diaphragm-suitable-dispenser-projects/dp/B08V9HPYSQ), and the [Cafeino](https://hackaday.io/project/174630-cafeino-a-pour-over-coffee-robot) robot used one | Chosen pump type | Medium: seller claims, not test data |
| [Shelly Gen2 `Switch.Set`](https://shelly-api-docs.shelly.cloud/gen2/ComponentsAndServices/Switch/) takes `toggle_after`, a timer that flips the output back | Dead-man lease for the kettle | High that it exists. Whether a second call restarts the timer is not documented |
| Hand grinders need roughly [3 N·m, design for 6](https://discourse.odriverobotics.com/t/research-motorizing-manual-coffee-grinder/6979), and light roasts can [double the torque](https://patents.justia.com/patent/20220279973) | Motor choice and stress loads | Low: one forum report and a patent remark |
| A 38 mm hand grinder takes [about 38 s for 20 g](https://coffeegeek.com/mini-review/timemore-chestnut-c2-grinder-first-look/) at a pour-over setting | About 3 turns per gram, assuming roughly 95 rpm by hand | Medium |
| The [5840 worm motor](https://robotshop.com/products/e-s-motor-12v-160rpm-high-torque-dual-shaft-31d-motor-w-worm-gear-reduction) tops out near 7 W; 3 N·m at 40 rpm needs 13 W | Moved to a 36 mm planetary motor | High: arithmetic on listed specs |
| Prusament PETG deflects at [68 °C under 0.45 MPa](https://cdn.shopify.com/s/files/1/1745/6181/files/PETG_TechSheet_ENG.pdf); an ASA sheet lists [90 °C](https://aio.lv/en/product--anycubic-iphasgy-104--12394621.md) | ASA near hot water | High for PETG, medium for ASA |
| [SCA 310-2021](https://sca.coffee/s/SCA_Standard_310-2021.pdf): brew at 90 to 96 °C; [Golden Cup](https://sca.coffee/s/Coffee-Standards-1.pdf): 18 to 22 % extraction | Test limits | High |
| Pouring higher mixes the bed better [while the stream stays whole](https://www.eurekalert.org/news-releases/1079393) | 4 mm nozzle; stream computed to hold together about 2.9 times the drop | Medium: findings are qualitative |
| [Mass-transfer model](https://arxiv.org/pdf/2206.12373) with solubility 212 kg/m³; fast surface and slow core extraction ([Moroney et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC4986356)) | Form of the bed model | Medium: the rates are calibrated here, not taken from the papers |
| [Printed food-contact surfaces](https://all3dp.com/2/is-petg-food-safe/) are hard to clean | No printed part in the wet path | High |

## Could not be confirmed

- The full text of the pour-height study, so its numbers are not used.
- The temperature rating of any specific pump from a maker datasheet.
- The size and drive shape of the KINGrinder P-series crank and body without its catch cup.
- Current-sense scaling on BTS7960 boards, which varies between makers.

Prices were read from listings in December 2026 and will drift. Lines marked `estimate` in the [bill of materials](../hardware/bom.csv) had no listing and add up to $27.

## Similar open projects

[TipsyBrewPourOver](https://github.com/mpboddie/TipsyBrewPourOver) (MIT, ESP32) and [Cafeino](https://hackaday.io/project/174630-cafeino-a-pour-over-coffee-robot) are the closest. No code or geometry was taken from either.
