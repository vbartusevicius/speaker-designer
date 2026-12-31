# How to use Speaker Designer

Each section is one task. Not running yet? See [Start it](../README.md#start-it).

- [Design a speaker](#design-a-speaker)
- [Buy parts in a safe order](#buy-parts-in-a-safe-order)
- [Load the crossover into a DSP](#load-the-crossover-into-a-dsp)
- [Use your own measurements](#use-your-own-measurements)
- [Add your own driver](#add-your-own-driver)
- [Cut the panels](#cut-the-panels)
- [Make the passive crossover board](#make-the-passive-crossover-board)
- [Save, share and undo](#save-share-and-undo)
- [Words used in the app](#words-used-in-the-app)

## Design a speaker

1. In **Start**, pick a template. Change the cabinet size if you need to.
2. Press **Open CAD Workbench**.
3. Under **Design goals**, set your budget and amplifier: **Stereo amp** (passive crossover) or **DSP + 6 ch** (active crossover).
4. Pick a driver set from **Recommended**, or press **Change** on a driver.
5. Press **Optimize**. It moves the drivers and tunes the port and crossover together.
6. Check that the label above the drawing says **Ready**. If not, read the **notes**.
7. Check the **Xmax** tab under the chart, even if the label says **Ready**. Above 100 %, the woofer cone moves too far: lower the **Power** or choose a woofer with more Xmax.
8. Open **Build** and press **Download project ZIP**.

**Subwoofer:** pick **Subwoofer**, choose a driver, press **Design the enclosure**, then **Open in CAD Workbench**.

## Buy parts in a safe order

A simulation can be wrong about your exact drivers. This order costs the least if it is:

1. **Drivers.** Measure their diameter, cut-out and depth. Correct the design if they differ.
2. **Wood and cabinet parts.**
3. **Active:** DSP, amplifiers, and one protection capacitor for each tweeter. **Passive:** nothing yet.
4. **Passive only:** build the cabinet, [measure in it](#use-your-own-measurements), then order the crossover parts.

**Build → Shopping list** uses the same order. One exception: for active designs the protection capacitor is listed under **Crossover parts**. Buy it with the DSP. Choose your country there for an estimate with shipping and VAT.

## Load the crossover into a DSP

1. In **Design goals**, set the amplifier to **DSP + 6 ch**.
2. Open **Build → Wiring & crossover** and press **Download DSP files (ZIP)**.
3. Unzip it and open `README.md`. It has the loading steps and the gain and polarity of each output.
4. Load the file for your device:

| Device | File | Set by hand |
|---|---|---|
| miniDSP at 96 kHz (2x4 HD, Flex) | `minidsp_96k/` | Gain and polarity |
| miniDSP at 48 kHz (first 2x4, Flex HTx, Flex with Dirac) | `minidsp_48k/` | Gain and polarity |
| CamillaDSP 3 or newer | `camilladsp.yml` | Your sound card (`devices:`) |
| Equalizer APO, 7.1 sound card | `equalizer_apo.txt` | Nothing |
| Hypex and others | Table in `README.md` | Everything |

> [!WARNING]
> Start with the volume right down and the tweeter unplugged. Check with a quiet tone that each output plays the right driver. Bass destroys a tweeter.

Keep the protection capacitor in each tweeter cable. It is in the shopping list, and the simulation includes it.

The files were checked by calculation, and CamillaDSP itself accepts its file. They have not been tried on a real miniDSP or in Equalizer APO.

## Use your own measurements

You need a calibrated microphone and [REW](https://www.roomeqwizard.com/) (free).

1. Press **Drivers**, find your driver and press **Specs**. The measuring steps are at the bottom.
2. Choose where you measured: on a large flat wall, or in the finished cabinet.
3. Upload the response (**FRD**) and, for passive crossovers, the impedance (**ZMA**).
4. Read the check results. Orange means the design may come out wrong.
5. The crossover is tuned again. The label above the chart changes from **Data: datasheet** to **partly measured** or **measured**.

If you set the crossover by hand, it is not tuned again. Press **XO** to do it.

A file is plain text with one line per frequency: `frequency value phase`. Phase is optional.

## Add your own driver

1. Press **Drivers** and open **Add a custom driver** at the bottom of the window.
2. Enter the datasheet values. A woofer also needs `Vas`.
3. Press **Use** on the new driver.

It is saved in `userdata/custom_drivers.json`. On a [read-only server](hosting.md#host-it-publicly) this is switched off.

## Cut the panels

Open **Build → CNC & panels**.

| You have | Use |
|---|---|
| A CNC shop | **All panels (DXF)** and **CNC order note (MD)** |
| A saw, or a shop that saws | **Sheet layout** and **Cut list (CSV)** |
| A jigsaw and a printer | **SVG 1:1** under each panel, printed at 100 % |

DXF layers tell the machine what to do:

| Layer | Meaning |
|---|---|
| `OUTLINE` | Edge of the panel |
| `CUT_THROUGH` | Hole through the panel |
| `POCKET_x.xMM` | Recess with this depth |
| `DRILL_x.xMM` | Pilot hole with this diameter |
| `CHAMFER_REAR` | 45° cut on the back side |
| `CENTER`, `TEXT` | Marks and labels. Do not cut. |

The left and right front panels are mirror images. Do not cut the same one twice.

## Make the passive crossover board

1. Set the amplifier to **Stereo amp**.
2. Open **Build → Wiring & crossover**.
3. Press **Verify passive network with ngspice** to check the circuit with parts you can buy.
4. Choose **1 Board** or **Per Driver**, then one of these:
   - **Gerber + Drill ZIP** to order a circuit board, or the **KiCad** file to edit it.
   - **1:1 SVG** or **CNC DXF** to build it on plywood.

## Save, share and undo

- **Save** downloads your project as a file. **Open** loads it.
- The file does not contain your own drivers or measurements. Send those separately.
- The current project stays in your browser. Another browser or computer does not see it.
- **Undo** reverts the last change. **Reset** starts again with the defaults.

## Words used in the app

| Word | Meaning |
|---|---|
| **F3** | Where the bass is 3 dB quieter than the rest. Lower is deeper. |
| **fb** | The note the port is tuned to |
| **f_wm**, **f_mt** | Crossover points: woofer to midrange, midrange to tweeter |
| **Xmax** | How far the cone can move before it distorts |
| **SPL** | Loudness in dB |
| **XO** | Crossover: sends each driver its part of the sound |
| **BEM** | The slow, independent 3D check |
| **S / M / Ø** | Solo, mute, and swap the polarity of a driver |

The **?** button in the app explains more.
