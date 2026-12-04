"""Time-frequency power around every dentate spike (the power analysis, PTEN menu style). Run on the VACC: it reads the
before / after reads (1.3 GB) and the round's dataset; writes one file of about 40 MB.

For every Halo-set event and every random moment of the same recording (the before / after read: LFP, +-500 ms, 1 kHz, 64
contacts, 60 Hz notched), the CSD (second spatial difference, the good contacts of the dataset), then Morlet wavelet power at
32 frequencies from 4 to 250 Hz (log spaced; 3 cycles at 4 Hz rising to 7 at 250 Hz; the read mirrored 500 ms at each end
so the low frequencies see no hard edge), averaged in 10 ms bins from -300 to +300 ms.

Kept per recording:
  <lab>|ev      events x F x T   log2(the event's whole-shank power / the random moments' mean whole-shank power); whole-shank
                                 power = the mean over the good contacts (power first, then the log)
  <lab>|rd_sd   F x T            the spread (SD) of the same map over single random moments (the null's spread)
  <lab>|u       bins x F x T     mean over events of log2(event power / random mean power), contacts in each depth bin u
                                 (0 = upper blade's main sink, 1 = lower's; bins of 0.5 from -2 to 3, as the battery)
  <lab>|ubins   bins x 2         the bins' edges (only bins with a contact)
  <lab>|t       events           the event times (s), to match other tables
  <lab>|types   events           DS1 = 1, DS2 = 2, DS3 = 3 under the recording's winning classifier (0 = none)
  freqs, tb                      the frequencies (Hz) and the bin centers (ms)

  KBAT=<battery> python ev_tf.py <around read folder> <out.npz> [set: v6]
"""
import os
import sys
import time

import numpy as np
from scipy import fft as sfft

sys.path.insert(0, os.environ.get("KBAT", "/gpfs2/scratch/sakhava1/kcnt1_n10/iedv/battery"))
import dsdata  # noqa: E402

src, out = sys.argv[1], sys.argv[2]
es = sys.argv[3] if len(sys.argv) > 3 else "v6"
FS = 1000.0
FREQS = np.geomspace(4.0, 250.0, 32)
NCYC = 3.0 + 4.0 * np.log(FREQS / 4.0) / np.log(250.0 / 4.0)
PAD = 500
N = 1001 + 2 * PAD
NFFT = sfft.next_fast_len(N)
T_MS = np.arange(N) - PAD - 500.0                         # ms of each padded sample
TB = np.arange(-300, 301, 10).astype(float)               # bin centers
I0 = int(np.where(T_MS == -305)[0][0])                    # the bins: -305 to -295 ms, ..., 295 to 305 ms
U_BINS = [(lo, lo + 0.5) for lo in np.arange(-2.0, 3.0, 0.5)]
fr = sfft.fftfreq(NFFT, 1.0 / FS)
WAV = []
for f, nc in zip(FREQS, NCYC):                            # analytic Morlet in the frequency domain, peak gain 1
    sf = f / nc
    WAV.append(np.where(fr > 0, np.exp(-0.5 * ((fr - f) / sf) ** 2), 0.0) * 2.0)
WAV = np.array(WAV)                                       # F x NFFT


def load(r):
    p = os.path.join(src, r.lab + ".npz")
    if not os.path.isfile(p):
        return None
    z = np.load(p)
    ok, kind, t = z["done"], z["kind"], z["t"]
    ev_t = t[kind == 0]
    o = np.argsort(ev_t)
    j = np.clip(np.searchsorted(ev_t[o], r.times_s), 0, ev_t.size - 1)
    idx = o[j]
    good = np.abs(ev_t[idx] - r.times_s) < 0.002
    Lf = z["lfp"].astype(np.float32)
    evL, rdL = Lf[kind == 0][idx], Lf[(kind == 1) & ok]
    evok = ok[kind == 0][idx] & good
    return evL, rdL, evok


def tf_power(L, rows, chunk=24):
    """L: n x 64 x 1001 LFP -> n x rows x F x T power (CSD at the given rows)."""
    out = np.empty((L.shape[0], rows.size, FREQS.size, TB.size), np.float32)
    for a in range(0, L.shape[0], chunk):
        X = L[a:a + chunk].astype(np.float64)
        C = -(X[:, rows - 1] - 2.0 * X[:, rows] + X[:, rows + 1])          # CSD at the rows (1 to 62)
        C = C - C.mean(axis=2, keepdims=True)
        C = np.pad(C, ((0, 0), (0, 0), (PAD, PAD)), mode="reflect")
        Fc = sfft.fft(C, n=NFFT, axis=2, workers=2)
        for k in range(FREQS.size):
            P = np.abs(sfft.ifft(Fc * WAV[k][None, None], axis=2, workers=2)[:, :, I0:I0 + 10 * TB.size]) ** 2
            out[a:a + chunk, :, k, :] = P.reshape(P.shape[0], P.shape[1], TB.size, 10).mean(axis=3)
    return out


res = {"freqs": FREQS, "tb": TB}
t0 = time.time()
for r in dsdata.load(es):
    if not r.ok or r.landmarks is None:
        continue
    D = load(r)
    if D is None:
        print("no read", r.lab, flush=True)
        continue
    evL, rdL, evok = D
    if evok.sum() < 5 or rdL.shape[0] < 5:
        continue
    rows = np.array([x for x in r.good(np.arange(1, 63))], int)
    u = r.u(rows)
    Pe = tf_power(evL[evok], rows)                        # n x rows x F x T
    Pr = tf_power(rdL, rows)
    rmean = Pr.mean(axis=0)                               # rows x F x T
    sh_r = rmean.mean(axis=0)                             # F x T
    res[r.lab + "|ev"] = np.log2(np.maximum(Pe.mean(axis=1), 1e-30) / sh_r[None]).astype(np.float32)
    rd = np.log2(np.maximum(Pr.mean(axis=1), 1e-30) / sh_r[None])
    res[r.lab + "|rd_sd"] = rd.std(axis=0).astype(np.float32)          # F x T: how much single random moments vary
    ub, um = [], []
    for lo, hi in U_BINS:
        m = (u >= lo) & (u < hi)
        if m.sum() < 1:
            continue
        ub.append((lo, hi))
        um.append(np.log2(np.maximum(Pe[:, m].mean(axis=1), 1e-30) / rmean[m].mean(axis=0)[None]).mean(axis=0))
    res[r.lab + "|u"] = np.array(um, np.float32)
    res[r.lab + "|ubins"] = np.array(ub, float)
    res[r.lab + "|t"] = np.asarray(r.times_s, float)[evok]
    types = np.zeros(r.n, int)
    if r.winner:
        tt = r.types("winner")
        s = np.asarray((r.ds3w.get("winner") or {}).get("score", np.full(r.n, np.nan)), float)
        types = np.where(np.isfinite(s) & (np.abs(s) <= 0.5), 3, tt)
    res[r.lab + "|types"] = np.asarray(types)[evok]
    print(r.lab, r.group, int(evok.sum()), "events,", rdL.shape[0], "random,", rows.size, "contacts, %.0f s" % (time.time() - t0),
          flush=True)
    del Pe, Pr
np.savez_compressed(out, **res)
print("wrote", out)
