# Illustrated Step-by-Step Guide: Adding S/PDIF Digital Out to a CDJ-850

This guide walks through both the **DSP56371 firmware patch** (via USB stick) and the **7-part output buffer mod** inside the Pioneer CDJ-850, using Pioneer's own CDJ-400 digital output circuit (`RRV3679` p. 50 & p. 59).

![End-to-End CDJ-850 S/PDIF Mod Overview](images/cdj850-install-overview.svg)

> **Safety notice:** Unplug the CDJ-850 from AC mains before opening the enclosure. Solder with flux, work under magnification on the 0.5 mm LQFP-80 pins, and check continuity/shorts with a multimeter before powering back on.

---

## Part 1 — Build & Flash the Patched Firmware

### 1.1 Clone the repositories

```bash
git clone https://github.com/FruityLemonade/cdj-850-emulator.git
git clone https://github.com/FruityLemonade/cdj-850-spdif.git
```

### 1.2 Obtain stock CDJ-850 v1.13 firmware

Download `CDJ-850v113.zip` from AlphaTheta and unzip `C850MAIN.UPD` into a local folder (for example `./fw/C850MAIN.UPD`).

### 1.3 Extract and verify `main_unpacked.bin`

```bash
cd cdj-850-emulator
./scripts/firmware/prepare_firmware.sh --model cdj850 ../fw/C850MAIN.UPD /tmp/cdj850_prep
```

Confirm every verification line prints `PASS`. The unpacked image is written to `/tmp/cdj850_prep/extract/main_unpacked.bin`.

### 1.4 Patch the DSP56371 segments (`seg2` + `seg4`)

```bash
python3 ../cdj-850-spdif/scripts/patch_cdj850_dsp.py \
  --main /tmp/cdj850_prep/extract/main_unpacked.bin \
  /tmp/cdj850_main_spdif.bin
```

What this changes:
- **`seg2` (82 → 84 words):** sets `PCRD` (`X:$FFFFD7`) and `PRRD` (`X:$FFFFD6`) to `$000003` (enabling `ADO_PD1` pin 69 and `ACI_PD0` pin 70) and inserts `MOVEP #$00002D, X:$FFFFD0` (`XCTR`, identical to CDJ-400 v1.33).
- **`seg4` (3824 → 3847 words):** appends a 23-word DAX ISR at `P:$0EF0` (zero extra RAM, analog ESAI0 TX output stays bit-for-bit identical) and points unused vectors `P:$2A` (`XADE`) and `P:$2E` (`XBLK`) to `P:$0EF0`.

### 1.5 Repack and verify `C850MAIN.UPD`

```bash
python3 scripts/firmware/c850_repack.py pack --version 0.13 \
  ../fw/C850MAIN.UPD \
  /tmp/cdj850_main_spdif.bin \
  /tmp/C850MAIN.UPD

python3 scripts/firmware/c850_repack.py check /tmp/C850MAIN.UPD
```

> **Why `--version 0.13`?** The CDJ-850 updater skips a file whose version string matches the running firmware (`1.13`). Labeling it `0.13` forces the deck to install it.

### 1.6 Flash via USB

1. Copy `/tmp/C850MAIN.UPD` to the root of a **FAT32** USB stick (exact filename: `C850MAIN.UPD`).
2. With power off, hold **SOURCE SELECT/USB + RELOOP** and turn the deck on. Keep holding until the caution screen appears.
3. Wait for `Connect USB storage device into top USB port.`, then plug in the stick.
4. Wait for `NOW UPDATING` → `COMPLETE! Turn the power off` (**do not** unplug power during the flash).
5. Power cycle the deck normally.

---

## Part 2 — Build & Install the Output Buffer Hardware

### 2.1 Parts list

