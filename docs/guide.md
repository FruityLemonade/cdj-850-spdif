# Step-by-step guide: S/PDIF output for a CDJ-850

You will check two pins, flash a patched firmware, and add a small buffer board with an RCA jack.

![How the mod fits together](images/cdj850-install-overview.svg)

> **Not yet proven on a real deck.** The firmware patch works in simulation, but nobody has reported a finished build. You could be the first, so treat it as an experiment.

> **Safety:** unplug the deck from the mains before opening it, and keep it unplugged for all meter checks and soldering. The power supply section carries mains voltage when plugged in.

**You need:** a multimeter, a fine soldering iron, flux, magnification, a FAT32 USB stick, a computer with Python 3 and Git, and the [parts below](#31-parts). A scope helps but is not required.

---

## Part 1: Check IC301 before anything else

The patched firmware makes pin 69 an output. If the board ties that pin to ground, flashing first would short it, so check before you flash.

![Location of pins 69, 70 and 73 on IC301](images/dsp56371-pinout.svg)

1. Unplug the deck, open it and find **`IC301`** (`DSPC56371AF180`, 80 pins) on the MAIN board.
2. Find the pin 1 mark. Turn your view so the mark is at the top left. Pins 61 to 80 are now along the top edge, counting from **right to left**.
3. Set the meter to continuity and check:

| Measure | You want | If not |
| --- | --- | --- |
| 69 to 68 (GND), 71 (+1.25 V) and 75 (+3.3 V) | all open | **Stop.** Do not flash the patch until pin 69 is freed. |
| 70 to 73 | connected | See the next row. |
| 70 to 68 (GND) and 75 (+3.3 V), if 70 to 73 is open | both open | Do **not** fit the jumper. Pin 70 has to be freed first. |

4. Only if pin 70 is completely unconnected, join **pin 70 to pin 73** with a short piece of 30–34 AWG insulated wire. Check again that neither pin touches its neighbours.

Without a clock on pin 70 the DAX stays silent, but the deck still plays normally through its analog outputs.

---

## Part 2: Build and flash the patched firmware

### 2.1 Get the tools and the stock firmware

```bash
git clone https://github.com/FruityLemonade/cdj-850-emulator.git
```

```bash
git clone https://github.com/FruityLemonade/cdj-850-spdif.git
```

Download the official [CDJ-850 v1.13 update](https://downloads.support.alphatheta.com/firmwares/dj-players/CDJ-850/CDJ-850v113.zip) and unzip it, so that you have `fw/C850MAIN.UPD` next to the two folders.

### 2.2 Unpack it

```bash
cd cdj-850-emulator
```

```bash
./scripts/firmware/prepare_firmware.sh --model cdj850 ../fw/C850MAIN.UPD /tmp/cdj850_prep
```

Every line under `verify:` must say `PASS`. The output folder must be new or empty.

### 2.3 Patch it

```bash
python3 ../cdj-850-spdif/scripts/patch_cdj850_dsp.py --main /tmp/cdj850_prep/extract/main_unpacked.bin /tmp/cdj850_main_spdif.bin
```

The script lists each change and ends without writing anything if the image is not stock v1.13. [dsp-firmware.md](dsp-firmware.md#the-patch) explains the changes.

### 2.4 Repack and check it

```bash
python3 scripts/firmware/c850_repack.py pack --version 0.13 ../fw/C850MAIN.UPD /tmp/cdj850_main_spdif.bin /tmp/C850MAIN.UPD
```

```bash
python3 scripts/firmware/c850_repack.py check /tmp/C850MAIN.UPD
```

The check must end with `OK`.

**Why version 0.13?** The updater skips a file that carries the version it is already running. A version starting with 0 is always installed, and the deck then shows `Ver 0.13`, so you can tell that it is patched.

### 2.5 Flash it

1. Copy `/tmp/C850MAIN.UPD` to the top folder of a **FAT32** USB stick. Keep the name `C850MAIN.UPD`.
2. With the deck off, hold **USB** (source select) and **RELOOP/EXIT**, and switch it on. Keep holding until the caution screen appears.
3. When it asks for a USB device in the top port, insert the stick.
4. Wait for `NOW UPDATING` to change to `COMPLETE!`. **Do not cut the power during the update.**
5. Switch the deck off and on.
6. Play a track and check the normal analog output before you go on.

If an update is interrupted, the deck may show `E-7024`. Repeat the same USB steps to recover it.

---

## Part 3: Build the buffer board

### 3.1 Parts

Ten parts plus the jack, and one optional diode:

| Qty | Part | CDJ-400 ref. | Purpose |
| --- | --- | --- | --- |
| 1 | NPN transistor, `2N3904` (Pioneer uses the SMD `2SC2412K`) | `Q102` | Buffer |
| 1 | 2.7 kΩ | `R109` | In series from pin 69 |
| 1 | 1.8 kΩ | `R144` | Base bias to 3.3 V |
| 1 | 3.9 kΩ | `R145` | Base bias to GND |
| 1 | 220 Ω | `R147` | Emitter to GND |
| 1 | 68 Ω | `R156` | Matches the 75 Ω cable |
| 1 | 22 kΩ | `R1517` | Output to GND |
| 1 | 0.1 µF film or ceramic | `C1506` | Blocks DC |
| 1 | 0.01 µF ceramic | `C161` | Supply decoupling |
| 1 | 100 µF, 6.3 V or more | `C162` | Supply decoupling |
| 1 | 6.2 V ESD diode, *optional* | `D1509` | Protects the output |
| 1 | Insulated panel-mount RCA jack | `JA1503` | `DIGITAL OUT` |

Resistors are ⅛ W. You also need perfboard, 30–34 AWG insulated wire, thin coax and Kapton tape.

### 3.2 Schematic

![Output buffer schematic with expected levels](images/spdif-buffer-schematic.svg)

### 3.3 Layout

![Perfboard layout, component side and solder side](images/perfboard-layout.svg)

1. Cut the perfboard to 19 × 8 holes (about 50 × 22 mm).
2. Fit the parts as in the upper drawing and join them as in the lower one.
3. Check the transistor's pin order in its datasheet. The drawing is for a `2N3904`.
4. Before connecting it to the deck, measure from +3.3 V to GND. Once `C162` has charged it should read a few kΩ, not a short.
5. Cover the solder side with Kapton tape.

### 3.4 Connect it

With the deck unplugged:

1. **IN:** the shortest practical insulated wire to `IC301` **pin 69**.
2. **+3.3 V and GND:** take `V+3R3_A` and digital ground from a decoupling capacitor near `IC301`. Confirm the 3.3 V point with a meter first.
3. **OUT and GND:** thin coax to the RCA jack, with OUT on the centre and GND on the shell.
4. Fix the board and wires so that nothing can touch the chassis or the mains section.
5. Check again that pin 69 is not shorted to its neighbours or to ground.

A [pulse transformer](hardware.md#isolation-transformer-optional) can isolate the output, but start without one.

---

## Part 4: Test it

1. Switch the deck on and check that the analog output still works.
2. Connect **DIGITAL OUT** to a mixer or interface with a 75 Ω coax cable. Set the input to S/PDIF and, if it asks, **44.1 kHz**.
3. Play a track. Then try tempo, Master Tempo, scratching and reverse.

On a scope you should see something like this:

![Expected S/PDIF waveform at pin 69 and at the jack](images/spdif-waveform.svg)

| Symptom | Look at |
| --- | --- |
| Nothing on pin 69 | Does the deck show `Ver 0.13`? Is there 11.2896 MHz on pin 70? |
| Signal on pin 69, nothing at the jack | Transistor orientation, 3.3 V on the collector, `C1506` |
| Signal at the jack, but the mixer does not lock | Level (about 0.5 Vpp with the cable connected), 75 Ω cable, input set to 44.1 kHz |
| Mixer locks, but no sound | Mixer input selection. Compare with the analog output |
| Deck shows `E-6002` | The DSP did not start. Check for shorts at `IC301`, then flash stock firmware |

---

## Going back to stock

Flash the original `C850MAIN.UPD` with the same steps as in [2.5](#25-flash-it). The deck accepts it because its version differs from `0.13`. The buffer board can stay in: stock firmware leaves pin 69 inactive.
