# DSP firmware: CDJ-850 v1.13 and CDJ-400 v1.33

How the CDJ-400 drives its S/PDIF output, what the CDJ-850 leaves out, and what the patch puts back.

Both programs come from Pioneer's public updates, unpacked with `cdj-850-emulator`'s `scripts/firmware/prepare_firmware.sh` and split with `scripts/dsp/extract_segments.py`. Addresses below are from disassembly.

## Registers

| Address | Register | Purpose |
| --- | --- | --- |
| `X:$FFFFD0` | `XCTR` | DAX control, bits 5:0 = `XSB`, `XCS1`, `XCS0`, `XBIE`, `XUIE`, `XDIE` |
| `X:$FFFFD1` | `XNADR` | Validity, user and channel status bits. Channel status is bit 12 (A) and bit 15 (B) |
| `X:$FFFFD2` | `XADRA` | Left sample, 24-bit, MSB-aligned |
| `X:$FFFFD3` | `XADRB` | Right sample, 24-bit, MSB-aligned |
| `X:$FFFFD4` | `XSTR` | DAX status (`XBLK`, `XAUR`, `XADE`) |
| `X:$FFFFD5` | `PDRD` | Port D data (`PD0` = `ACI`, `PD1` = `ADO`) |
| `X:$FFFFD6` | `PRRD` | Port D direction |
| `X:$FFFFD7` | `PCRD` | Port D control. `3` gives pins 69 and 70 to the DAX |
| `X:$FFFFFE` | `IPRP` | Peripheral interrupt priority. Bits 1:0 = ESAI, bits 7:6 = DAX, `0` = off |

DAX interrupt vectors: `P:$28` underrun, **`P:$2A` block transferred** (every 192 frames), **`P:$2E` audio data empty** (all other frames). These follow the open-source [dsp56300](https://github.com/dsp56300/dsp56300) emulator's table for the related DSP56362, and match what the two CDJ-400 handlers do.

## The four boot segments

| Segment | CDJ-850 v1.13 | CDJ-400 v1.33 | Contents |
| --- | --- | --- | --- |
| `seg1` | `0x0C155B28` (9 words) | `0x3108DC88` (9 words) | Clock setup |
| `seg2` | `0x0C155B49` (82 words) | `0x3108DCAC` (88 words) | Peripheral setup |
| `seg3` | `0x0C155C45` (896 words) | `0x3108DDBC` (896 words) | Tables and variables, **identical** |
| `seg4` | `0x0C1566CB` (3824 words) | `0x3108E844` (3713 words) | Main program and interrupts |

## What the CDJ-850 leaves out

| Step | CDJ-400 | CDJ-850 |
| --- | --- | --- |
| Give pins 69/70 to the DAX | `seg2 P:$002F–30`: `PCRD = PRRD = $000003` | same place: both `$000000` |
| Start the DAX | `seg2 P:$0050`: `XCTR = $00002D` | missing |
| Allow its interrupts | `seg4 P:$0E4F`: `IPRP = $000043` | `seg4 P:$0EBE`: `IPRP = $000003` |
| Block interrupt | `P:$2A` → `P:$03EE` | unused |
| Data interrupt | `P:$2E` → `P:$03F4` | unused |

`XCTR = $00002D` means start of block set, clock from pin 70 at 256 × fs, and block and data interrupts on.

What both share:

- **Clock:** `TCCR = $F4C200` and `TCR = $527D00` are the same, so pin 73 outputs 11.2896 MHz on both decks, and the DAC gets 24-bit samples in 32-bit slots.
- **Output ring:** 64 words at `Y:$0E80`, holding MSB-aligned 24-bit samples, left then right. `X:$00` is the DAC's read pointer and starts at `$0E84`.
- **DAX pointer:** `seg3` sets `Y:$13 = $0E80`, two frames behind the DAC. The CDJ-850 program never touches it again.
- **Channel status:** `seg3` sets `Y:$14 = $008000` (category "CD"). The code that updates it from MAIN's command word is still there on the CDJ-850, at `P:$0CA5–$0CB5`.

## The patch

![How the DAC and the DAX share the output ring](images/dsp-data-flow.svg)

[`scripts/patch_cdj850_dsp.py`](../scripts/patch_cdj850_dsp.py) replaces words in place. No segment grows or moves, and the image keeps its size.

| Where | Change |
| --- | --- |
| `seg2 P:$002F`, `P:$0030` | `PCRD` and `PRRD` = `$000003` |
| `seg2 P:$004D–4E` | Two clears of `XADRA` become `XCTR = $00002D`. The handler fills `XADRA` anyway |
| `seg4 P:$002A`, `P:$002E` | Vectors to the new handler |
| `seg4 P:$00E0–F6` | The handler, 23 words, in the empty part of the vector table |
| `seg4 P:$0EBE` | `IPRP = $000043` |

Once per frame the handler sends the next channel status bit, then the left and right samples from the ring at `Y:$13`. At the start of each 192-frame block it reloads the status bits from `Y:$14`. It runs at a lower priority than the DAC interrupt, which can interrupt it at any time.

The samples go out with all 24 bits, as the DAC gets them. The CDJ-400 rounds to 16 bits at this point.

The handler sits at `P:$00E0` to stay clear of `P:$0080`, where the `dsp_probe` mod in `cdj-850-mods` puts its code.

## Test results

`tests/run_dax_test.sh` runs the DSP program on the emulator's DSP core with a model of the DAX around it. The model delivers an interrupt only if the program has set up the pins, `XCTR` and `IPRP` itself. Each run plays three seconds of a stereo test signal, starting the DAX at five different offsets from the DAC.

| Program | DAX interrupts | Underruns | S/PDIF compared with the DAC | DAC compared with stock |
| --- | --- | --- | --- | --- |
| Stock v1.13 | none, DAX off | – | – | – |
| Patched, all 5 offsets | every frame (about 134,300) | 0 | 0 mismatches in about 130,300 frames, 3 frames later | identical |

Channel status in this run started `0010 0000 0100 0000`, then zeros: consumer format, PCM audio, copying permitted, 44.1 kHz.

The S/PDIF comparison covers the upper 16 bits, which is what the harness records from the DAC. The repacked `C850MAIN.UPD` passes `c850_repack.py check` and unpacks to the same patched image.

**Not covered:** the electrical side, the board wiring, and real DAX hardware. The model is built from the register descriptions and the CDJ-400's code, not from a measured chip.

## What was wrong with the first version

The first version of the patch could not have worked on a deck:

1. **The patched segments were erased before use.** They were appended at `0x0C392320`. MAIN's start-up code zeroes `0x0C1E27E0–0x0DDEFA20` before it uploads the DSP program, so the DSP would have received zeros. The deck would probably have stopped with `E-6002`.
2. **The DAX interrupts stayed off.** `IPRP` was left at `$000003`. In the new test this version gets no interrupts at all, so the output is silent.
3. **The samples were clipped.** They were shifted left by 8 bits although they already are 24-bit. With interrupts forced on, 94 % of the samples hit full scale.
4. **The samples were taken from the DAC's moving pointer.** That pointer advances word by word, so left and right could swap, and frames could repeat or drop.

The original check missed these because it raised the DAX interrupts by hand, ran the segments without MAIN, and only counted samples that were not zero.

If a deck has been flashed with such a file, start it in update mode and [flash stock firmware](guide.md#going-back-to-stock).
