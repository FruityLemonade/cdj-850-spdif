# DSP Firmware: CDJ-850 v1.13 vs. CDJ-400 v1.33

Analysis performed by unpacking the official public firmware updates with `cdj-850-emulator`'s `scripts/firmware/prepare_firmware.sh`, extracting the four DSP56371 SHI bootstrap segments with `scripts/dsp/extract_segments.py`, scanning all segments statically for `MOVEP` accesses to `$FFFFD0–$FFFFD7`, and tracing writes dynamically for 1 second (44,100 frames) on the emulator's standalone DSP56300 core (`scripts/dsp/fx_harness.c`).

## DSP56371 DAX & Port D register map (`DSP56371UM.pdf`)

| Address | Register | Purpose |
| --- | --- | --- |
| `X:$FFFFD0` | `XCTR` | DAX Control Register — bits 5:0 = `[XSB, XCS1, XCS0, XBIE, XUIE, XDIE]` |
| `X:$FFFFD1` | `XNADR` | DAX Non-Audio Data Register (V, U, C bits for channels A and B) |
| `X:$FFFFD2` | `XADRA` | DAX Audio Data Register A (24-bit left sample) |
| `X:$FFFFD3` | `XADRB` | DAX Audio Data Register B (24-bit right sample) |
| `X:$FFFFD4` | `XSTR` | DAX Status Register (`XBLK`, `XAUR`, `XADE`) |
| `X:$FFFFD5` | `PDRD` | Port D Data Register (`PD0` = `ACI`, `PD1` = `ADO`) |
| `X:$FFFFD6` | `PRRD` | Port D Direction Register |
| `X:$FFFFD7` | `PCRD` | Port D Control Register (`PC1=1, PC0=1` muxes pins 69/70 to DAX) |

## Segment comparison

| Segment | CDJ-850 v1.13 | CDJ-400 v1.33 | Notes |
| --- | --- | --- | --- |
| `seg1` | `0x0C155B28` (9 words) | `0x3108DC88` (9 words) | No DAX accesses |
| `seg2` | `0x0C155B49` (82 words) | `0x3108DCAC` (88 words) | Boot hardware init — **6 words shorter on CDJ-850** |
| `seg3` | `0x0C155C45` (896 words) | `0x3108DDBC` (896 words) | Byte-identical tables; no DAX accesses |
| `seg4` | `0x0C1566CB` (3824 words) | `0x3108E844` (3713 words) | Main runtime & ISRs |

## Dynamic trace results (boot + 44,100 frames)

### CDJ-850 v1.13 (stock) — **DAX disabled**

```text
[DAX WR] PC=$002F  X:$FFFFD7 (PCRD ) <= $000000  (count=1)
[DAX WR] PC=$0030  X:$FFFFD6 (PRRD ) <= $000000  (count=1)
[DAX WR] PC=$004C  X:$FFFFD1 (XNADR) <= $000000  (count=1)
[DAX WR] PC=$004D  X:$FFFFD2 (XADRA) <= $000000  (count=1)
[DAX WR] PC=$004E  X:$FFFFD2 (XADRA) <= $000000  (count=2)

=== DAX/PORT-D WRITE SUMMARY ===
  XCTR  ($FFFFD0)   : 0 writes
  XNADR ($FFFFD1)   : 1 writes
  XADRA ($FFFFD2)   : 2 writes
  XADRB ($FFFFD3)   : 0 writes
  XSTR  ($FFFFD4)   : 0 writes
  PDRD  ($FFFFD5)   : 0 writes
  PRRD  ($FFFFD6)   : 1 writes
  PCRD  ($FFFFD7)   : 1 writes
```

`seg1`, `seg3`, and `seg4` contain **zero `MOVEP` instructions** targeting `$FFFFD0–$FFFFD7`.

### CDJ-400 v1.33 (stock) — **DAX enabled**

```text
[DAX WR] PC=$002F  X:$FFFFD7 (PCRD ) <= $000003  (count=1)
[DAX WR] PC=$0030  X:$FFFFD6 (PRRD ) <= $000003  (count=1)
[DAX WR] PC=$004C  X:$FFFFD0 (XCTR ) <= $00002D  (count=1)
[DAX WR] PC=$0052  X:$FFFFD1 (XNADR) <= $000000  (count=1)
[DAX WR] PC=$0053  X:$FFFFD2 (XADRA) <= $000000  (count=1)
[DAX WR] PC=$0054  X:$FFFFD2 (XADRA) <= $000000  (count=2)
```

