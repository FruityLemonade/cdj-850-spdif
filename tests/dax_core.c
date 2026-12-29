/* SPDX-License-Identifier: GPL-2.0-or-later */
/* A DSP56371 DAX (S/PDIF transmitter) model around cdj-850-emulator's DSP core.
 * run_dax_test.sh puts this file on the include path as "dsp56300.c", so the
 * emulator's fx_harness.c picks it up and every serial slot also clocks the DAX.
 *
 * Interrupts are only delivered when the program has set the DAX up itself: pins
 * (PCRD), clock and enables (XCTR), priority (IPRP bits 7:6) and SR mask.
 *
 * Env: DAX_OUT=<file>   24-bit L, R and the XNADR word of each frame sent, as
 *                       three native int32 per frame
 *      DAX_FORCE_IRQ=1  ignore IPRP and the SR mask (to look at an ISR alone)
 *      DAX_PHASE=<n>    slots to delay the DAX frame against the DAC's (0..127) */
#include DSP_CORE_C
#include <stdio.h>

#define DX_IO(a)   (d->x_io[IO_OFF(a)])
#define DAX_EMPTY  0xFF000000u   /* outside 24 bits: register not written */

static struct {
    unsigned long frames, irqs, masked, underruns, clock;
    unsigned block;
    uint32_t last[3];
    FILE *out;
    bool init, force;
    unsigned phase;
} dax;

static void dax_summary(void)
{
    fprintf(stderr, "dax: frames=%lu irqs=%lu masked=%lu underruns=%lu\n",
            dax.frames, dax.irqs, dax.masked, dax.underruns);
    if (dax.out) fclose(dax.out);
}

static void dax_run_slot(Dsp56300 *d)
{
    dsp_run_slot(d);
    if (!dax.init) {
        const char *p = getenv("DAX_OUT"), *ph = getenv("DAX_PHASE");
        dax.init = true;
        dax.force = getenv("DAX_FORCE_IRQ") != NULL;
        dax.phase = ph ? (unsigned)atoi(ph) : 0;
        if (p) dax.out = fopen(p, "wb");
        atexit(dax_summary);
    }
    uint32_t xctr = DX_IO(0xFFFFD0);
    bool pins = (DX_IO(0xFFFFD7) & 3) == 3, aci = ((xctr >> 3) & 3) == 1;
    /* Runs once the main program has enabled the DAC's transmitter. */
    if (!pins || !aci || !(DX_IO(0xFFFFB5) & 1)) return;
    if (dax.clock++ < dax.phase || ((dax.clock - dax.phase) & 1) == 0) return;

    /* Frame start: shift the registers out, then ask for the next pair. */
    uint32_t l = DX_IO(0xFFFFD2), r = DX_IO(0xFFFFD3), na = DX_IO(0xFFFFD1);
    if (dax.frames) {
        if (l == DAX_EMPTY || r == DAX_EMPTY) dax.underruns++;
        else { dax.last[0] = l; dax.last[1] = r; dax.last[2] = na; }
    }
    if (dax.out) {
        int32_t w[3] = { sext24(dax.last[0]), sext24(dax.last[1]), (int32_t)dax.last[2] };
        fwrite(w, 4, 3, dax.out);
    }
    dax.frames++;
    DX_IO(0xFFFFD2) = DX_IO(0xFFFFD3) = DAX_EMPTY;
    bool block = dax.block == 0;
    if (++dax.block == 192) dax.block = 0;
    if (!(xctr & 5)) return;
    unsigned dal = (DX_IO(0xFFFFFE) >> 6) & 3;       /* 0 = off, n = level n-1 */
    unsigned mask = (d->sr >> 8) & 3;                /* lowest level accepted */
    /* Level 0 waits while the mask is up; give the program time to lower it. */
    for (int i = 0; !dax.force && dal && dal - 1 < mask && i < 400; i++) {
        step_one(d);
        mask = (d->sr >> 8) & 3;
    }
    for (int i = 0; d->rep_remaining && i < 70000; i++) step_one(d);
    if (!dax.force && (!dal || dal - 1 < mask)) { dax.masked++; return; }
    dax.irqs++;
    dsp_fire_irq(d, block && (xctr & 4) ? 0x2A : 0x2E);
}

/* fx_harness.c feeds both channels alike; halve the right one so that swapped
 * channels show up. A block is 90 words: 4 of header, 84 samples, 2 of tail. */
static void stereo_push_pair(bool v0, uint32_t r, bool v1, uint32_t l)
{
    static unsigned pos;
    if (pos >= 4 && pos < 88) r = (uint32_t)(uint16_t)((int16_t)(r >> 8) / 2) << 8;
    if (++pos == 90) pos = 0;
    dsp56300_esai_rx_push_pair(v0, r, v1, l);
}

#define dsp_run_slot dax_run_slot
#define dsp56300_esai_rx_push_pair stereo_push_pair
