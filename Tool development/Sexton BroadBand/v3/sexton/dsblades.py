# -*- coding: utf-8 -*-
"""Dentate spikes and the dentate's two blades, automated (12-16; the lab's curated DS1/DS2 work generalized).

The lab's curated pipeline (Tool development/ICA/DS Signatures: detectors, ICA, Kilosort, expert review) showed DS
sinks on BOTH blades in most PTEN controls: the probe went through the dentate and out the lower blade. A DS's
current-source density is a source at the granule layer(s) / hilus flanked by a sink in the molecular layer of each
blade the probe reaches, so the DS-triggered CSD says, on its own:
  - whether the probe reached the lower blade (a second sink band below the source),
  - where the granule layer(s) and any hilus are (between the two sinks, by the dentate's anatomy),
  - DS1 (sinks farther out, cells quiet) vs DS2 (sinks nearer the granule layer, cells fire).

Works window by window, so the same code serves a finished recording (a shard's windows) and a live stream (each
2 s window as it arrives):

    acc = DSAccumulator(depth_um, bad)
    for lfp_uv, mua in windows: acc.add(lfp_uv, mua)     # (rows, n) at 1250 Hz; mua (rows, 512) at 250 Hz or None
    s = acc.summary()                                    # events, profile, blades, DS1/DS2
    z = zones(s, n_rows, pitch)                          # per-row class claims (or None)
    logp = prior(s, n_rows, CI, pitch, beta)             # per-row log-prior over Sexton's classes
"""
import numpy as np
from scipy import signal
from scipy.ndimage import gaussian_filter1d

FS = 1250.0
_SOS = signal.butter(3, [5.0, 100.0], btype='band', fs=FS, output='sos')
EDGE = int(0.06 * FS)
HALF = 2  # samples each side of the peak averaged for the event's column

# Anatomy of the mouse dentate, measured from each molecular-layer DS sink (the sink sits in the middle molecular
# layer): the granule layer starts off_um toward the core and is gcl_um thick; the molecular layer reaches
# ml_out_um beyond the sink. tools/ds_blades_eval.py re-measures off_um leave-one-mouse-out.
ZONE = {'off_um': 100.0, 'gcl_um': 70.0, 'ml_out_um': 80.0}


def csd(V, pitch_um, bad=None, smooth=1.0):
    """-d2V/dz2 along rows (sinks negative), bad rows interpolated first; V (rows,) or (rows, n)."""
    V = np.array(V, float)
    one = V.ndim == 1
    if one:
        V = V[:, None]
    if bad is not None and np.any(bad) and (~np.asarray(bad)).sum() >= 2:
        g = np.flatnonzero(~np.asarray(bad))
        for i in np.flatnonzero(bad):
            if i < g[0] or i > g[-1]:
                V[i] = V[g[np.argmin(np.abs(g - i))]]
            else:
                j = np.searchsorted(g, i)
                a, b = g[j - 1], g[j]
                V[i] = V[a] + (V[b] - V[a]) * (i - a) / (b - a)
    if smooth:
        V = gaussian_filter1d(V, smooth, axis=0, mode='nearest')
    C = np.zeros_like(V)
    C[1:-1] = -(V[:-2] - 2 * V[1:-1] + V[2:]) / (pitch_um / 1000.0) ** 2
    C[0], C[-1] = C[1], C[-2]
    return C[:, 0] if one else C


