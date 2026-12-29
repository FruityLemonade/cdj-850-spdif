# Hardware: DSP56371 DAX Pinout & Output Stage

Findings verified from the official Pioneer service manuals and the NXP `DSP56371` datasheet / user manual (`DSP56371UM.pdf`).

## DSP56371 (`DSPC56371AF180`, LQFP-80) pins

| Pin | Name | Direction | Function |
| --- | --- | --- | --- |
| **69** | `ADO_PD1` | Output | DAX digital audio output (AES/EBU, CP-340, S/PDIF / IEC 60958) |
| **70** | `ACI_PD0` | Input | DAX external audio clock input *(misprinted as `ADI_PD0` in CDJ-800MK2 table)* |
| **73** | `HCKT_PC5` | Output | ESAI0 TX master clock (`CLK_DAC11M` / `DAC11M`, 11.2896 MHz = 256 × 44.1 kHz) |

Both the CDJ-400 and CDJ-800MK2 loop **pin 73 (`HCKT_PC5`)** directly back into **pin 70 (`ACI_PD0`)** alongside feeding the DAC's `MCLK`.

After hardware reset, `ADO_PD1` and `ACI_PD0` default to disconnected/GPIO until the DSP firmware configures `PCRD` (`X:$FFFFD7`) and `PRRD` (`X:$FFFFD6`).

## CDJ-400 vs. CDJ-800MK2 reference circuit

Neither deck uses an external S/PDIF transmitter IC or a pulse transformer. Both use the same single-transistor NPN emitter-follower buffer and AC coupling into an RCA jack:

| Stage | CDJ-400 (`RRV3679` p. 50, 59) | CDJ-800MK2 (`RRV3364` p. 30–31, 35) |
| --- | --- | --- |
| Series resistor from pin 69 | `R109` = `2.7 kΩ` | `R748` = `2.2 kΩ` |
| Buffer transistor | `Q102` = `2SC2412K(RS)` | `Q707` = `2SC2412K(RS)-TLB` |
| Buffer supply | `V+3R3` (3.3 V) | `V5DAC` (5 V) |
| Supply decoupling | `C161` `0.01 µF` + `C162` `100 µF/6.3 V` | `C743` `0.01 µF` |
| Base bias divider | `R144` = `1.8 kΩ` (to `V+3R3`), `R145` = `3.9 kΩ` (to `GNDD`) | `R733` = `1.8 kΩ` (to `V5DAC`), `R734` = `3.9 kΩ` (to `GNDD`) |
| Emitter resistor | `R147` = `220 Ω` (to `GNDD`) | `R735` = `220 Ω` (to `GNDD`) |
| Series output resistor | `R156` = `68 Ω` | `R736` = `68 Ω` |
| DC-blocking capacitor | `C1506` = `0.1 µF` | `C809` = `0.1 µF` |
| Output pulldown | `R1517` = `22 kΩ` | `R821` = `22 kΩ` (`R820` = `0 Ω`) |
| ESD protection | `D1509` = `NNCD6.2MF` (6.2 V TVS) | None |
| Output connector | `JA1503` (`DKB1089-A`, RCA) | `JA802` (`PKB1033-`, RCA) |

### Signal flow

```text
DSP56371 pin 73 (HCKT_PC5, 11.2896 MHz) ──┬──> DAC MCLK (PCM1742KE pin 16)
                                           └──> DSP56371 pin 70 (ACI_PD0)

DSP56371 pin 69 (ADO_PD1) ──[2.7 kΩ]──┬──> Q (2SC2412K) base
                                      ├──[1.8 kΩ]── V+3R3 (or +5 V)
                                      └──[3.9 kΩ]── GND

Q collector ── V+3R3 (decoupled with 0.01 µF + 100 µF to GND)
Q emitter   ──┬──[220 Ω]── GND
              └──[68 Ω]──[0.1 µF]──┬──[22 kΩ]── GND
                                   ├──[6.2 V TVS]── GND  (optional, CDJ-400)
                                   └──> RCA jack center pin
```

> **Note:** A 1:1 S/PDIF pulse transformer (e.g., PE-65612 / SC947) can optionally be added between the series resistor / AC-coupling cap and the RCA jack for galvanic isolation and ground-loop immunity.

## Checks needed on the CDJ-850 (`RRV4128` p. 68–75)

1. Confirm what is connected to `IC301` **pin 69 (`ADO_PD1`)** (NC, pulled low, or tied to GND).
2. Confirm whether `IC301` **pin 70 (`ACI_PD0`)** is already tied to **pin 73 (`HCKT_PC5` / `CLK_DAC11M`)** — if not, add a short jumper between pin 70 and pin 73.
3. Choose a clean supply rail for the buffer (`V+3R3_A` to match CDJ-400, or `V+5_A` to match CDJ-800MK2).
