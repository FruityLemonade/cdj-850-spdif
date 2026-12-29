#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Run stock and patched CDJ-850 DSP programs on cdj-850-emulator's DSP core with
# a DAX model, and compare what S/PDIF and the DAC would carry.
# usage: tests/run_dax_test.sh <cdj-850-emulator checkout> <main_unpacked.bin> <workdir>
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
emu=$(cd "${1:?emulator checkout}" && pwd); image=$(realpath "${2:?main_unpacked.bin}")
work=${3:?workdir}; mkdir -p "$work/shim"; work=$(cd "$work" && pwd)

"$emu/scripts/dsp/build_fx.sh" "$work/build" >/dev/null   # generates the QEMU stubs
cp "$here/dax_core.c" "$work/shim/dsp56300.c"
cc -std=gnu11 -O2 -w -DDSP_TEST_COMMON -DDSP_CORE_C="\"$emu/hw/cdj/common/dsp56300.c\"" \
   -I "$work/shim" -I "$work/build" -I "$emu/hw/cdj/common" \
   "$emu/scripts/dsp/fx_harness.c" -o "$work/fxdax" -lm

python3 "$here/../scripts/patch_cdj850_dsp.py" --main "$image" "$work/main_spdif.bin"
python3 "$emu/scripts/dsp/extract_segments.py" cdj850 "$image" "$work/stock" >/dev/null
python3 "$emu/scripts/dsp/extract_segments.py" cdj850 "$work/main_spdif.bin" "$work/patched" >/dev/null

run() {   # <segment dir> <tag> [env...]
    local s=$1 t=$2; shift 2
    env FX_SRC=1 CDJ850_DSP_IPS=1024 DAX_OUT="$work/$t.dax" "$@" "$work/fxdax" \
        "$s"/cdj850_seg{1,2,3,4}.frame 0000 e2 "${SECS:-3}" "$work/$t.raw" 850 2>&1 | grep '^dax:' | sed "s/^/$t: /"
}
pids=()
run "$work/stock" stock & pids+=($!)
for p in 0 1 2 3 7; do run "$work/patched" "patched$p" DAX_PHASE=$p & pids+=($!); done
for pid in "${pids[@]}"; do wait "$pid"; done   # fails if any run failed
python3 "$here/compare_dax.py" "$work/stock.raw" "$work"/patched?.raw