class DSAccumulator:
    def __init__(self, depth_um, bad=None, max_peaks=60000, select='quality', sd_pct=50.0, k_sd=10.0, max_width_ms=40.0):
        self.sd_pct, self.k_sd, self.max_width_ms = sd_pct, k_sd, max_width_ms
        self.select = select
        self.depth = np.asarray(depth_um, float)
        self.G = len(self.depth)
        self.pitch = float(np.median(np.diff(self.depth))) if self.G > 1 else 20.0
        self.bad = np.zeros(self.G, bool) if bad is None else np.asarray(bad, bool)
        self.sd_hist = []
        self.peaks = []  # (row, amp in SDs, width ms, window, sample)
        self.cols = []  # 5-100 Hz LFP column at each peak (rows,)
        self.muas = []  # MUA just after each peak against the window's median, per row (NaN without a fast band)
        self.mua_sum = np.zeros(self.G)
        self.mua_n = 0
        self.n_win = 0
        self.seconds = 0.0
        self.max_peaks = max_peaks
        self.td_hist = []
        self.quiet_only = False  # 12-16: on the CSD, reading only low-theta windows lost DSs and gained nothing
        self.detect_on = 'csd'
        self.t_first_kept = None  # absolute time of the oldest peak kept after trimming (None: nothing trimmed)
        import threading
        self._lock = threading.Lock()  # add() runs in a stream's source thread, summary() in its worker thread

    def add(self, lfp_uv, mua=None, td=None, t0=None):
        """One window: lfp_uv (rows, n) at 1250 Hz in microvolts; mua (rows, 512) at 250 Hz or None; td the window's
        theta/delta ratio (sexton.prep.theta_delta) or None; t0 the window's start in seconds of the recording (a
        shard's t_source_s, a stream's clock), so one DS seen in two overlapping windows counts once. With quiet_only,
        peaks are taken only from windows whose theta/delta is at or below the running median."""
        t_win = float(t0) if t0 is not None else self.seconds
        X = np.asarray(lfp_uv, float)
        Y = signal.sosfiltfilt(_SOS, X, axis=1)
        # Peaks are found on the CSD (sources positive), not the LFP: the CSD ignores the reference. 12-16: on m2, m21,
        # m26 and m61 the curated DSs are mostly NEGATIVE in the LFP (the reference carries them), only slightly positive
        # at the granule layer, so a positive-LFP detector missed them; their CSD is the textbook source between sinks.
        Z = csd(Y, self.pitch, self.bad, smooth=1.0) if self.detect_on == 'csd' else Y
        sd = 1.4826 * np.median(np.abs(Z - np.median(Z, axis=1, keepdims=True)), axis=1)
        self.sd_hist.append(sd)
        ref = np.percentile(np.array(self.sd_hist[-60:]), self.sd_pct, axis=0)  # the quieter windows set the scale
        n = Y.shape[1]
        M = np.asarray(mua, float) if mua is not None else None
        base = np.median(M, axis=1) if M is not None else None
        skip = False
        if td is not None and np.isfinite(td):
            self.td_hist.append(float(td))
            skip = self.quiet_only and len(self.td_hist) >= 5 and td > np.median(self.td_hist)
        new_p, new_c, new_m = [], [], []
        for g in range(self.G if not skip else 0):
            if self.bad[g] or ref[g] <= 0:
                continue
            thr = self.k_sd * ref[g] if self.detect_on == 'csd' else max(self.k_sd * ref[g], 60.0)
            pk, pr = signal.find_peaks(Z[g], height=thr, distance=int(0.1 * FS))
            for p, h in zip(pk, pr['peak_heights']):
                if p < EDGE or p > n - EDGE:
                    continue
                w = signal.peak_widths(Z[g], [p], rel_height=0.5)[0][0] / FS * 1000.0
                if w > self.max_width_ms:  # sharp waves and slow waves are wider; a DS is 10-30 ms at half height
                    continue
                new_p.append((g, float(h / ref[g]), w, self.n_win, int(p), t_win + p / FS))
                new_c.append(Y[:, p - HALF:p + HALF + 1].mean(axis=1).astype(np.float32))
                if M is not None:
                    q = int(round(p / FS * 250.0))
                    a, b = max(0, q - 1), min(M.shape[1], q + 6)  # the 25 ms after the peak
                    new_m.append(((M[:, a:b].mean(axis=1) - base) / (base + 1e-9)).astype(np.float32))
                else:
                    new_m.append(np.full(self.G, np.nan, np.float32))
        with self._lock:  # one consistent append (and trim) for the summary running in another thread
            if M is not None:
                self.mua_sum += base
                self.mua_n += 1
            self.peaks.extend(new_p)
            self.cols.extend(new_c)
            self.muas.extend(new_m)
            if len(self.peaks) > self.max_peaks:  # bounded memory on a long live session: the newest are kept
                k = len(self.peaks) - self.max_peaks
                del self.peaks[:k], self.cols[:k], self.muas[:k]
                self.t_first_kept = self.peaks[0][5]
            self.n_win += 1
            self.seconds += X.shape[1] / FS

    @staticmethod
    def _events_near(rows, P, h, span=3):
        """Events seen on rows h +- span, one per DS (peaks within 5 ms of the same absolute time merged, whichever
        window they came from: a shard's windows can overlap), largest first."""
        sel = np.flatnonzero(np.abs(rows - h) <= span)
        keep, seen = [], set()
        for i in sel[np.argsort(-P[sel, 1])]:
            b = int(np.floor(P[i, 5] * 200.0))  # 5 ms bins of absolute time
            if b in seen or (b - 1) in seen or (b + 1) in seen:
                continue
            seen.add(b)
            keep.append(i)
        return np.array(sorted(keep), int)

    def summary(self):
        with self._lock:  # a snapshot: add() may run meanwhile
            peaks, cols_, muas_ = list(self.peaks), list(self.cols), list(self.muas)
            n_win, seconds, t_first = self.n_win, self.seconds, self.t_first_kept
            mua_prof = (self.mua_sum / self.mua_n).tolist() if self.mua_n else None
        out = {'n_windows': n_win, 'seconds': seconds, 'n_events': 0, 'ok': False}
        if not peaks:
            out['why'] = 'no large brief positive events yet'
            return out
        return self._summary(peaks, cols_, muas_, n_win, seconds, t_first, mua_prof, out)

    def _summary(self, peaks, cols_, muas_, n_win, seconds, t_first, mua_prof, out):
        P = np.array(peaks, float)
        rows = P[:, 0].astype(int)
        cnt = np.bincount(rows, minlength=self.G)
        found = []
        for h in range(self.G):
            if cnt[max(0, h - 3):h + 4].sum() < 4:
                continue
            sel = self._events_near(rows, P, h)
            if len(sel) < 4:
                continue
            # a dentate spike is the largest positive deflection down the probe at its own row (the hilus / granule
            # layer): events picked on a row where something else is larger, or larger negative, are not DSs (12-16:
            # on m2 and m26 the deeper rows' positive peaks were the inverse pattern, a sink at the granule layer)
            Lm = np.mean([cols_[i] for i in sel], axis=0)
            if self.detect_on == 'csd':  # the mean event's strongest source sits at the detection row
                Cm = csd(Lm, self.pitch, self.bad)
                if not (Cm.max() > 0 and abs(int(np.argmax(Cm)) - h) <= 3):
                    continue
            else:
                Lm[self.bad] = 0.0
                if not (Lm.max() > 0 and Lm.max() >= np.abs(Lm.min()) and abs(int(np.argmax(Lm)) - h) <= 3):
                    continue
            C = csd(np.stack([cols_[i] for i in sel], 1), self.pitch, self.bad).T  # (E, rows)
            r = self._blades(C.mean(0), h)
            if not r['ok']:
                continue
            r['quality'] *= np.sqrt(len(sel))
            r['row'], r['sel'] = h, sel
            found.append(r)
        # A sink below a source with nothing above is the CA1 sharp wave's shape (pyramidal source, radiatum sink),
        # not a DS: such readings stand only when nothing else does. Among the rest, dentate spikes lie BELOW CA1, so
        # the deepest reading that is at least 40% as strong as the best wins (a sharp wave in CA1 can be as large).
        good = [r for r in found if not r['single_below']] or found
        best = None
        if good:
            if self.select == 'deepest':
                q = max(r['quality'] for r in good)
                strong = [r for r in good if r['quality'] >= 0.4 * q]
                best = max(strong, key=lambda r: (r['source'], r['quality']))
            elif self.select == 'toothy':  # the row with the most and largest events (Toothy's hilus pick), if it reads
                amp = np.array([np.median(P[rows == g, 1]) if cnt[g] else 0.0 for g in range(self.G)])
                sc = (cnt / (cnt.max() + 1e-9)) * (amp / (amp.max() + 1e-9))
                byrow = {r['row']: r for r in good}
                for g in np.argsort(-sc):
                    if int(g) in byrow:
                        best = byrow[int(g)]
                        break
            else:  # 'quality': the strongest DS-shaped reading
                best = max(good, key=lambda r: r['quality'])
            for r in found:
                r.pop('sel', None) if r is not best else None
        if best is None:
            out['why'] = 'no DS-shaped events yet (a source with a molecular-layer sink beside it)'
            return out
        sel = best.pop('sel')
        C = csd(np.stack([cols_[i] for i in sel], 1), self.pitch, self.bad).T
        M = np.stack([muas_[i] for i in sel], 0)
        best.update(self._types(C, M, best))
        best['events'] = [[int(peaks[i][3]), int(peaks[i][4])] for i in sel]  # (window, sample at 1250 Hz)
        best['event_t'] = [round(float(peaks[i][5]), 4) for i in sel]  # seconds of the recording
        best['n_events'] = int(len(sel))
        span = seconds if t_first is None else max(1e-9, float(P[:, 5].max()) - t_first + 2.048)  # after a trim: the kept span
        best['rate_hz'] = len(sel) / max(span, 1e-9)
        best['profile'] = (C.mean(0) / (np.abs(C.mean(0)).max() + 1e-12)).tolist()
        best['mua_profile'] = mua_prof
        best.update({'n_windows': n_win, 'seconds': seconds})
        return best

    def _blades(self, prof, h):
        """Around the detection row h: the strongest sink above (the upper blade's molecular layer) and below (the
        lower blade's), each needing a source between it and h."""
        G, pitch = self.G, self.pitch
        m = gaussian_filter1d(prof, 0.7) / (np.abs(prof).max() + 1e-12)
        res = {'ok': False, 'quality': 0.0}
        reach = int(round(300.0 / pitch))
        up = np.arange(max(0, h - reach), h + 1)
        dn = np.arange(h, min(G, h + reach + 1))
        su = int(up[np.argmin(m[up])]) if len(up) >= 3 else None
        sl = int(dn[np.argmin(m[dn])]) if len(dn) >= 3 else None
        ok_u = su is not None and m[su] <= -0.25 and m[su:h + 1].max() >= 0.3
        ok_l = sl is not None and m[sl] <= -0.25 and m[h:sl + 1].max() >= 0.3
        if not (ok_u or ok_l):
            return res
        two = ok_u and ok_l and m[sl] <= 0.35 * m[su] and m[su] <= 0.35 * m[sl]
        if two:
            mid = np.arange(su, sl + 1)
            res.update({'sink_up': su, 'sink_lo': sl, 'two_blades': True, 'single_below': False,
                        'source': int(mid[np.argmax(m[mid])]), 'sink_depths': [float(m[su]), float(m[sl])],
                        'quality': float(-m[su] - m[sl])})
        elif ok_u and (not ok_l or m[su] <= m[sl]):
            res.update({'sink_up': su, 'sink_lo': None, 'two_blades': False, 'single_below': False,
                        'source': int(su + np.argmax(m[su:h + 1])), 'sink_depths': [float(m[su])],
                        'quality': float(-m[su])})
        else:  # the only sink is below the source: a probe that stops above the upper blade cannot see this, so
            # it is read as no claim (zones() returns nothing for it)
            res.update({'sink_up': None, 'sink_lo': sl, 'two_blades': False, 'single_below': True,
                        'source': int(h + np.argmax(m[h:sl + 1])), 'sink_depths': [float(m[sl])],
                        'quality': float(-m[sl])})
        res['ok'] = True
        return res

    def _types(self, C, M, b):
        """DS1 / DS2 from each event's own CSD: how far out its sink sits from the source, on the upper blade and (when
        the probe reaches it) the lower one. One population or two is decided by BIC (two only when it wins by 10 or
        more, so a mouse with one kind of DS is not split in half); DS1 = the cluster whose sinks sit farther out.
        The cells (MUA at the source just after the peak) pick the side when they disagree, as in the curated work."""
        E = len(C)
        out = {'ds1': 0, 'ds2': E, 'sep': None, 'cells_agree': None, 'delta_bic': None, 'is_ds1': [False] * E}
        if E < 20 or b.get('sink_up') is None:
            return out
        zt = b['source']
        up = np.arange(max(0, zt - int(500 / self.pitch)), zt)
        if len(up) < 3:
            return out
        d = (zt - up[np.argmin(C[:, up], axis=1)]) * self.pitch
        cols = [d]
        if b.get('two_blades') and b.get('sink_lo') is not None:
            dn = np.arange(zt + 1, min(self.G, zt + int(500 / self.pitch) + 1))
            if len(dn) >= 3:
                cols.append((dn[np.argmin(C[:, dn], axis=1)] - zt) * self.pitch)
        from sklearn.mixture import GaussianMixture
        x = np.stack(cols, 1).astype(float) + np.random.default_rng(0).normal(0, 1.0, (E, len(cols)))
        g1 = GaussianMixture(1, random_state=0).fit(x)
        gm = GaussianMixture(2, random_state=0, n_init=3).fit(x)
        dbic = float(g1.bic(x) - gm.bic(x))
        lab = gm.predict(x)
        far = int(np.argmax(gm.means_.sum(1)))
        mu = gm.means_[:, 0]
        sd = np.sqrt(np.array([np.atleast_2d(c)[0, 0] for c in gm.covariances_]))
        sep = float(abs(mu[0] - mu[1]) / np.sqrt((sd[0] ** 2 + sd[1] ** 2) / 2))
        out['delta_bic'] = dbic
        out['sep'] = sep
        # One population unless two clusters win clearly (BIC by 10 or more) AND sit apart (Ashman's D >= 2): sink
        # positions come in whole contacts, so a lone BIC test splits one population on its steps.
        if dbic < 10.0 or sep < 2.0:
            out['types'] = 'one population: all read as DS2'
            return out
        is1 = lab == far
        core = np.arange(max(0, zt - 2), min(self.G, zt + 3))
        agree = None
        cells = np.nanmean(M[:, core], axis=1) if np.isfinite(M[:, core]).any() else np.full(E, np.nan)
        if np.isfinite(cells[is1]).sum() >= 3 and np.isfinite(cells[~is1]).sum() >= 3:  # both groups with cells to read
            agree = bool(np.nanmean(cells[is1]) < np.nanmean(cells[~is1]))
            if not agree:  # the cells say the near-sink group is the quiet one: they pick
                is1 = ~is1
        n1 = int(is1.sum())
        out['types'] = 'two populations'
        if n1 > E / 2:  # DS1 is the rarer kind in every curated control (1-8% of DSs): a majority "DS1" is no split
            out['types'] = 'unclear: the farther-sink group is the larger one; all read as DS2'
            n1 = 0
            is1 = np.zeros(E, bool)
        if n1 <= 4:  # the curated rule: 4 or fewer DS1s = DS2 only
            n1 = 0
            is1 = np.zeros(E, bool)
        out['is_ds1'] = [bool(v) for v in is1]
        out.update({'ds1': n1, 'ds2': int(E - n1), 'sep': sep, 'cells_agree': agree,
                    'ds1_sink_um': float(np.median(d[is1])) if is1.any() else None,
                    'ds2_sink_um': float(np.median(d[~is1])) if (~is1).any() else None})
        return out