*(Note: `XADRA`/`XADRB` were not written during the standalone `fx_harness` run because the emulator's DSP56300 core does not yet model the DAX `XADE` / `XBLK` interrupt timer.)*

## Exact `seg2` differences

| CDJ-400 `seg2` | CDJ-850 `seg2` | Meaning |
| --- | --- | --- |
| `P:$002F: $08D017` (`PCRD <= $000003`) | `P:$002F: $08C417` (`PCRD <= $000000`) | Enable `ACI_PD0` (pin 70) & `ADO_PD1` (pin 69) as DAX |
| `P:$0030: $08D016` (`PRRD <= $000003`) | `P:$0030: $08C416` (`PRRD <= $000000`) | Port D direction = `$000003` |
| `P:$0050–51: $08F490 $00002D` (`XCTR <= $00002D`) | *(omitted)* | Enable DAX (`XSB=1, XCS=01 [ACI], XBIE=1, XUIE=0, XDIE=1`) |
| `P:$0052: $08CF11` (`XNADR <= $000000`) | `P:$004C: $08CF11` (`XNADR <= $000000`) | Clear non-audio/channel status |
| `P:$0053–54: $08C412`, `$08CE12` (`XADRA <= 0`) | `P:$004D–4E: $08C412`, `$08CE12` (`XADRA <= 0`) | Clear `XADRA` |

`XCTR = $00002D` (`0b101101`):
- `XSB = 1` (bit 5): start audio block
- `XCS1:XCS0 = 01` (bits 4:3): external clock input `ACI` (pin 70)
- `XBIE = 1` (bit 2): block interrupt enable (`P:$2E`)
- `XUIE = 0` (bit 1): underrun interrupt disabled
- `XDIE = 1` (bit 0): data-register empty interrupt enable (`P:$2A`)

## Exact `seg4` differences

| Interrupt Vector | CDJ-400 `seg4` | CDJ-850 `seg4` |
| --- | --- | --- |
| `P:$2A` (DAX `XADE` empty) | `0BF080 0003EE` (`JSR P:$03EE`) | `0D00FF 000000` (unused) |
| `P:$2E` (DAX block) | `0BF080 0003F4` (`JSR P:$03F4`) | `0D00FF 000000` (unused) |

The CDJ-400's DAX ISR (`P:$03EE..$0414`) writes:
- `XNADR` (`X:$FFFFD1`) at `P:$0403–0404` (`$547000 $FFFFD1`)
- `XADRA` (`X:$FFFFD2`) at `P:$040A` (`$08CE12`, `MOVEP A, X:XADRA`)
- `XADRB` (`X:$FFFFD3`) at `P:$040E` (`$08CE13`, `MOVEP A, X:XADRB`)
- Restores saved registers and returns with `RTI` (`$000004`) at `P:$0414`.

## Implemented patch & verification (`scripts/patch_cdj850_dsp.py`)

Both CDJ-400 and CDJ-850 store the ESAI0 TX circular output ring-buffer pointer `R0` at `X:$0000` (`M0 = $3F`, 64-word `Y:` ring buffer feeding `X:$FFFFA0`). The patch script therefore needs **zero extra RAM** and leaves the stock ESAI0 TX ISR (`P:$043E..$0454`) untouched:

1. **`seg2`** (`82 -> 84` words, relocated to end of `main_unpacked.bin` via descriptor table `0x0C1C1AE8`):
   - At `P:$0028`, `R0` already holds `$000003`. Changing `P:$002F` (`$08C417 -> $08D017`) and `P:$0030` (`$08C416 -> $08D016`) writes `$000003` to `PCRD` (`X:$FFFFD7`) and `PRRD` (`X:$FFFFD6`).
   - Inserts `MOVEP #$00002D, X:$FFFFD0` (`$08F490 $00002D`) before `P:$004C` (`XNADR`/`XADRA` clear).
2. **`seg4`** (`3824 -> 3847` words, relocated to end of `main_unpacked.bin`):
   - Appends a 23-word DAX ISR at `P:$0EF0` that saves `A2/A1/A0/R0/M0`, writes `XNADR <= $000000` (valid consumer 44.1 kHz stereo LPCM), reads `(L, R) = (Y:(R0-2), Y:(R0-1))` using `M0 = $3F`, shifts each left 8 bits (16-bit → 24-bit MSB-aligned), writes `XADRA` (`X:$FFFFD2`) and `XADRB` (`X:$FFFFD3`), restores registers, and returns with `RTI`.
   - Points unused vectors `P:$2A` (`XADE`) and `P:$2E` (`XBLK`) to `JSR P:$0EF0` (`$0BF080 $000EF0`).

### Verification (1 second / 44,100 frames with simulated DAX `XBLK`/`XADE` IRQs)

```text
[DAX WR] PC=$002F  X:$FFFFD7 (PCRD ) <= $000003  (count=1)
[DAX WR] PC=$0030  X:$FFFFD6 (PRRD ) <= $000003  (count=1)
[DAX WR] PC=$004A  X:$FFFFD0 (XCTR ) <= $00002D  (count=1)
=== DAX/PORT-D SUMMARY (dax_irqs=46099) ===
  XCTR ($FFFFD0)    : 1 writes
  XNADR ($FFFFD1)   : 46100 writes
  XADRA ($FFFFD2)   : 46101 writes
  XADRB ($FFFFD3)   : 46099 writes
  nonzero XADRA=43994  nonzero XADRB=43994
```

- Analog ESAI0 TX output (`out850_stock.raw` vs. `out850_patched.raw`): **bit-for-bit identical** (`sha256: 2022414ac2e3c7f8ad58fe8b89bd329cfe353e15536958b2755fd1daaa6e154d`).
- Remaining step for hardware: verify `IC301` pins 69 & 70 on the CDJ-850 PCB, build the 7-part output buffer from [hardware.md](hardware.md), repack `C850MAIN.UPD` with `cdj-850-emulator/scripts/firmware/c850_repack.py`, and test on physical hardware.
