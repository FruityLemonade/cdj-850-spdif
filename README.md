# cdj-850-spdif

Adding a coaxial **S/PDIF (IEC 60958)** digital audio output to the **Pioneer CDJ-850** using the built-in **DAX** transmitter inside its **DSP56371** audio DSP.

No proprietary firmware binaries or service manual PDFs are included in this repository.

## Why this is possible

The **CDJ-850**, **CDJ-400**, and **CDJ-800MK2** all use the exact same audio DSP (**`DSPC56371AF180`**, NXP/Freescale Symphony 80-pin LQFP):

| Player | Audio DSP | DAC | Digital Out |
| --- | --- | --- | --- |
| **CDJ-850** | `IC301` `DSPC56371AF180` | `IC302` `PCM1742KE` | *(not populated)* |
| **CDJ-400** | `IC105` `DSPC56371AF180` | `IC103` `PCM1742KE` | `JA1503` (RCA coax) |
| **CDJ-800MK2** | `IC701` `DSPC56371AF180-K` | `IC702` `PE8001A` | `JA802` (RCA coax) |

Neither the CDJ-400 nor the CDJ-800MK2 uses an external S/PDIF transmitter IC. Both drive their RCA coaxial output directly from the DSP56371's built-in **DAX** peripheral (**pin 69 `ADO_PD1`**, clocked by **pin 70 `ACI_PD0`** ← **pin 73 `HCKT_PC5`** 11.2896 MHz master clock) through a single NPN emitter-follower buffer and capacitive coupling.

## Status

- [x] Verify CDJ-400 (`RRV3679`) and CDJ-800MK2 (`RRV3364`) digital output circuits — see [docs/hardware.md](docs/hardware.md)
- [x] Confirm whether stock CDJ-850 v1.13 DSP firmware enables DAX — **no**, `seg2` clears `PCRD`/`PRRD` to `$000000` and `seg4` leaves the DAX vectors unused; see [docs/dsp-firmware.md](docs/dsp-firmware.md)
- [x] Extract and trace CDJ-400 v1.33 DSP56371 DAX init (`seg2`) and ISR (`seg4`) — see [docs/dsp-firmware.md](docs/dsp-firmware.md)
- [ ] Verify CDJ-850 PCB/schematic (`RRV4128` p. 68–75) connections on `IC301` pins 69 & 70
- [ ] Port CDJ-400's `seg2` DAX init and `seg4` DAX ISR to CDJ-850 v1.13
- [ ] Test patched DSP image in the emulator's DSP56300 core (`cdj-850-emulator`)
- [ ] Build and install the output buffer + RCA jack on physical hardware and verify with an oscilloscope / mixer digital input

## Documentation

- [docs/hardware.md](docs/hardware.md) — Service manual schematic comparison, DSP56371 DAX pinout, and output buffer BOM
- [docs/dsp-firmware.md](docs/dsp-firmware.md) — CDJ-850 v1.13 vs. CDJ-400 v1.33 DSP56371 DAX analysis and patch blueprint

## Related repositories

- [FruityLemonade/cdj-850-emulator](https://github.com/FruityLemonade/cdj-850-emulator) — Emulator, firmware unpacking scripts, DSP56300 core, and service manual digests
- [FruityLemonade/cdj-850-mods](https://github.com/FruityLemonade/cdj-850-mods) — CDJ-850 and CDJ-350 SH-2A firmware mods and patch tooling
