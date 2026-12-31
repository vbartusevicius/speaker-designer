# How it works

- [Accuracy](#accuracy)
- [From space to files](#from-space-to-files)
- [Calculation engines](#calculation-engines)
- [Where the driver data comes from](#where-the-driver-data-comes-from)

## Accuracy

The label **Data:** above the chart says what a result rests on: datasheets, or your own measurements.

| Result | How far to trust it |
|---|---|
| Bass depth and box tuning | Good if your drivers match their datasheet. Room effects are not included. |
| Response on axis | Good for comparing designs. Fine detail needs real measurements. |
| Response off axis | Compared with the 3D calculation up to 1 kHz: about 1 dB off in front, up to 3 dB behind the box |
| **Build spread** | Uses assumed driver differences, not figures from the makers |
| Loudness limits | Cone movement, power rating and port noise. The DSP high-pass that protects the woofer is not counted, so real cone movement in deep bass is lower. Heat build-up is not included. |
| Panel sizes | Exact for the sizes you entered. Driver cut-outs are only as good as the driver data. |
| Shipping and VAT | Estimate for one shop. The shopping cart shows the real price. |

## From space to files

```mermaid
flowchart LR
    A["Cabinet size<br/>and goals"] --> B["Driver choice"]
    B --> C["Simulation<br/>box · port · crossover"]
    C --> D["Tuning"]
    D --> C
    C --> E["Checks<br/>ngspice · 3D"]
    C --> F["Files<br/>DXF · DSP · Gerber · lists"]
```

Every file is made from the same simulated design. If you move a driver, the sound, the hole in the panel and the parts list all change.

**Optimize** and **XO** differ:

| Button | Changes | Judges |
|---|---|---|
| **Optimize** | Driver positions, port, crossover | Sound straight ahead |
| **XO** | Crossover only | Sound straight ahead and at nearby seats |

## Calculation engines

| Engine | Used for | Code | Licence |
|---|---|---|---|
| Built-in solver | Box, port, cabinet edges, crossover, off-axis sound | `app/physics/` | MIT |
| [bempp-cl](https://github.com/bempp/bempp-cl) | 3D check of the cabinet, 80 to 1200 Hz | `app/design/bem.py` | MIT |
| [ngspice](https://ngspice.sourceforge.io/) | Check of the passive crossover with parts you can buy | `app/design/spice.py` | BSD |

## Where the driver data comes from

- **About 1,290 drivers** come from `driver-base` (CC BY 4.0).
- **21 more** are entered by hand and have a price in euros.
- **Sizes marked "Estimated — verify before CNC"** are not from a drawing. Measure the real driver.

All of it is in `app/data/drivers.json`. To refresh it, see [Update drivers and prices](hosting.md#update-drivers-and-prices).
