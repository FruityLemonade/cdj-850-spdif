# Hardware: DSP pins and output stage

Circuit details come from the Pioneer service manuals named below. Register details come from the NXP DSP56371 user manual (`DSP56371UM.pdf`).

## DSP56371 pins (`DSPC56371AF180`, LQFP-80)

| Pin | Name | Direction | Function |
| --- | --- | --- | --- |
| **69** | `ADO_PD1` | Output | DAX digital audio output (S/PDIF, AES/EBU) |
| **70** | `ACI_PD0` | Input | DAX audio clock input *(misprinted as `ADI_PD0` in the CDJ-800MK2 table)* |
| **73** | `HCKT_PC5` | Output | DAC master clock (`CLK_DAC11M`), 11.2896 MHz = 256 × 44.1 kHz |

The package is 14 × 14 mm with **0.65 mm** pin pitch. The [pinout drawing](images/dsp56371-pinout.svg) shows where the pins sit.

The CDJ-400 and CDJ-800MK2 connect pin 73 straight to pin 70 as well as to the DAC's clock input.

Pins 69 and 70 are inactive until the DSP program assigns them to the DAX through `PCRD` (`X:$FFFFD7`) and `PRRD` (`X:$FFFFD6`). Stock CDJ-850 firmware writes 0 to both, so they stay inactive.

## Reference circuits

Both decks use one NPN emitter follower and a coupling capacitor, with no S/PDIF chip and no transformer:

| Stage | CDJ-400 (`RRV3679` p. 50, 59) | CDJ-800MK2 (`RRV3364` p. 30–31, 35) |
| --- | --- | --- |
| Series resistor from pin 69 | `R109` 2.7 kΩ | `R748` 2.2 kΩ |
| Transistor | `Q102` 2SC2412K | `Q707` 2SC2412K |
| Supply | `V+3R3` (3.3 V) | `V5DAC` (5 V) |
| Supply decoupling | `C161` 0.01 µF, `C162` 100 µF 6.3 V | `C743` 0.01 µF |
| Base bias, to supply | `R144` 1.8 kΩ | `R733` 1.8 kΩ |
| Base bias, to ground | `R145` 3.9 kΩ | `R734` 3.9 kΩ |
| Emitter resistor | `R147` 220 Ω | `R735` 220 Ω |
| Series output resistor | `R156` 68 Ω | `R736` 68 Ω |
| Coupling capacitor | `C1506` 0.1 µF | `C809` 0.1 µF |
| Output pulldown | `R1517` 22 kΩ | `R821` 22 kΩ (`R820` 0 Ω in series) |
| ESD protection | `D1509` NNCD6.2MF | none |
| Jack | `JA1503` (`DKB1089-A`) | `JA802` (`PKB1033-`) |

This project uses the CDJ-400 version, because the CDJ-850 has the same 3.3 V rail for its DSP:

![Output buffer schematic with expected levels](images/spdif-buffer-schematic.svg)

### Do the levels add up?

Calculated from the CDJ-400 values, with a 3.3 V swing on pin 69:

- **Base:** the three resistors divide the swing down to 1.55 V (low) and 2.58 V (high), about 1.03 Vpp.
- **Output impedance:** 68 Ω plus roughly 8 Ω from the transistor, close to the 75 Ω that coax needs.
- **At the jack:** about 1.0 Vpp open and about 0.5 Vpp into 75 Ω, which is the consumer S/PDIF level.

The CDJ-800MK2 values give about 0.6 Vpp into 75 Ω from its 5 V supply. Do not mix the two columns.

### Isolation transformer (optional)

A 1:1 S/PDIF pulse transformer (such as `PE-65612`) breaks ground loops. Connect the primary between the buffer's OUT and GND, and the secondary between the RCA centre and shell. The shell must then **not** touch the deck's ground or chassis.

## Still to check on a CDJ-850 (`RRV4128` p. 68–75)

1. **Pin 69:** it must not be tied to ground or a supply. The patch turns it into an output, so a tied pin would be a short.
2. **Pin 70:** is it already connected to pin 73? If not, is it unconnected? Unused inputs are often grounded, and a jumper from a grounded pin 70 to pin 73 would short the clock that runs the DAC.
3. **Supply:** find a `V+3R3_A` point near `IC301` for the buffer. It draws roughly 10 to 15 mA.
