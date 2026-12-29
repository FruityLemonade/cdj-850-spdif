#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Check run_dax_test.sh output: the DAC stream must match stock bit for bit, and
the S/PDIF stream must carry the same samples, in the same channels, at a fixed
delay. usage: compare_dax.py <stock.raw> <patched.raw>... (with a .dax beside each)"""
import array
import sys


def load(path, kind):
    a = array.array(kind)
    with open(path, "rb") as f:
        a.frombytes(f.read())
    return a


def frames(a, n):
    return list(zip(*(a[i::n] for i in range(n))))


def main(stock, *patched):
    ok = True
    ref = load(stock, "h")
    for path in patched:
        dac_raw = load(path, "h")
        dac = frames(dac_raw, 2)
        dax = frames(load(path[:-4] + ".dax", "i"), 3)
        spdif = [(l >> 8, r >> 8) for l, r, _ in dax]
        # Fixed lag: skip the start-up, then compare everything that overlaps.
        start, span = 4000, 2000
        lag = next((k for k in range(-40, 400)
                    if spdif[start + k:start + k + span] == dac[start:start + span]), None)
        n = min(len(dac), len(spdif) - (lag or 0)) - start
        bad = None if lag is None else sum(
            spdif[i + lag] != dac[i] for i in range(start, start + n))
        # Channel status: bit 12 (A) and bit 15 (B) of XNADR, 192 frames per block.
        # The second-last whole block is well past start-up. The register pair for
        # block frame 0 goes out one frame after its interrupt.
        b = (len(dax) // 192 - 2) * 192 + 1
        cs = "".join(str(na >> 12 & 1) for *_, na in dax[b:b + 192])
        both = all((na >> 12 & 1) == (na >> 15 & 1) for *_, na in dax)
        same = dac_raw == ref
        stereo = sum(l != r for l, r in dac) > len(dac) // 2   # or a channel swap would not show
        good = same and stereo and bad == 0 and both and "1" not in cs[32:]
        ok &= good
        peak = max(abs(x) for f in dac for x in f)
        print(f"{path.rsplit('/', 1)[-1]}: DAC {'identical to stock' if same else 'DIFFERS from stock'}"
              f" (peak {peak}), S/PDIF lag {lag} frames, {bad} mismatches in {n} frames,"
              f" channel status {cs[:32]} -> {'OK' if good else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