def zones(s, n_rows, pitch_um, zone=None):
    """Per-row DS reading: class name or None (no claim)."""
    Z = dict(ZONE, **(zone or {}))
    z = [None] * n_rows
    if not s.get('ok') or s.get('sink_up') is None:
        return z
    off = int(round(Z['off_um'] / pitch_um))
    gth = max(1, int(round(Z['gcl_um'] / pitch_um)))
    out = int(round(Z['ml_out_um'] / pitch_um))
    su, sl = s['sink_up'], s.get('sink_lo')

    def put(a, b, c):
        for i in range(max(0, a), min(n_rows, b + 1)):
            z[i] = c
    if s.get('two_blades') and sl is not None:
        if sl - su >= 2 * off + 2 * gth + 1:  # far enough apart for two granule layers with a hilus between
            g1, g2 = su + off, sl - off - gth + 1
            put(su - out, g1 - 1, 'ml_up')
            put(g1, g1 + gth - 1, 'gcl')
            put(g1 + gth, g2 - 1, 'hil')
            put(g2, g2 + gth - 1, 'gcl')
            put(g2 + gth, sl + out, 'ml_lo')
        else:  # the blades' granule layers meet (a crossing near the crest): one granule band midway between the sinks
            c = 0.5 * (su + sl)
            g1 = int(np.floor(c - (gth - 1) / 2.0))
            put(su - out, g1 - 1, 'ml_up')
            put(g1, g1 + gth - 1, 'gcl')
            put(g1 + gth, sl + out, 'ml_lo')
    else:
        put(su - out, su + off - 1, 'ml_up')
        put(su + off, su + off + gth - 1, 'gcl')
    return z


def prior(s, n_rows, CI, pitch_um, beta=2.0, zone=None, below_penalty=1.5):
    """Log-prior (n_rows, n_classes) from the DS reading: +beta on each claimed row's class, 'hil' discouraged on rows
    claimed as anything else; with two blades, the dentate classes discouraged below the lower blade."""
    n_cls = max(CI.values()) + 1
    L = np.zeros((n_rows, n_cls))
    z = zones(s, n_rows, pitch_um, zone)
    for i, c in enumerate(z):
        if c is not None:
            L[i, CI[c]] += beta
            if c != 'hil':
                L[i, CI['hil']] -= beta
    if s.get('two_blades') and any(c is not None for c in z):
        last = max(i for i, c in enumerate(z) if c is not None)
        for i in range(last + 1, n_rows):
            for c in ('ml_up', 'gcl', 'hil', 'ml_lo'):
                L[i, CI[c]] -= below_penalty
    return L