| Qty | Part | CDJ-400 Ref | Notes |
| --- | --- | --- | --- |
| 1 | `2SC2412K` NPN transistor (or `2N3904` / `BC847`) | `Q102` | Check C-B-E pinout on datasheet |
| 1 | `2.7 kΩ` resistor (1/4 W or 1/8 W) | `R109` | Series from `IC301` pin 69 |
| 1 | `1.8 kΩ` resistor | `R144` | Base bias to `V+3R3_A` |
| 1 | `3.9 kΩ` resistor | `R145` | Base bias to `GND` |
| 1 | `220 Ω` resistor | `R147` | Emitter to `GND` |
| 1 | `68 Ω` resistor | `R156` | Coax impedance match |
| 1 | `22 kΩ` resistor | `R1517` | Output pulldown to `GND` |
| 1 | `0.1 µF` film/ceramic cap | `C1506` | DC blocking |
| 1 | `0.01 µF` ceramic cap | `C161` | `V+3R3_A` decoupling |
| 1 | `100 µF / 6.3 V` electrolytic cap | `C162` | `V+3R3_A` bulk decoupling |
| 1 | `6.2 V` TVS diode (`NNCD6.2MF`, optional) | `D1509` | ESD protection on RCA jack |
| 1 | Insulated panel-mount RCA jack | `JA1503` | Rear panel `DIGITAL OUT` |
| — | 30–34 AWG Kynar wire, Kapton tape, small perfboard | — | ~28 × 18 mm board |

### 2.2 Locate `IC301` pins 69, 70, and 73

![IC301 DSPC56371AF180 LQFP-80 pinout and pin 70-73 jumper diagram](images/dsp56371-pinout.svg)

With the deck **unplugged**, disassemble to expose the **MAIN PCB** and find **`IC301` (`DSPC56371AF180`, 80-pin LQFP)**:

1. Locate the pin 1 dot/chamfer and count around to **pins 66–75** (0.5 mm pitch).
2. With a multimeter in continuity mode:
   - Confirm **pin 69 (`ADO_PD1`)** is **not** shorted to `GND` (pin 68) or `+1.25 V` (pin 71).
   - Check whether **pin 70 (`ACI_PD0`)** already has continuity to **pin 73 (`HCKT_PC5`, 11.2896 MHz `CLK_DAC11M`)**.
3. If pin 70 is **not** connected to pin 73, bridge them with a short jumper of 30–34 AWG magnet wire.

*(Optional bench check before soldering the buffer: power on with a track playing and probe **pin 69** with an oscilloscope — you should see a ~3.3 Vpp S/PDIF bi-phase mark waveform at ~2.82 MHz.)*

### 2.3 Output buffer schematic

![S/PDIF Output Buffer Schematic (CDJ-400 Reference)](images/spdif-buffer-schematic.svg)

> **Optional galvanic isolation:** Insert a 1:1 S/PDIF pulse transformer (such as `PE-65612` or `SC947`) between `C1506` and the RCA jack if you want full ground-loop isolation.

### 2.4 Build the buffer on perfboard

![Suggested Perfboard Layout (2.54 mm Pitch, Top View)](images/perfboard-layout.svg)

1. Solder the resistors, capacitors, and NPN transistor onto a small **11 × 6 hole** (~28 × 16 mm) perfboard.
2. Double-check the transistor's **C-B-E pinout** before soldering (`2SC2412K` SOT-23 and `2N3904` TO-92 have different pin orders).
3. Wrap the solder side with **Kapton tape** (or heat-shrink tubing) to prevent shorts against the chassis or PCB.

### 2.5 Wire and test

1. Solder a short Kynar wire from **`IC301` pin 69 (`ADO_PD1`)** to the **`2.7 kΩ` input** on the buffer board.
2. Tap **`V+3R3_A`** (`+3.3 V`) and digital **`GND`** from nearby decoupling capacitors on `IC301`.
3. Drill and mount the **insulated RCA jack** on the rear panel, labeling it **`DIGITAL OUT`**.
4. Run a short shielded coax (or tightly twisted pair) from the buffer output (`0.1 µF` + `22 kΩ` node) to the RCA center pin, and return wire to the RCA shell.
5. **Final checks:**
   - Power on and confirm the **analog RCA output** still works normally.
   - Connect a 75 Ω coaxial cable from **`DIGITAL OUT`** to a digital mixer input (e.g. DJM-800/900/V10) or S/PDIF interface set to **44.1 kHz**.
   - Play a track and verify clean lock and audio across normal playback, pitch bend, Master Tempo, and reverse/scratch.

---

## Reverting to stock firmware

To remove the firmware patch at any time, simply flash the untouched stock `C850MAIN.UPD` (v1.13) via the same **SOURCE SELECT/USB + RELOOP** USB update flow. Because `0.13 < 1.13`, the deck will accept the stock update cleanly.
