#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Patch the Pioneer CDJ-850 v1.13 DSP56371 program (seg2 + seg4) to enable the
built-in DAX S/PDIF (IEC 60958) transmitter on pin 69 (ADO_PD1), clocked by
pin 70 (ACI_PD0) <- pin 73 (HCKT_PC5, 11.2896 MHz).

Every edit is made in place: no segment grows or moves, so the image keeps its
size. Do not append data to the image instead. MAIN zeroes 0x0C1E27E0..0x0DDEFA20
at start-up, which includes the end of the unpacked image, before it uploads the
DSP program.

No proprietary firmware is stored in this script; it operates on a user-supplied
`main_unpacked.bin` produced by cdj-850-emulator's
`scripts/firmware/prepare_firmware.sh --model cdj850`.

Usage:
  # Patch a full CDJ-850 v1.13 main_unpacked.bin:
  python3 scripts/patch_cdj850_dsp.py --main <main_unpacked.bin> <out_main.bin>

  # Patch extracted segment files (for standalone DSP core testing):
  python3 scripts/patch_cdj850_dsp.py --segments <indir> <outdir>
"""
import argparse
import os
import struct
import sys

# CDJ-850 v1.13 SDRAM base and DSP boot descriptor table (from cdj-850-emulator)
SDRAM_BASE = 0x0C000000
DESC_TABLE_VA = 0x0C1C1AE8  # 4 x {u32 be ptr, 4 bytes: expected DSPDREQ level}

# Stock segment locations and word counts for CDJ-850 v1.13
STOCK = {
    2: (0x0C155B49, 82),
    4: (0x0C1566CB, 3824),
}

# DSP56371 DAX / Port D peripheral registers
#   XCTR  X:$FFFFD0  control: XSB, XCS1:0, XBIE, XUIE, XDIE (bits 5..0)
#   XNADR X:$FFFFD1  non-audio data: channel status is bit 12 (A) and bit 15 (B)
#   XADRA X:$FFFFD2  left sample, 24-bit MSB-aligned
#   XADRB X:$FFFFD3  right sample, 24-bit MSB-aligned
#   PRRD  X:$FFFFD6, PCRD X:$FFFFD7  Port D pin direction / function
#   IPRP  X:$FFFFFE  peripheral interrupt priority: ESAI bits 1:0, DAX bits 7:6

# The DAX handler goes into the zero-filled part of seg4's vector table
# (P:$0080..$00FD). cdj-850-mods' `dsp_probe` starts at P:$0080, so stay clear.
ISR_BASE = 0x00E0
ISR_BLOCK = ISR_BASE        # DAX block transferred (P:$2A)
ISR_DATA = ISR_BASE + 3     # DAX audio data empty (P:$2E)

# seg3 (identical on the CDJ-400) already sets up what the handler needs, and
# nothing else in the CDJ-850 program reads or writes the first two:
#   Y:$13  DAX read pointer into the 64-word output ring at Y:$0E80, starting
#          4 words (2 frames) behind the DAC pointer in X:$00
#   Y:$1F  channel status shift register
#   Y:$14  first 24 channel status bits, sent MSB first; kept up to date by the
#          stock program from the command word MAIN sends
DAX_ISR = [
    0x5C5E00,                    # block: move  a1,y:(r6)+
    0x5C9400,                    #        move  y:$14,a1      ; restart channel status
    0x0C0000 | (ISR_BASE + 5),   #        jmp   send
    0x5C5E00,                    # data:  move  a1,y:(r6)+
    0x5C9F00,                    #        move  y:$1f,a1      ; continue channel status
    0x695E00,                    # send:  move  r1,y:(r6)+
    0x055E61,                    #        movec m1,y:(r6)+
    0x053FA1,                    #        movec #$3f,m1       ; 64-word circular buffer
    0x699300,                    #        move  y:$13,r1
    0x200033,                    #        lsl   a             ; next status bit -> carry
    0x5C1F00,                    #        move  a1,y:$1f
    0x2C0000,                    #        move  #$00,a1
    0x0E0000 | (ISR_BASE + 15),  #        jcc   write
    0x54F400, 0x009000,          #        move  #$009000,a1   ; C = 1 on both channels
    0x08CC11,                    # write: movep a1,x:XNADR
    0x08D9D2,                    #        movep y:(r1)+,x:XADRA
    0x08D9D3,                    #        movep y:(r1)+,x:XADRB
    0x691300,                    #        move  r1,y:$13
    0x05FE61,                    #        movec y:-(r6),m1
    0x69FE00,                    #        move  y:-(r6),r1
    0x5CFE00,                    #        move  y:-(r6),a1
    0x000004,                    #        rti
]

# segment -> [(P address, stock words, new words, what)]
EDITS = {
    2: [
        # r0 holds $000003 here (loaded at P:$0028); stock writes x0 = 0.
        (0x28, [0x300300], [0x300300], "r0 = $000003 (checked only)"),
        (0x2F, [0x08C417], [0x08D017], "PCRD = $000003 (pins 69/70 to the DAX)"),
        (0x30, [0x08C416], [0x08D016], "PRRD = $000003"),
        (0x4C, [0x08CF11], [0x08CF11], "XNADR = 0 (checked only)"),
        # Stock clears XADRA twice here. The CDJ-400 has XCTR = $2D nearby.
        (0x4D, [0x08C412, 0x08CE12], [0x08F490, 0x00002D],
         "XCTR = $00002D (clock ACI at 256 fs, block + data interrupts on)"),
    ],
    4: [
        (0x2A, [0x0D00FF, 0x000000], [0x0BF080, ISR_BLOCK], "DAX block vector"),
        (0x2E, [0x0D00FF, 0x000000], [0x0BF080, ISR_DATA], "DAX data vector"),
        (ISR_BASE, [0] * len(DAX_ISR), DAX_ISR, "DAX handler"),
        # Without this the DAX interrupts stay disabled.
        (0x0EBE, [0x08F4BE, 0x000003], [0x08F4BE, 0x000043],
         "IPRP = $000043 (DAX interrupts on, priority level 0)"),
    ],
}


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
        out.extend(w.to_bytes(3, "big"))
    return bytes(out)


def patch_segment(seg, frame):
    """Return the patched frame of segment 2 or 4, the same length as the stock one."""
    dest, words = parse_frame(frame)
    want = STOCK[seg][1]
    if dest != 0 or len(words) != want:
        raise ValueError(
            f"unexpected seg{seg}: dest=P:${dest:04X} len={len(words)} "
            f"(expected dest=P:$0000 len={want})"
        )
    for addr, old, new, what in EDITS[seg]:
        have = words[addr : addr + len(old)]
        if have != old:
            raise ValueError(
                f"seg{seg} P:${addr:04X} is not stock v1.13 ({what}): "
                f"found {' '.join(f'${w:06X}' for w in have[:4])}"
            )
        words[addr : addr + len(new)] = new
    return build_frame(dest, words)


def report(seg):
    for addr, old, new, what in EDITS[seg]:
        if old != new:
            print(f"  seg{seg} P:${addr:04X}  {len(new):2d} word(s)  {what}")


def read_file(path):
    with open(path, "rb") as f:
        return f.read()


def write_file(path, data):
    with open(path, "wb") as f:
        f.write(data)


def cmd_segments(indir, outdir):
    # Patch everything before writing anything, so a bad input leaves no output.
    out = {}
    for seg in (1, 2, 3, 4):
        name = f"cdj850_seg{seg}.frame"
        raw = read_file(os.path.join(indir, name))
        out[name] = patch_segment(seg, raw) if seg in EDITS else raw
    os.makedirs(outdir, exist_ok=True)
    for name, data in out.items():
        write_file(os.path.join(outdir, name), data)
    print(f"wrote 4 segments to {outdir}")
    for seg in EDITS:
        report(seg)


def patch_main(data):
    """Return a patched copy of a v1.13 main_unpacked.bin image (same size)."""
    data = bytearray(data)
    table = DESC_TABLE_VA - SDRAM_BASE
    if len(data) < table + 32:
        raise ValueError("image too short for a CDJ-850 v1.13 main_unpacked.bin")
    for seg, (va, count) in STOCK.items():
        (ptr,) = struct.unpack_from(">I", data, table + 8 * (seg - 1))
        if ptr != va:
            raise ValueError(
                f"unexpected seg{seg} pointer 0x{ptr:08X} (expected 0x{va:08X}); "
                "is this a stock v1.13 main_unpacked.bin?"
            )
        off = va - SDRAM_BASE
        size = 6 + 3 * count
        data[off : off + size] = patch_segment(seg, bytes(data[off : off + size]))
    return bytes(data)


def cmd_main(inpath, outpath):
    out = patch_main(read_file(inpath))
    write_file(outpath, out)
    print(f"wrote {outpath} ({len(out)} bytes, same size as the input)")
    for seg in EDITS:
        report(seg)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Patch CDJ-850 v1.13 DSP56371 segments to enable DAX S/PDIF")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--segments", nargs=2, metavar=("INDIR", "OUTDIR"), help="patch extracted cdj850_segN.frame files")
    g.add_argument("--main", nargs=2, metavar=("IN_BIN", "OUT_BIN"), help="patch main_unpacked.bin in place (same size)")
    args = ap.parse_args(argv)
    try:
        if args.segments:
            cmd_segments(*args.segments)
        else:
            cmd_main(*args.main)
    except (OSError, ValueError) as e:
        print(f"patch_cdj850_dsp: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
