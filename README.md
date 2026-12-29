# cdj-850-spdif

Adds a coaxial **S/PDIF (IEC 60958)** digital output to the **Pioneer CDJ-850**. The deck's audio DSP already contains an S/PDIF transmitter that Pioneer left switched off. A firmware patch turns it on, and a small one-transistor board brings the signal out to an RCA jack.

![Block diagram of the mod](docs/images/cdj850-install-overview.svg)

> **Status: works in simulation, not yet tried on a real deck.** Nobody has confirmed how pins 69 and 70 of `IC301` are wired on the CDJ-850 board. Do the [meter checks](docs/guide.md#part-1-check-ic301-before-anything-else) first.

> **Built a file with an earlier version of this patch? Do not flash it.** The first version put the DSP program in memory that the deck erases at start-up. See [what was wrong](docs/dsp-firmware.md#what-was-wrong-with-the-first-version).

No firmware or service manual pages are included in this repository.

## Start here

- **[docs/guide.md](docs/guide.md)**: the illustrated step-by-step guide
- [docs/hardware.md](docs/hardware.md): DSP pins, the reference circuits in other decks, signal levels
- [docs/dsp-firmware.md](docs/dsp-firmware.md): what the patch changes and how it was tested

## Why this is possible

Three Pioneer decks use the same audio DSP, the NXP/Freescale `DSPC56371AF180`. Two of them have a digital output:

| Player | Audio DSP | DAC | Digital out |
| --- | --- | --- | --- |
| **CDJ-850** | `IC301` `DSPC56371AF180` | `IC302` `PCM1742KE` | none |
| **CDJ-400** | `IC105` `DSPC56371AF180` | `IC103` `PCM1742KE` | `JA1503` (RCA coax) |
| **CDJ-800MK2** | `IC701` `DSPC56371AF180-K` | `IC702` `PE8001A` | `JA802` (RCA coax) |

Neither deck uses a separate S/PDIF chip. The DSP's own transmitter, the **DAX**, drives the jack from **pin 69** through a single transistor. It takes its clock on **pin 70**, which is fed by the 11.2896 MHz DAC clock from **pin 73**.

The CDJ-850's DSP program is a close relative of the CDJ-400's and still prepares the data the DAX needs. Only the last steps are missing.

## Status

- [x] Compare the CDJ-400 (`RRV3679`) and CDJ-800MK2 (`RRV3364`) digital output circuits
- [x] Confirm that stock CDJ-850 v1.13 leaves the DAX off
- [x] Trace how CDJ-400 v1.33 drives the DAX
- [x] Write a patch that changes the DSP program in place
- [x] Run the patched program on the emulator's DSP core with a DAX model: S/PDIF carries the DAC's samples exactly, and the DAC output is unchanged
- [ ] Check the wiring of `IC301` pins 69 and 70 on a CDJ-850 (`RRV4128` p. 68–75, or a meter)
- [ ] Build it, then check it with a scope and a mixer's digital input

## Usage

```bash
python3 scripts/patch_cdj850_dsp.py --main main_unpacked.bin main_spdif.bin
```

`main_unpacked.bin` comes from [cdj-850-emulator](https://github.com/FruityLemonade/cdj-850-emulator); the [guide](docs/guide.md#part-2-build-and-flash-the-patched-firmware) covers unpacking, repacking and flashing. The script accepts stock v1.13 only and writes nothing if any word it expects is different.

## Tests

The patcher tests need no firmware:

```bash
python3 -m unittest discover tests
```

The full simulation needs a C compiler, a `cdj-850-emulator` checkout and your own unpacked image:

```bash
tests/run_dax_test.sh ../cdj-850-emulator main_unpacked.bin /tmp/dax
```

## Related repositories

- [FruityLemonade/cdj-850-emulator](https://github.com/FruityLemonade/cdj-850-emulator): emulator, firmware unpacking and repacking, DSP56300 core, service manual digests
- [FruityLemonade/cdj-850-mods](https://github.com/FruityLemonade/cdj-850-mods): CDJ-850 and CDJ-350 firmware mods and patch tooling
