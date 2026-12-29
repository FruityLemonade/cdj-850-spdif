# SPDX-License-Identifier: GPL-2.0-or-later
"""Patcher tests on a made-up image; no firmware needed.
run: python3 -m unittest discover tests"""
import contextlib
import io
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import patch_cdj850_dsp as p  # noqa: E402


def fake_segment(seg):
    """Filler of the stock length, with the stock words only where the patch looks."""
    words = [0x123456] * p.STOCK[seg][1]
    for addr, old, _, _ in p.EDITS[seg]:
        words[addr : addr + len(old)] = old
    return p.build_frame(0, words)


def fake_image():
    data = bytearray(b"\xA5" * (p.DESC_TABLE_VA - p.SDRAM_BASE + 64))
    for seg, (va, _) in p.STOCK.items():
        struct.pack_into(">I", data, p.DESC_TABLE_VA - p.SDRAM_BASE + 8 * (seg - 1), va)
        frame = fake_segment(seg)
        data[va - p.SDRAM_BASE : va - p.SDRAM_BASE + len(frame)] = frame
    return bytes(data)


class PatchTest(unittest.TestCase):
    def test_only_the_listed_words_change(self):
        stock = fake_image()
        out = p.patch_main(stock)
        self.assertEqual(len(out), len(stock))
        allowed = set()
        for seg, edits in p.EDITS.items():
            base = p.STOCK[seg][0] - p.SDRAM_BASE + 6
            for addr, old, new, _ in edits:
                self.assertEqual(len(old), len(new))
                got = out[base + 3 * addr : base + 3 * (addr + len(new))]
                self.assertEqual(got, b"".join(w.to_bytes(3, "big") for w in new))
                allowed.update(range(base + 3 * addr, base + 3 * (addr + len(new))))
        changed = {i for i, (a, b) in enumerate(zip(stock, out)) if a != b}
        self.assertTrue(changed)
        self.assertLessEqual(changed, allowed)

    def test_dax_interrupts_are_enabled(self):
        # The bug of the first version: vectors and handler, but IPRP left at 3.
        _, words = p.parse_frame(p.patch_segment(4, fake_segment(4)))
        self.assertEqual(words[0x0EBF] >> 6 & 3, 1)
        self.assertEqual(words[0x0EBF] & 3, 3)
        for vec, target in ((0x2A, p.ISR_BLOCK), (0x2E, p.ISR_DATA)):
            self.assertEqual(words[vec : vec + 2], [0x0BF080, target])
            self.assertEqual(words[target], 0x5C5E00)

    def test_handler_fits_the_free_vectors(self):
        self.assertGreaterEqual(p.ISR_BASE, 0x80)
        self.assertLessEqual(p.ISR_BASE + len(p.DAX_ISR), 0xFE)
        # jmp and jcc land on "move r1,y:(r6)+" and "movep a1,x:XNADR"
        self.assertEqual(p.DAX_ISR[(p.DAX_ISR[2] & 0xFFF) - p.ISR_BASE], 0x695E00)
        self.assertEqual(p.DAX_ISR[(p.DAX_ISR[12] & 0xFFF) - p.ISR_BASE], 0x08CC11)

    def test_refuses_anything_but_stock(self):
        stock = fake_image()
        with self.assertRaises(ValueError):
            p.patch_main(p.patch_main(stock))     # already patched
        with self.assertRaises(ValueError):
            p.patch_main(stock[:1000])
        moved = bytearray(stock)
        moved[p.DESC_TABLE_VA - p.SDRAM_BASE + 8] ^= 1
        with self.assertRaises(ValueError):
            p.patch_main(moved)

    def test_a_refused_input_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = os.path.join(d, "in.bin"), os.path.join(d, "out.bin")
            p.write_file(src, b"not firmware")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(p.main(["--main", src, dst]), 1)
            self.assertFalse(os.path.exists(dst))


if __name__ == "__main__":
    unittest.main()
