# -*- coding: utf-8 -*-
"""How fast Sexton-T runs on a CPU (2026-12-15: GPU priority is low, so the exploration needs to know whether
CPU nodes can train size S, and the localizer GUI needs to know whether a PC can read a recording live).

    python -I tools/bench_cpu.py [--threads N] [--sizes S,L] [--train-batch 48] [--rows 96]

Synthetic inputs with the real shapes (the compute does not depend on the values): a training step (forward,
backward, AdamW) at the training batch, in float32 and in bfloat16 autocast, and inference on one 64-row
window (an H3 probe). Prints seconds per step / per window.
"""
import argparse
import os
import platform
import sys
import time

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg  # noqa: E402
from sexton.model import SextonT  # noqa: E402
from sexton.train import SIZES  # noqa: E402

N_FEAT = 161


def batch(B, R, rng):
    return {'lfp': torch.from_numpy(rng.standard_normal((B, R, cfg.WIN_N)).astype(np.float32)),
            'fast': torch.from_numpy(np.abs(rng.standard_normal((B, R, 2, cfg.WIN_FAST_N))).astype(np.float32)),
            'feat': torch.from_numpy(rng.standard_normal((B, R, N_FEAT)).astype(np.float32)),
            'fmask': torch.ones(B, R, N_FEAT),
            'depth': torch.arange(R, dtype=torch.float32)[None].repeat(B, 1) * 20.0,
            'rowmask': torch.ones(B, R),
            'meta': torch.tensor([[1.0, 1.0, 1.0, 0.5, 3.0, 0.4]]).repeat(B, 1)}


def time_it(fn, n):
    fn()  # warm-up
    t = time.perf_counter()
    for _ in range(n):
        fn()
    return (time.perf_counter() - t) / n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--threads', type=int, default=0)
    ap.add_argument('--sizes', default='S,L')
    ap.add_argument('--train-batch', type=int, default=48)
    ap.add_argument('--rows', type=int, default=96)
    ap.add_argument('--no-train', action='store_true')
    a = ap.parse_args()
    if a.threads:
        torch.set_num_threads(a.threads)
    print('cpu:', platform.processor() or platform.machine(), '| torch', torch.__version__, '| threads',
          torch.get_num_threads(), flush=True)
    try:
        flags = open('/proc/cpuinfo').read()
        print('amx_bf16:', 'amx_bf16' in flags, '| avx512_bf16:', 'avx512_bf16' in flags,
              '| model:', [ln.split(':')[1].strip() for ln in flags.splitlines() if ln.startswith('model name')][0])
    except OSError:
        pass
    rng = np.random.default_rng(0)
    for size in a.sizes.split(','):
        m = SextonT(N_FEAT, **SIZES[size])
        npar = sum(p.numel() for p in m.parameters()) / 1e6
        m.eval()
        b1 = batch(1, 64, rng)
        with torch.no_grad():
            t32 = time_it(lambda: m(b1), 3)
            with torch.autocast('cpu', dtype=torch.bfloat16):
                t16 = time_it(lambda: m(b1), 3)
        print('%s (%.1fM): inference, one 64-row window: float32 %.3f s, bfloat16 %.3f s' % (size, npar, t32, t16),
              flush=True)
        if a.no_train or size not in ('S',):
            continue
        m.train()
        opt = torch.optim.AdamW(m.parameters(), lr=1e-4)
        bt = batch(a.train_batch, a.rows, rng)
        tgt = torch.from_numpy(rng.integers(0, 16, (a.train_batch, a.rows)))

        def step(bf16):
            with torch.autocast('cpu', dtype=torch.bfloat16, enabled=bf16):
                out = m(bt)
                loss = torch.nn.functional.cross_entropy(out['layer'].float().reshape(-1, 16), tgt.reshape(-1))
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        s32 = time_it(lambda: step(False), 2)
        s16 = time_it(lambda: step(True), 2)
        print('%s: training step, batch %d x %d rows: float32 %.2f s, bfloat16 %.2f s (20k steps: %.1f h / %.1f h)'
              % (size, a.train_batch, a.rows, s32, s16, s32 * 20000 / 3600, s16 * 20000 / 3600), flush=True)


if __name__ == '__main__':
    main()
