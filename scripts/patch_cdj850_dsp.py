#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Patch the Pioneer CDJ-850 v1.13 DSP56371 segments (seg2 + seg4) to enable
the built-in DAX S/PDIF (IEC 60958) transmitter on pin 69 (ADO_PD1), clocked
by pin 70 (ACI_PD0) <- pin 73 (HCKT_PC5, 11.2896 MHz).

No proprietary firmware bytes are stored in this script; it operates on a
user-supplied `main_unpacked.bin` produced by cdj-850-emulator's
`scripts/firmware/prepare_firmware.sh --model cdj850`.

Usage:
  # Patch extracted segment files (for standalone DSP core testing):
  python3 scripts/patch_cdj850_dsp.py --segments <indir> <outdir>

  # Patch a full CDJ-850 v1.13 main_unpacked.bin (relocates seg2 & seg4 past
  # the end of the image and updates the DSP boot descriptor table):
  python3 scripts/patch_cdj850_dsp.py --main <main_unpacked.bin> <out_main.bin>
"""
import argparse
import os
import struct
import sys

# CDJ-850 v1.13 SDRAM base and DSP boot descriptor table (from cdj-850-emulator)
SDRAM_BASE = 0x0C000000
DESC_TABLE_VA = 0x0C1C1AE8  # 4 x {u32 be ptr, u32 be expected_dreq}

# Expected stock segment locations & word counts for CDJ-850 v1.13
STOCK_SEG2_VA = 0x0C155B49
STOCK_SEG2_WORDS = 82
STOCK_SEG4_VA = 0x0C1566CB
STOCK_SEG4_WORDS = 3824

# DSP56371 DAX / Port D peripheral addresses
# XCTR  = X:$FFFFD0 = 0x00002D (XSB=1, XCS=01 [ACI], XBIE=1, XUIE=0, XDIE=1)
# XNADR = X:$FFFFD1 = 0x000000 (V=0 valid audio, U=0, C=0 consumer LPCM)
# XADRA = X:$FFFFD2 (24-bit MSB-aligned left sample)
# XADRB = X:$FFFFD3 (24-bit MSB-aligned right sample)
# PRRD  = X:$FFFFD6 = 0x000003
# PCRD  = X:$FFFFD7 = 0x000003 (mux pin 69 ADO_PD1 & pin 70 ACI_PD0 to DAX)

DAX_ISR_WORDS = [
    0x5A5E00,  # move  A2, -(R6)
    0x5C5E00,  # move  A1, -(R6)
    0x585E00,  # move  A0, -(R6)
    0x685E00,  # move  R0, -(R6)
    0x055E60,  # movec M0, -(R6)
    0x053FA0,  # movec #$3F, M0          ; 64-word circular Y: DAC output buffer
    0x608000,  # move  X:$0000, R0       ; read current ESAI0 TX ring pointer
    0x08F491,  # movep #$000000, X:XNADR ; valid consumer 44.1 kHz stereo LPCM
    0x000000,  #
    0x5ED000,  # move  Y:(R0)-, A        ; step R0 back to R (most recent slot)
    0x5ED000,  # move  Y:(R0)-, A        ; step R0 back to L (pair start)
    0x5ED800,  # move  Y:(R0)+, A        ; read L sample into A
    0x0C1D10,  # shift L left 8 bits (16-bit -> 24-bit MSB-aligned)
    0x08CE12,  # movep A, X:XADRA        ; emit left channel to DAX
    0x5ED800,  # move  Y:(R0)+, A        ; read R sample into A
    0x0C1D10,  # shift R left 8 bits (16-bit -> 24-bit MSB-aligned)
    0x08CE13,  # movep A, X:XADRB        ; emit right channel to DAX
    0x05FE60,  # movec (R6)+, M0
    0x68FE00,  # move  (R6)+, R0
    0x58FE00,  # move  (R6)+, A0
    0x5CFE00,  # move  (R6)+, A1
    0x5AFE00,  # move  (R6)+, A2
    0x000004,  # rti
]


def parse_frame(data):
    if len(data) < 6:
        raise ValueError("segment frame too short")
    count = int.from_bytes(data[0:3], "big")
    dest = int.from_bytes(data[3:6], "big")
    end = 6 + 3 * count
    if len(data) < end:
        raise ValueError(f"truncated frame: need {end} bytes, have {len(data)}")
    words = [int.from_bytes(data[6 + 3 * i : 9 + 3 * i], "big") for i in range(count)]
    return dest, words


def build_frame(dest, words):
    out = bytearray()
    out.extend(len(words).to_bytes(3, "big"))
    out.extend(dest.to_bytes(3, "big"))
    for w in words:
        out.extend((w & 0xFFFFFF).to_bytes(3, "big"))
    return bytes(out)


def patch_seg2(dest, words):
    if dest != 0 or len(words) != STOCK_SEG2_WORDS:
        raise ValueError(
            f"unexpected seg2: dest=P:${dest:04X} len={len(words)} "
            f"(expected dest=P:$0000 len={STOCK_SEG2_WORDS})"
        )
    w = list(words)
    # At P:$0028, R0 is already loaded with $000003.
    if w[0x28] != 0x300300:
        raise ValueError(f"seg2 P:$0028 unexpected opcode ${w[0x28]:06X}")
    if w[0x2F] != 0x08C417 or w[0x30] != 0x08C416:
        raise ValueError(
            f"seg2 P:$002F/0030 unexpected opcodes ${w[0x2F]:06X}/${w[0x30]:06X}"
        )
    # Switch PCRD ($FFFFD7) and PRRD ($FFFFD6) source from X0 (0) to R0 (3).
    w[0x2F] = 0x08D017  # movep R0, X:PCRD  ($000003 -> enable ADO_PD1 & ACI_PD0)
    w[0x30] = 0x08D016  # movep R0, X:PRRD  ($000003)

    # Insert MOVEP #$00002D, X:XCTR right before P:$004C (XNADR/XADRA clear).
    if w[0x4C] != 0x08CF11:
        raise ValueError(f"seg2 P:$004C unexpected opcode ${w[0x4C]:06X}")
    w[0x4C:0x4C] = [0x08F490, 0x00002D]
    return build_frame(dest, w)


def patch_seg4(dest, words):
    if dest != 0 or len(words) != STOCK_SEG4_WORDS:
        raise ValueError(
            f"unexpected seg4: dest=P:${dest:04X} len={len(words)} "
            f"(expected dest=P:$0000 len={STOCK_SEG4_WORDS})"
        )
    w = list(words)
    # Verify both DAX interrupt vector slots are unused stock stubs.
    for vec in (0x2A, 0x2E):
        if (w[vec], w[vec + 1]) != (0x0D00FF, 0x000000):
            raise ValueError(
                f"seg4 vector P:${vec:02X} not unused: "
                f"(${w[vec]:06X}, ${w[vec + 1]:06X})"
            )
    isr_pc = len(w)
    w.extend(DAX_ISR_WORDS)
    # Point both P:$2A (XADE empty) and P:$2E (XBLK block) to our DAX ISR.
    w[0x2A] = 0x0BF080  # jsr long
    w[0x2B] = isr_pc
    w[0x2E] = 0x0BF080  # jsr long
    w[0x2F] = isr_pc
    return build_frame(dest, w)


def cmd_segments(indir, outdir):
    os.makedirs(outdir, exist_ok=True)
    for i in (1, 2, 3, 4):
        raw = open(os.path.join(indir, f"cdj850_seg{i}.frame"), "rb").read()
        if i == 2:
            dest, words = parse_frame(raw)
            out = patch_seg2(dest, words)
            print(f"seg2: {len(words)} -> {len(words) + 2} words (PCRD/PRRD=3, XCTR=$2D)")
        elif i == 4:
            dest, words = parse_frame(raw)
            out = patch_seg4(dest, words)
            print(f"seg4: {len(words)} -> {len(words) + len(DAX_ISR_WORDS)} words (DAX ISR @ P:${len(words):04X})")
        else:
            out = raw
        open(os.path.join(outdir, f"cdj850_seg{i}.frame"), "wb").write(out)


def cmd_main(inpath, outpath):
    data = bytearray(open(inpath, "rb").read())
    desc_off = DESC_TABLE_VA - SDRAM_BASE

    ptr2, dreq2 = struct.unpack_from(">II", data, desc_off + 8)
    ptr4, dreq4 = struct.unpack_from(">II", data, desc_off + 24)
    if ptr2 != STOCK_SEG2_VA or ptr4 != STOCK_SEG4_VA:
        raise ValueError(
            f"unexpected DSP descriptor pointers: seg2=0x{ptr2:08X} seg4=0x{ptr4:08X}"
        )

    dest2, words2 = parse_frame(data[ptr2 - SDRAM_BASE :])
    dest4, words4 = parse_frame(data[ptr4 - SDRAM_BASE :])
    new_seg2 = patch_seg2(dest2, words2)
    new_seg4 = patch_seg4(dest4, words4)

    # Append relocated segments past the end of main_unpacked.bin (4-byte aligned).
    while len(data) % 4 != 0:
        data.append(0)
    new_seg2_va = SDRAM_BASE + len(data)
    data.extend(new_seg2)
    while len(data) % 4 != 0:
        data.append(0)
    new_seg4_va = SDRAM_BASE + len(data)
    data.extend(new_seg4)

    # Update descriptor pointers (keep expected DSPDREQ levels intact).
    struct.pack_into(">II", data, desc_off + 8, new_seg2_va, dreq2)
    struct.pack_into(">II", data, desc_off + 24, new_seg4_va, dreq4)

    open(outpath, "wb").write(data)
    print(f"wrote {outpath} ({len(data)} bytes)")
    print(f"  seg2 relocated: 0x{ptr2:08X} -> 0x{new_seg2_va:08X} ({len(new_seg2)} bytes)")
    print(f"  seg4 relocated: 0x{ptr4:08X} -> 0x{new_seg4_va:08X} ({len(new_seg4)} bytes)")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Patch CDJ-850 v1.13 DSP56371 segments to enable DAX S/PDIF")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--segments", nargs=2, metavar=("INDIR", "OUTDIR"), help="Patch extracted cdj850_segN.frame files")
    g.add_argument("--main", nargs=2, metavar=("IN_BIN", "OUT_BIN"), help="Patch main_unpacked.bin and relocate seg2/seg4")
    args = ap.parse_args(argv)
    if args.segments:
        cmd_segments(*args.segments)
    else:
        cmd_main(*args.main)
    return 0


if __name__ == "__main__":
    sys.exit(main())
