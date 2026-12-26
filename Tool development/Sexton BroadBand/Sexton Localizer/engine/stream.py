# -*- coding: utf-8 -*-
"""Stream mode: localize a probe from data that is still arriving, from 30 s on, and refine it as more comes in.

Sources (each a thread that hands data to the session at the recording's own pace, or faster):
  replay   a folder of CSCn.ncs played as if it were being recorded (play, pause, speed, seek, loop)
  shard    a built Sexton shard played window by window (public development probes, for the replay benchmark)
  rig      the Lucidify bridge on the rig PC (Cheetah's NetCom stream, LCF1 frames, token from Lucidify's own
           lucidify.json): the same route Lucidify Beta uses, so the rig needs nothing new

Processing (the same steps the shard builder uses offline, so the model reads live data exactly as it read its
training data): 30 kHz wide-band -> consecutive 2.048 s windows -> each cut with 0.2 s of margin on both sides,
resampled to 1,250 Hz (polyphase), mains notched, trimmed; the 300-600 Hz and 600-6,000 Hz envelopes at 250 Hz from
the same samples. The window is therefore ready 0.2 s after its last sample.

Localizing (self-driving principles, v3/SELF_DRIVING_IDEAS.md):
  - every window is read by the fast model (size S); the per-contact probabilities are fused over windows (all of
    them while the probe is held; a recent-weighted mean after a move);
  - the summary markers the model also reads (v2 features, theta-gamma, ICA, waveforms, theta CSD) are recomputed on
    everything received so far, at 30 s and then every 60 s, and the windows are read again with them;
  - the four borders a person cares about (CA1 pyramidal centre, fissure, granule layer, hilus) are tracked with a
    Kalman filter: their estimate and its uncertainty shrink as evidence arrives, and a typed manipulator move
    shifts them by the move (the motion model);
  - every update is logged (the session's "shadow mode" history), with the typed checkpoints, so a session can be
    replayed, compared with what the person decided, and reviewed.
"""
import collections
import datetime as dt
import json
import os
import re
import socket
import struct
import threading
import time

import numpy as np

FS_LFP = 1250.0
WIN_N = 2560
PAD_S = 0.2
NCS_HEADER = 16384
REC_LEN = 1044
SPR = 512
HDR = struct.Struct('<4sBBHIq')
REC = struct.Struct('<QIII')
FIRST_S = 30.0          # the first localization
FEAT_FIRST_S = 30.0     # first summary-marker refresh
FEAT_EVERY_S = 60.0     # later refreshes
SLOW_EVERY_S = 60.0     # the size-L reading behind the fast one
FEAT_MAX_WIN = 300      # the summary markers are recomputed on the last 10 minutes at most (bounded cost)
KALMAN_KEYS = ('sp_centre', 'fissure', 'gcl_centre', 'hilus_centre')


def now_us_local():
    return int((dt.datetime.now() - dt.datetime(1970, 1, 1)).total_seconds() * 1e6)


# ================================================================================================ sources
class Source(threading.Thread):
    daemon = True
    kind = 'source'

    def __init__(self, session):
        super().__init__()
        self.s = session
        self.stop_flag = threading.Event()
        self.paused = threading.Event()
        self.speed = 1.0
        self.error = ''
        self.meta = {}
        self.position_s = 0.0
        self.duration_s = None
        self.connected = False
        self._seek = None

    def stop(self):
        self.stop_flag.set()

    def seek(self, sec):
        self._seek = float(sec)

    def send(self, line):
        return False


class NcsReplay(Source):
    """CSC files played in recording order, K records at a time, paced by the sample count (speed x real time)."""
    kind = 'replay'

    def __init__(self, session, folder, rows, loop=True):
        super().__init__(session)
        from .readers import csc_files
        self.folder = folder
        cs = csc_files(folder)
        if not cs:
            raise ValueError('no CSCn.ncs files in %s' % folder)
        self.rows = rows
        self.paths = [cs.get(r['channel']) for r in rows]
        self.loop = loop
        h = open(self.paths[0], 'rb').read(NCS_HEADER).split(b'\0', 1)[0].decode('latin-1', 'replace')
        m = re.search(r'-SamplingFrequency\s+([0-9.]+)', h)
        self.fs = float(m.group(1)) if m else 30000.0
        gains = []
        for p in self.paths:
            if p is None:
                gains.append(0.0)
                continue
            hh = open(p, 'rb').read(NCS_HEADER).split(b'\0', 1)[0].decode('latin-1', 'replace')
            mb = re.search(r'-ADBitVolts\s+([0-9.eE+-]+)', hh)
            mi = re.search(r'-InputInverted\s+(\w+)', hh)
            bv = float(mb.group(1)) if mb else 9.1552734375e-8
            inv = (mi.group(1).lower() == 'true') if mi else True
            gains.append((-1.0 if inv else 1.0) * bv * 1e6)  # true polarity, microvolts (as Jarvis's reader)
        self.gain = np.asarray(gains, np.float32)[:, None]
        size = os.path.getsize(self.paths[0])
        self.n_rec = max(0, (size - NCS_HEADER) // REC_LEN)
        self.duration_s = self.n_rec * SPR / self.fs
        self.meta = {'source': 'replay', 'folder': folder, 'fs': self.fs, 'channels': len(rows),
                     'duration_s': self.duration_s}

    def run(self):
        K = 16
        fh = [open(p, 'rb') if p else None for p in self.paths]
        i = 0
        t_ref, i_ref = time.perf_counter(), 0
        self.connected = True
        try:
            while not self.stop_flag.is_set():
                if self._seek is not None:
                    i = int(max(0, min(self.n_rec - 1, self._seek * self.fs / SPR)))
                    self._seek = None
                    self.s.reset_stream()
                    t_ref, i_ref = time.perf_counter(), i
                if self.paused.is_set():
                    time.sleep(0.05)
                    t_ref, i_ref = time.perf_counter(), i
                    continue
                if self.speed > 0:
                    due = t_ref + (i - i_ref) * SPR / self.fs / self.speed
                    wait = due - time.perf_counter()
                    if wait > 0:
                        time.sleep(min(wait, 0.05))
                        continue
                if i >= self.n_rec:
                    if not self.loop:
                        self.s.note('Replay reached the end of the recording.')
                        self.paused.set()
                        continue
                    i = 0
                    self.s.reset_stream()
                    t_ref, i_ref = time.perf_counter(), 0
                    continue
                k = min(K, self.n_rec - i)
                block = np.zeros((len(self.paths), k * SPR), np.float32)
                for r, f in enumerate(fh):
                    if f is None:
                        continue
                    f.seek(NCS_HEADER + i * REC_LEN)
                    b = f.read(k * REC_LEN)
                    nrec = len(b) // REC_LEN
                    if nrec == 0:
                        continue
                    a = np.frombuffer(b[:nrec * REC_LEN], np.uint8).reshape(nrec, REC_LEN)[:, 20:]
                    block[r, :nrec * SPR] = a.copy().view('<i2').reshape(-1).astype(np.float32)
                block *= self.gain
                self.s.on_raw(block, self.fs)
                i += k
                self.position_s = i * SPR / self.fs
        finally:
            for f in fh:
                if f:
                    f.close()
            self.connected = False


class ShardReplay(Source):
    """A built shard played window by window (2.048 s each at real time x speed): LFP and spike-band envelopes are
    already in the form the model reads."""
    kind = 'shard'

    def __init__(self, session, shard_dir, loop=True):
        super().__init__(session)
        self.d = shard_dir
        self.W = np.load(os.path.join(shard_dir, 'win_lfp.npy'), mmap_mode='r')
        fp = os.path.join(shard_dir, 'win_fast.npy')
        self.F = np.load(fp, mmap_mode='r') if os.path.exists(fp) else None
        w = np.load(os.path.join(shard_dir, 'windows.npz'))
        self.fast_index = np.asarray(w['fast_index'], int)
        order = np.argsort(np.asarray(w['t_source_s'], float))
        self.order = order
        self.loop = loop
        self.duration_s = len(order) * WIN_N / FS_LFP
        self.meta = {'source': 'shard', 'folder': shard_dir, 'windows': int(len(order)),
                     'note': 'stored windows played in time order (they are a sample of the session, not continuous)'}

    def run(self):
        from sexton import cfg
        i = 0
        t_ref, i_ref = time.perf_counter(), 0
        self.connected = True
        while not self.stop_flag.is_set():
            if self._seek is not None:
                i = int(max(0, min(len(self.order) - 1, self._seek / (WIN_N / FS_LFP))))
                self._seek = None
                self.s.reset_stream()
                t_ref, i_ref = time.perf_counter(), i
            if self.paused.is_set():
                time.sleep(0.05)
                t_ref, i_ref = time.perf_counter(), i
                continue
            if self.speed > 0:
                due = t_ref + (i - i_ref) * (WIN_N / FS_LFP) / self.speed
                if due > time.perf_counter():
                    time.sleep(0.02)
                    continue
            if i >= len(self.order):
                if not self.loop:
                    self.s.note('Replay reached the last stored window.')
                    self.paused.set()
                    continue
                i = 0
                self.s.reset_stream()
                t_ref, i_ref = time.perf_counter(), 0
                continue
            wi = int(self.order[i])
            lfp_uv = np.asarray(self.W[wi], np.float32) * (cfg.LFP_SCALE * 1e6)
            fast = None
            if self.F is not None:
                j = np.flatnonzero(self.fast_index == wi)
                if len(j):
                    fast = np.asarray(self.F[int(j[0])], np.float32)
            self.s.on_window(lfp_uv, fast)
            i += 1
            self.position_s = i * WIN_N / FS_LFP


class RigSource(Source):
    """The Lucidify bridge client (LCF1 frames), as in Lucidify Beta's lucidify_live.py: one long-lived connection,
    records assembled across channels by timestamp, missing records filled with zeros and counted."""
    kind = 'rig'

    def __init__(self, session, host, port, token, rows, invert=True):
        super().__init__(session)
        self.host, self.port, self.token = host, int(port), token
        self.rows = rows
        self.invert = invert
        self.sock = None
        self.slock = threading.Lock()
        self.gaps = 0
        self.fs = 30000.0
        self.duration_s = None

    def send(self, line):
        with self.slock:
            if not self.sock:
                return False
            try:
                self.sock.sendall((line.strip() + '\n').encode('utf-8'))
                return True
            except OSError:
                return False

    def run(self):
        while not self.stop_flag.is_set():
            try:
                self._session()
            except Exception as e:  # noqa: BLE001
                self.error = ("can't reach the rig bridge at %s:%d (%s). Is it running on the rig, and is this "
                              "computer on the UVM network? Retrying." % (self.host, self.port, type(e).__name__))
            self.connected = False
            with self.slock:
                if self.sock:
                    try:
                        self.sock.close()
                    except OSError:
                        pass
                    self.sock = None
            self.stop_flag.wait(3.0)

    def _recv(self, n):
        buf = bytearray()
        while len(buf) < n:
            if self.stop_flag.is_set():
                raise ConnectionAbortedError('stopped')
            try:
                chunk = self.sock.recv(n - len(buf))
            except socket.timeout:
                continue
            if not chunk:
                raise ConnectionResetError('the bridge closed the connection')
            buf += chunk
        return bytes(buf)

    def _session(self):
        s = socket.create_connection((self.host, self.port), timeout=5)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8 << 20)
        s.settimeout(1.0)
        with self.slock:
            self.sock = s
        if self.token:
            s.sendall(('AUTH %s\n' % self.token).encode())
        queues, chans, gain = {}, None, None
        while not self.stop_flag.is_set():
            try:
                h = self._recv(HDR.size)
            except socket.timeout:
                continue
            magic, kind, _, chan, n, arrival = HDR.unpack(h)
            if magic != b'LCF1':
                raise ValueError('not a Lucidify bridge (bad frame header)')
            payload = self._recv(n)
            if kind == 3:  # metadata: channel map and voltage conversion
                self.meta = json.loads(payload.decode('utf-8', 'replace'))
                cm = self.meta.get('channels', {})
                chans = [r['channel'] for r in self.rows]
                bv = []
                for c in chans:
                    v = cm.get('CSC%d' % c) or {}
                    txt = str(v.get('voltage_conversion') or v.get('ADBitVolts') or '')
                    nums = re.findall(r'[0-9.]+[eE][+-]?\d+|\d+\.\d+', txt)
                    bv.append(float(nums[-1]) if nums else 9.1552734375e-8)
                gain = (np.asarray(bv, np.float32) * 1e6 * (-1.0 if self.invert else 1.0))[:, None]
                queues = {c: collections.deque() for c in chans}
                self.connected = True
                self.error = ''
                continue
            if kind == 1 and chans is not None and chan in queues:
                ts, _ch, fs, _nv = REC.unpack_from(payload, 0)
                self.fs = float(fs) or self.fs
                queues[chan].append((ts, np.frombuffer(payload, '<i2', SPR, 20)))
                self._assemble(queues, chans, gain)
            elif kind == 2:
                ts = struct.unpack_from('<q', payload, 0)[0]
                self.s.note('Cheetah event: %s' % payload[12:].decode('utf-8', 'replace'), ts)

    def _assemble(self, queues, chans, gain):
        half = 0.5 * SPR / self.fs * 1e6
        while True:
            heads = [queues[c][0][0] for c in chans if queues[c]]
            if len(heads) < len(chans):
                if max(len(q) for q in queues.values()) < 30:
                    return
                newest = max(heads)
                for c in chans:
                    if not queues[c]:
                        queues[c].append((newest, np.zeros(SPR, np.int16)))
                        self.gaps += 1
                continue
            tmax = max(heads)
            stale = False
            for c in chans:
                while queues[c] and queues[c][0][0] < tmax - half:
                    queues[c].popleft()
                    self.gaps += 1
                    stale = True
            if stale:
                continue
            block = np.stack([queues[c].popleft()[1] for c in chans], 0).astype(np.float32) * gain
            self.s.on_raw(block, self.fs)
            self.position_s += SPR / self.fs


# ================================================================================================ the session
class Kalman1D:
    """One border's depth: constant position while the probe is held, a known step when it is moved."""

    def __init__(self, q_um2_per_s=4.0):
        self.x, self.P, self.q = None, None, q_um2_per_s
        self.t = None

    def step(self, z, r_um, t):
        if z is None:
            return
        if self.x is None:
            self.x, self.P, self.t = float(z), float(r_um) ** 2, t
            return
        self.P += self.q * max(0.0, t - self.t)
        self.t = t
        K = self.P / (self.P + float(r_um) ** 2)
        self.x += K * (float(z) - self.x)
        self.P *= (1 - K)

    def move(self, d_um, sd_um):
        if self.x is not None:
            self.x -= d_um  # the probe went deeper by d: tissue landmarks sit d higher on the shank
            self.P += sd_um ** 2

    def state(self):
        return None if self.x is None else {'um': round(self.x, 1), 'sd_um': round(float(np.sqrt(self.P)), 1)}


class Session:
    def __init__(self, app, req):
        from . import localize, readers
        self.app = app
        cfg = app.cfg
        self.req = req
        self.lock = threading.Lock()
        self.notes = collections.deque(maxlen=30)
        self.started = time.time()
        stamp = dt.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        kind = req.get('source', 'replay')
        self.dir = os.path.join(cfg['workspace'], 'live', stamp + '_' + kind)
        os.makedirs(self.dir, exist_ok=True)
        probe = dict(cfg['probe'])
        probe.update(req.get('probe') or {})
        self.probe = probe
        bl = {b['name']: b for b in localize.bundles(cfg['models'])}
        self.bundle = bl[req.get('bundle') or cfg['stream_bundle']]
        self.mode = req.get('mode', 'held')  # held: fuse everything; moving: recent-weighted
        self.tau_s = float(req.get('tau_s', 30.0))
        path = req.get('path', '')
        if kind == 'replay':
            det = readers.detect(path)
            if det['kind'] == 'shard':
                kind = 'shard'
        from . import guard
        from .jobs import lab_choice
        # a replayed shard is judged as the recording it came from (a store shard by its own source and unit)
        self.guard = guard.resolve(path, cfg['exclusions_csv']) if path else {'status': 'live', 'text': 'Live from the rig.'}
        if self.guard['status'] == 'listed-mutant' and not cfg.get('allow_listed_mutants'):
            raise PermissionError(self.guard['text'])
        # our lab's bundles read a curated mouse only with the fold model that held it out (12-16 review)
        chosen, self.lab_note = lab_choice(self.bundle, self.guard)
        self.member = os.path.join(self.bundle['path'], (chosen or self.bundle['members'])[0])
        # the slow, more accurate reading behind the fast one (two speeds of thinking, SELF_DRIVING_IDEAS.md 6): the
        # first model of the default bundle (size L), every SLOW_EVERY_S seconds of data, on the newest windows
        sb = bl.get(req.get('slow_bundle') or cfg['default_bundle'])
        self.slow_member = None
        if sb and sb['name'] != self.bundle['name'] and not req.get('no_slow'):
            schosen, _ = lab_choice(sb, self.guard)
            self.slow_member = os.path.join(sb['path'], (schosen or sb['members'])[0])
        self.slow_title = sb.get('title') if sb else None
        self.slow_busy = threading.Event()
        if kind == 'replay':
            n = len(readers.csc_files(path))
            self.rows = readers.probe_rows(n, probe, order=list(readers.csc_files(path)))
            self.src = NcsReplay(self, path, self.rows, loop=bool(req.get('loop', True)))
        elif kind == 'shard':
            rz = np.load(os.path.join(path, 'rows.npz'))
            depth = np.asarray(rz['depth_um'], float)
            self.rows = [{'axial_um': float(depth[-1] - x), 'channel': i + 1, 'bad': bool(b)}
                         for i, (x, b) in enumerate(zip(depth, rz['bad']))]
            self.src = ShardReplay(self, path, loop=bool(req.get('loop', True)))
        else:
            lc = lucidify_config(cfg)
            n = int(lc.get('n_channels', 64))
            pr = dict(probe, pitch_um=float(lc.get('pitch_um', probe.get('pitch_um', 20.0))),
                      bad_channels=lc.get('bad_channels', probe.get('bad_channels', [])))
            self.rows = readers.probe_rows(n, pr)
            self.src = RigSource(self, req.get('host') or lc.get('rig_host'), req.get('port') or lc.get('rig_port', 5150),
                                 lc.get('token', ''), self.rows, invert=bool(lc.get('invert', True)))
        self.kind = kind
        self.src.speed = float(req.get('speed', 1.0))
        self.depth = np.array([self.rows[0]['axial_um'] - r['axial_um'] for r in self.rows], float)
        self.bad = np.array([bool(r.get('bad')) for r in self.rows])
        self.R = len(self.rows)
        self.reset_stream(first=True)
        self.checkpoints = []
        self.history = []
        self.slow_hist = []
        self.stop_flag = threading.Event()
        self.worker = threading.Thread(target=self._loop, daemon=True)
        self.src.start()
        self.worker.start()

    # ------------------------------------------------------------------ data in
    def reset_stream(self, first=False):
        with getattr(self, 'lock', threading.Lock()):
            self.raw = None     # (R, cap) float32 microvolts; samples [raw_t0, raw_t0 + raw_n) of the stream
            self.raw_n = 0
            self.raw_t0 = 0     # stream samples dropped from the front so far
            self.next_win = 0   # stream sample where the next window starts
            self.kal_queue = []  # (time, probabilities) of windows read for the first time: each feeds the filter once
            self.kal_meas = {k: collections.deque(maxlen=20) for k in KALMAN_KEYS}
            self.fs_raw = None
            self.win_lfp = []   # int16 at the shard scale
            self.win_fast = []  # float16 microvolts
            self.win_td = []
            self.win_t = []
            self.P_win = {}     # window index -> (R, K) probabilities, with the feature version used
            self.feat_ver = -1
            self.unit = None
            self.t_data = 0.0
            self.kal = {k: Kalman1D() for k in KALMAN_KEYS}
            self.latest = None
            self.latest_slow = None
            self.ds_acc = None  # dentate spikes, window by window (sexton/dsblades.py)
            self.ds_latest = None
            self.ds_due = FIRST_S
            self.slow_due = FIRST_S + 10.0
            self.feat_due = FEAT_FIRST_S
            if not first:
                self.note('Stream restarted (seek, loop or new source): evidence cleared.')

    def note(self, text, ts=None):
        self.notes.appendleft({'t': time.strftime('%H:%M:%S'), 'text': text})

    def on_raw(self, block_uv, fs):
        from sexton import cfg, prep
        k = block_uv.shape[1]
        with self.lock:
            self.fs_raw = fs
            if self.raw is None:
                self.raw = np.zeros((self.R, int(24 * fs)), np.float32)
            if self.raw_n + k > self.raw.shape[1]:  # drop everything older than the next window's margin
                drop = max(0, (self.next_win - self.raw_t0) - int(round(PAD_S * fs)) - int(2 * fs))
                drop = min(drop, self.raw_n)
                self.raw[:, :self.raw_n - drop] = self.raw[:, drop:self.raw_n]
                self.raw_n -= drop
                self.raw_t0 += drop
                if self.raw_n + k > self.raw.shape[1]:
                    self.raw = np.concatenate([self.raw, np.zeros((self.R, self.raw_n + k), np.float32)], axis=1)
            self.raw[:, self.raw_n:self.raw_n + k] = block_uv
            self.raw_n += k
        pad = int(round(PAD_S * fs))
        span = int(round(WIN_N / FS_LFP * fs))
        while True:
            with self.lock:
                a = self.next_win - self.raw_t0
                if self.raw_n < a + span + pad:
                    return
                s0 = max(0, a - pad)
                seg = self.raw[:, s0:a + span + pad].astype(np.float64)
                lead = a - s0
                self.next_win += span
            Y = prep.notch_mains(prep.to_fs(seg * 1e-6, fs, FS_LFP), FS_LFP) * 1e6
            o = int(round(lead * FS_LFP / fs))
            lfp = Y[:, o:o + WIN_N]
            if lfp.shape[1] < WIN_N:
                lfp = np.pad(lfp, ((0, 0), (0, WIN_N - lfp.shape[1])), mode='edge')
            E = prep.envelopes(seg * 1e-6, fs) * 1e6
            of = int(round(lead / fs * cfg.FAST_FS))
            fast = E[:, :, of:of + cfg.WIN_FAST_N]
            if fast.shape[-1] < cfg.WIN_FAST_N:
                fast = np.pad(fast, ((0, 0), (0, 0), (0, cfg.WIN_FAST_N - fast.shape[-1])), mode='edge')
            self.on_window(lfp, fast)

    def on_window(self, lfp_uv, fast_uv):
        from sexton import cfg, prep
        lfp_uv = np.asarray(lfp_uv, np.float32)
        lfp_uv[self.bad] = 0.0
        q = np.clip(np.rint(lfp_uv / (cfg.LFP_SCALE * 1e6)), -32767, 32767).astype(np.int16)
        ref = self._theta_row()
        td = prep.theta_delta(lfp_uv[ref].astype(np.float64), FS_LFP) if ref is not None else 0.0
        try:  # the dentate-spike reading sees every window once, as it arrives
            from sexton import dsblades as DSB
            if self.ds_acc is None:
                self.ds_acc = DSB.DSAccumulator(self.depth, self.bad)
            self.ds_acc.add(lfp_uv.astype(np.float64), None if fast_uv is None else np.asarray(fast_uv[1], np.float64),
                            t0=self.t_data)
        except Exception as e:  # noqa: BLE001
            self.note('Dentate-spike reading skipped a window: %s' % e)
        with self.lock:
            self.win_lfp.append(q)
            self.win_fast.append(None if fast_uv is None else np.clip(fast_uv, -6e4, 6e4).astype(np.float16))
            self.win_td.append(td)
            self.t_data += WIN_N / FS_LFP
            self.win_t.append(self.t_data)
            if len(self.win_lfp) > 900:  # 30 minutes kept
                self.win_lfp.pop(0), self.win_fast.pop(0), self.win_td.pop(0), self.win_t.pop(0)
                self.P_win = {k - 1: v for k, v in self.P_win.items() if k > 0}

    def _theta_row(self):
        if not self.win_lfp:
            return None
        from scipy import signal
        X = np.asarray(self.win_lfp[-1], np.float32)
        sos = signal.butter(2, (6.0, 10.0), btype='bandpass', fs=FS_LFP, output='sos')
        p = (signal.sosfiltfilt(sos, X, axis=-1) ** 2).mean(1)
        p[self.bad] = -1
        return int(np.argmax(p))

    # ------------------------------------------------------------------ the localizer loop
    def _loop(self):
        while not self.stop_flag.is_set():
            try:
                self._tick()
            except Exception as e:  # noqa: BLE001
                import traceback
                self.note('Localizer error: %s: %s' % (type(e).__name__, e))
                with open(os.path.join(self.dir, 'errors.log'), 'a') as f:
                    f.write(traceback.format_exc() + '\n')
                time.sleep(2.0)
            self.stop_flag.wait(0.5)

    def _tick(self):
        with self.lock:
            n = len(self.win_lfp)
            t_data = self.t_data
        if n == 0 or t_data < FIRST_S:
            return
        if self.unit is None or t_data >= self.feat_due:
            self._refresh_features()
            self.feat_due = t_data + FEAT_EVERY_S
        self._score_new()
        self._fuse(t_data)
        # the clock is read again here: a seek or loop wrap during the model steps above resets the stream, and the
        # time captured at the top would push the next reading past the new stream's end (12-16 review)
        with self.lock:
            t_now, acc = self.t_data, self.ds_acc
        if acc is not None and t_now >= self.ds_due:
            self.ds_due = t_now + 10.0
            self._ds_update(acc)
        if self.slow_member and t_data >= self.slow_due and not self.slow_busy.is_set() and self.unit is not None:
            self.slow_due = t_data + SLOW_EVERY_S
            self.slow_busy.set()
            threading.Thread(target=self._slow_read, args=(t_data,), daemon=True).start()

    def _ds_update(self, acc):
        from sexton import dsblades as DSB
        from .evidence import ds_text
        try:
            d = acc.summary()
            for k_ in ('sel', 'events', 'is_ds1'):  # per-event lists stay out of the 1 s state poll
                d.pop(k_, None)
            pitch = float(np.median(np.diff(self.depth))) if self.R > 1 else 20.0
            d['zones'] = DSB.zones(d, self.R, pitch)
            d['text'] = ds_text(d, self.rows)
            with self.lock:
                if self.ds_acc is not acc:  # the stream was reset (seek, loop, a move) while this was read: drop it
                    return
                prev = self.ds_latest
                self.ds_latest = d
            if d.get('ok') and (prev is None or prev.get('two_blades') != d.get('two_blades')
                                or (prev.get('sink_up') is None) != (d.get('sink_up') is None)):
                if d.get('two_blades'):
                    msg = 'a sink below the source as well as above it (read as both blades; not yet validated).'
                elif d.get('sink_up') is not None:
                    msg = 'upper blade only so far.'
                else:
                    msg = 'only a sink below the source so far (a sharp-wave shape): no claim.'
                self.note('Dentate spikes: ' + msg)
        except Exception as e:  # noqa: BLE001
            self.note('Dentate-spike reading failed: %s' % e)

    def _slow_read(self, t_data, n_windows=12):
        """The size-L model on the newest windows with the current markers: a second, slower opinion."""
        import torch
        from sexton import data as D, decode as DEC
        from sexton.train import to_dev
        from . import localize
        try:
            t0 = time.time()
            R_ = localize.load_member(self.slow_member)
            u = self.unit
            with self.lock:
                n = len(self.win_lfp)
                W = np.stack(self.win_lfp, 0)
                Fw = list(self.win_fast)
            u._lfp = W
            if all(f is not None for f in Fw):
                u._fast = np.stack(Fw, 0)
                u.fast_index = np.arange(n)
            rng = np.random.default_rng(0)
            Ps = []
            for i in range(max(0, n - n_windows), n):
                smp = D.make_sample(u, i, rng, train=False, n_feat=R_['n_feat'], norm=R_['norm'], views=False,
                                    r_max=self.R)
                b = to_dev(D.collate([smp], r_max=max(self.R, D.R_MAX)), R_['dev'])
                with torch.no_grad():
                    o = R_['model'](b)
                Ps.append(torch.softmax(o['layer'].float(), -1)[0, :self.R].numpy())
            Pm = np.mean(Ps, 0)
            pitch = float(np.median(np.diff(self.depth))) if self.R > 1 else 20.0
            vp = DEC.viterbi(Pm, DEC.for_spacing(R_['trans'], pitch))
            bd = localize.borders(vp, self.depth, localize.classes())
            with self.lock:
                self.latest_slow = {'t_data': round(t_data, 1), 'windows': len(Ps), 'borders': bd,
                                    'path': [int(x) for x in vp], 'conf': np.round(Pm.max(1), 3).tolist(),
                                    'seconds': round(time.time() - t0, 1), 'title': self.slow_title}
                self.slow_hist.append({'t_data': round(t_data, 1), 'borders': bd})
            with open(os.path.join(self.dir, 'history_slow.jsonl'), 'a') as f:
                f.write(json.dumps(self.latest_slow) + '\n')
            self.note('Size L reading done on the newest %d windows (%.0f s).' % (len(Ps), time.time() - t0))
        except Exception as e:  # noqa: BLE001
            self.note('Size L reading failed: %s: %s' % (type(e).__name__, e))
        finally:
            self.slow_busy.clear()

    def _refresh_features(self):
        """Summary markers on everything received so far (the v2 features, theta-gamma, ICA, waveforms, theta CSD),
        written as a small live shard so the model's own Unit code reads them exactly as offline."""
        from sexton import cfg, data as D, enrich, enrich2, shard
        from . import localize
        with self.lock:
            W = np.stack(self.win_lfp[-FEAT_MAX_WIN:], 0)  # the markers use the last 10 minutes at most
            F = [f for f in self.win_fast[-FEAT_MAX_WIN:]]
            td = np.asarray(self.win_td[-FEAT_MAX_WIN:], np.float32)
        t0 = time.time()
        d = os.path.join(self.dir, 'live_shard')
        os.makedirs(d, exist_ok=True)
        L = np.concatenate(list(W), axis=1)  # the windows are consecutive: one continuous stream
        lpath = os.path.join(d, 'pack.lfp.npy')
        np.save(lpath, L)
        axial = np.array([r['axial_um'] for r in self.rows], float)
        ccf = np.full((self.R, 3), np.nan)
        meta_v2 = {'dataset': 'live', 'rid': 'live', 'subject': 'live', 'session': 'live', 'probe': 'H3',
                   'insertion': 'live', 'lab': 'live', 'precision': None, 'error_um': None, 'label_source': 'none',
                   'probe_model': 'Cambridge H3 64 x 20 um', 'state': 'awake', 'source_fs': float(self.fs_raw or 1250.0)}
        ppath = os.path.join(d, 'pack.npz')
        # one segment (v2 reads only segments of 10 s or more; a stored shard's windows are joined, with a little
        # filter ringing at each join)
        segs = np.asarray([[0, L.shape[1]]], np.int64)
        np.savez(ppath, meta=json.dumps(meta_v2), axial_um=axial, ccf=ccf, bad=self.bad, mua=np.full(self.R, np.nan),
                 segs=segs, fs=float(cfg.FS), scale=float(cfg.LFP_SCALE),
                 lfp_file=lpath, truth=json.dumps({}))
        FT = shard.v2_features()
        fpath = os.path.join(d, 'features.npz')
        FT.compute(ppath, fpath)
        # the newest windows for the enrichment and the Unit (a small file; the scored windows stay in memory)
        keep = min(len(W), 120)
        np.save(os.path.join(d, 'win_lfp.npy'), W[-keep:])
        has_fast = all(f is not None for f in F[-keep:])
        if has_fast:
            np.save(os.path.join(d, 'win_fast.npy'), np.stack(F[-keep:], 0))
        np.savez(os.path.join(d, 'rows.npz'), axial_um=axial, depth_um=self.depth, ccf=ccf, bad=self.bad,
                 mua=np.full(self.R, np.nan), layer=np.full(self.R, -1), subfield=np.full(self.R, -1),
                 region=np.full(self.R, -1), label_text=np.array([''] * self.R),
                 grid_row=np.clip(np.round(self.depth / cfg.GRID_UM).astype(int), 0, None),
                 row_std_uv=np.zeros(self.R, np.float32))
        ref = self._theta_row() or 0
        np.savez(os.path.join(d, 'windows.npz'), start_pack=np.arange(keep) * WIN_N, t_source_s=np.arange(keep) * 2.048,
                 theta_delta=td[-keep:], fast_index=np.arange(keep if has_fast else 0, dtype=np.int32), ref_row=ref)
        meta = {'unit': 'live', 'source': 'localizer_live', 'n_rows': self.R, 'n_windows': int(keep),
                'n_fast': int(keep if has_fast else 0), 'lfp': True, 'nyquist_hz': float(self.fs_raw or 1250) / 2,
                'spec': {'probe_model': 'Cambridge H3 64 x 20 um' if self.R == 64 else 'linear silicon',
                         'subject': 'live', 'tier': 'none'}}
        with open(os.path.join(d, 'meta.json'), 'w') as f:
            json.dump(meta, f)
        enrich.enrich(d, redo=True)
        enrich2.enrich2(d, redo=True)
        R_ = localize.load_member(self.member)
        rec = localize.shard_rec(d)
        from sexton import runload
        fams = set(R_['member'].get('trained_families') or [])
        rec['family'] = runload.family_for(rec['family'], fams) if fams else rec['family']
        u = D.Unit(rec, purpose='score')
        with self.lock:
            self.unit = u
            self.feat_ver += 1
        self.note('Markers recomputed on %.0f s of data (%.1f s).' % (L.shape[1] / FS_LFP, time.time() - t0))

    def _score_new(self, budget_s=1.5):
        """Read windows not yet read with the current markers, newest first; older ones are re-read later."""
        import torch
        from sexton import data as D
        from . import localize
        R_ = localize.load_member(self.member)
        u = self.unit
        with self.lock:
            n = len(self.win_lfp)
            todo = [i for i in range(n - 1, -1, -1) if self.P_win.get(i, (None, -2))[1] != self.feat_ver]
            W = np.stack(self.win_lfp, 0)
            Fw = self.win_fast
        has_fast = all(f is not None for f in Fw)
        u._lfp = W
        if has_fast:
            u._fast = np.stack(Fw, 0)
            u.fast_index = np.arange(n)
        else:
            u._fast = None
            u._fast_path = None
        rng = np.random.default_rng(0)
        t0 = time.time()
        from sexton.train import to_dev
        for i in todo:
            if time.time() - t0 > budget_s:
                break
            s = D.make_sample(u, i, rng, train=False, n_feat=R_['n_feat'], norm=R_['norm'], views=False,
                              r_max=self.R)
            b = to_dev(D.collate([s], r_max=max(self.R, D.R_MAX)), R_['dev'])
            with torch.no_grad():
                o = R_['model'](b)
            p = torch.softmax(o['layer'].float(), -1)[0, :self.R].numpy()
            with self.lock:
                first = i not in self.P_win
                self.P_win[i] = (p, self.feat_ver)
                if first and i < len(self.win_t):
                    self.kal_queue.append((self.win_t[i], p))

    def _fuse(self, t_data):
        from sexton import decode as DEC
        from . import localize
        with self.lock:
            items = sorted((i, v[0]) for i, v in self.P_win.items())  # a window keeps its last reading until re-read
            times = np.asarray(self.win_t, float)
        if not items:
            return
        idx = np.array([i for i, _ in items])
        P = np.stack([p for _, p in items], 0)
        if self.mode == 'moving':
            w = np.exp(-(t_data - times[idx]) / max(1.0, self.tau_s))
        else:
            w = np.ones(len(idx))
        Pm = (P * w[:, None, None]).sum(0) / w.sum()
        R_ = localize.load_member(self.member)
        pitch = float(np.median(np.diff(self.depth))) if self.R > 1 else 20.0
        vp = DEC.viterbi(Pm, DEC.for_spacing(R_['trans'], pitch))
        C = localize.classes()
        bd = localize.borders(vp, self.depth, C)
        # the same reading with the dentate spikes seen so far as a prior (sexton/dsblades.py; jobs.DS_BETA)
        ds_bd, ds_path = None, None
        d = self.ds_latest
        if d and d.get('ok') and any(z is not None for z in d.get('zones') or []):
            from sexton import dsblades as DSB
            from .jobs import DS_BETA
            Lp = DSB.prior(d, self.R, {c: i for i, c in enumerate(C)}, pitch, beta=DS_BETA, below_penalty=0.75 * DS_BETA)
            Q = Pm * np.exp(Lp)
            Q = Q / Q.sum(1, keepdims=True)
            ds_path = DEC.viterbi(Q, DEC.for_spacing(R_['trans'], pitch))
            ds_bd = localize.borders(ds_path, self.depth, C)
        # each newly read window is one measurement of each border (its own anatomical-order path); the
        # measurement noise is the spread of the last 20 such measurements (80 um until there are 5)
        with self.lock:
            queue, self.kal_queue = self.kal_queue, []
        Tm = DEC.for_spacing(R_['trans'], pitch)
        for tw, p in sorted(queue, key=lambda x: x[0]):
            bw = localize.borders(DEC.viterbi(p, Tm), self.depth, C)
            for k in KALMAN_KEYS:
                if bw.get(k) is None:
                    continue
                self.kal_meas[k].append(bw[k])
                m = self.kal_meas[k]
                r = float(np.std(m)) if len(m) >= 5 else 80.0
                self.kal[k].step(bw[k], max(15.0, r), tw)
        spread = {k: (round(float(np.std(self.kal_meas[k])), 1) if len(self.kal_meas[k]) >= 5 else None)
                  for k in KALMAN_KEYS}
        dec_bands = []
        i = 0
        while i < len(vp):
            j = i
            while j + 1 < len(vp) and vp[j + 1] == vp[i]:
                j += 1
            c = C[int(vp[i])]
            dec_bands.append({'cls': c, 'short': localize.SHORT.get(c, c), 'first': i, 'last': j,
                              'mean_p': float(Pm[i:j + 1, int(vp[i])].mean())})
            i = j + 1
        snap = {'t_data': round(t_data, 1), 'wall': time.strftime('%H:%M:%S'), 'windows': int(len(idx)),
                'feat_ver': self.feat_ver, 'borders': bd, 'kalman': {k: self.kal[k].state() for k in KALMAN_KEYS},
                'spread': spread, 'mean_conf': float(Pm.max(1).mean()), 'path': [int(x) for x in vp]}
        with self.lock:
            self.latest = {'P': np.round(Pm, 3).tolist(), 'path': [int(x) for x in vp], 'bands': dec_bands,
                           'borders': bd, 'kalman': snap['kalman'], 'spread': spread, 't_data': t_data,
                           'windows': int(len(idx)), 'feat_ver': self.feat_ver, 'mean_conf': snap['mean_conf'],
                           'conf': np.round(Pm.max(1), 3).tolist(), 'ds_borders': ds_bd,
                           'ds_path': None if ds_path is None else [int(x) for x in ds_path]}
            if not self.history or self.history[-1]['windows'] != snap['windows']:
                self.history.append(snap)
                with open(os.path.join(self.dir, 'history.jsonl'), 'a') as f:
                    f.write(json.dumps(snap) + '\n')

    # ------------------------------------------------------------------ control
    def checkpoint(self, depth_um, note=''):
        """A typed manipulator reading. The difference from the last one is a move: the borders' estimates shift by it
        (with 20% + 20 um uncertainty: the brain dimples and the readout is not the tissue), and in 'moving' mode the
        old windows fade."""
        cp = {'wall': time.strftime('%Y-%m-%d %H:%M:%S'), 'depth_um': float(depth_um), 'note': note,
              't_data': round(self.t_data, 1)}
        prev = self.checkpoints[-1]['depth_um'] if self.checkpoints else None
        self.checkpoints.append(cp)
        if prev is not None:
            d = float(depth_um) - prev
            for k in KALMAN_KEYS:
                self.kal[k].move(d, 0.2 * abs(d) + 20.0)
            cp['move_um'] = d
            if abs(d) >= 1.0:  # the dentate spikes seen so far belong to the old position: start the reading again
                with self.lock:
                    self.ds_acc = None
                    self.ds_latest = None
                    self.ds_due = self.t_data + FIRST_S
                self.note('Probe moved %+.0f um: the dentate-spike reading starts again.' % d)
        sent = self.src.send('POST Sexton depth %s um %s' % (depth_um, note)) if self.kind == 'rig' else False
        cp['sent_to_cheetah'] = sent
        with open(os.path.join(self.dir, 'checkpoints.jsonl'), 'a') as f:
            f.write(json.dumps(cp) + '\n')
        return cp

    def stop(self):
        self.stop_flag.set()
        self.src.stop()

    def summary(self):
        s = self.src
        return {'kind': self.kind, 'connected': bool(s.connected), 'paused': s.paused.is_set(), 'speed': s.speed,
                'position_s': round(s.position_s, 1), 'duration_s': s.duration_s, 'error': s.error,
                't_data': round(self.t_data, 1), 'windows': len(self.win_lfp), 'mode': self.mode,
                'bundle': self.bundle.get('title'), 'guard': self.guard, 'dir': self.dir,
                'meta': {k: v for k, v in (s.meta or {}).items() if k != 'channels'},
                'first_at_s': FIRST_S, 'lab_note': getattr(self, 'lab_note', None)}


def lucidify_config(cfg):
    try:
        with open(cfg['lucidify_config'], encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


# ================================================================================================ API
def api_post(app, what, body):
    if what == 'start':
        if app.stream:
            app.stream.stop()
            app.stream = None
        app.stream = Session(app, body)
        return {'ok': True, 'summary': app.stream.summary()}
    s = app.stream
    if s is None:
        return {'error': 'no stream running'}
    if what == 'control':
        a = body.get('action')
        if a == 'pause':
            s.src.paused.set()
        elif a == 'play':
            s.src.paused.clear()
        elif a == 'speed':
            s.src.speed = float(body.get('value', 1.0))
        elif a == 'seek':
            s.src.seek(float(body.get('value', 0.0)))
        elif a == 'mode':
            s.mode = 'moving' if body.get('value') == 'moving' else 'held'
        elif a == 'stop':
            s.stop()
            app.stream = None
            return {'ok': True, 'stopped': True}
        return {'ok': True, 'summary': s.summary()}
    if what == 'checkpoint':
        return {'ok': True, 'checkpoint': s.checkpoint(body.get('depth_um'), body.get('note', ''))}
    if what == 'save':
        return save_live(app, s, body.get('name'))
    return {'error': 'unknown action %s' % what}


def api_get(app, what, q):
    s = app.stream
    if what == 'state':
        if s is None:
            return {'running': False}
        with s.lock:
            latest = s.latest
            hist = list(s.history[-400:])
            slow = s.latest_slow
            slow_hist = list(s.slow_hist[-100:])
        from . import localize
        return {'running': True, 'summary': s.summary(), 'latest': latest,
                'history': [{k: h[k] for k in ('t_data', 'kalman', 'borders', 'mean_conf', 'windows')} for h in hist],
                'rows': [{'channel': r['channel'], 'depth_um': float(d), 'bad': bool(r.get('bad'))}
                         for r, d in zip(s.rows, s.depth)],
                'classes': localize.classes(), 'short': localize.SHORT, 'names': localize.CLASS_LONG,
                'notes': list(s.notes), 'checkpoints': s.checkpoints[-20:], 'slow': slow, 'slow_history': slow_hist,
                'ds': s.ds_latest}
    return {'error': 'unknown'}


def view(app, q):
    """The live rasters (traces min/max, CSD, theta CSD) over the last s seconds, as Lucidify draws them."""
    from scipy import signal
    from sexton import cfg
    from .evidence import csd_map
    s = app.stream
    if s is None:
        return None, None
    secs = float(q.get('s', 4))
    cols = max(50, min(2000, int(q.get('cols', 600))))
    with s.lock:
        k = max(1, int(np.ceil(secs / (WIN_N / FS_LFP))))
        W = list(s.win_lfp[-k:])
    if not W:
        return None, None
    X = np.concatenate(W, axis=1).astype(np.float32) * (cfg.LFP_SCALE * 1e6)
    X = X[:, -int(secs * FS_LFP):]
    X = X - X.mean(1, keepdims=True)
    sos = signal.butter(2, (4.0, 12.0), btype='bandpass', fs=FS_LFP, output='sos')
    Th = signal.sosfiltfilt(sos, X, axis=-1)
    sm = max(1.0, 40.0 / (float(np.median(np.diff(s.depth))) if s.R > 1 else 20.0))
    C1 = np.nan_to_num(csd_map(X, s.depth, s.bad, smooth_rows=sm))
    C2 = np.nan_to_num(csd_map(Th, s.depth, s.bad, smooth_rows=sm))

    def bin_mean(M):
        t = M.shape[1]
        if t <= cols:
            return M
        kk = t // cols
        return M[:, -kk * cols:].reshape(M.shape[0], cols, kk).mean(2)

    def bin_mm(M):
        t = M.shape[1]
        if t <= cols:
            return M, M
        kk = t // cols
        r = M[:, -kk * cols:].reshape(M.shape[0], cols, kk)
        return r.min(2), r.max(2)
    lo, hi = bin_mm(X)
    tr = np.stack([lo, hi], 2)
    c1, c2 = bin_mean(C1), bin_mean(C2)
    rob = lambda a: float(np.percentile(np.abs(a), 99)) if a.size else 1.0  # noqa: E731
    head = {'seconds': X.shape[1] / FS_LFP, 'cols': int(c1.shape[1]), 'n_ch': int(X.shape[0]),
            'scale_traces': rob(X), 'scale_csd': rob(c1), 'scale_theta': rob(c2), 'bad': s.bad.astype(int).tolist()}
    body = tr.astype(np.float32).tobytes() + c1.astype(np.float32).tobytes() + c2.astype(np.float32).tobytes()
    return head, body


def save_live(app, s, name=None):
    """The current live localization into the library, with the session's history beside it."""
    from . import jobs, localize
    with s.lock:
        latest = s.latest
    if not latest:
        return {'error': 'Nothing to save yet: the first localization comes after %.0f s of data.' % FIRST_S}
    C = localize.classes()
    rows = [{'row': i, 'channel': r['channel'], 'depth_um': float(d), 'bad': bool(r.get('bad'))}
            for i, (r, d) in enumerate(zip(s.rows, s.depth))]
    P = np.asarray(latest['P'], float)
    path = np.asarray(latest['path'], int)
    bands = []
    for b in latest['bands']:
        b = dict(b)
        b['name'] = localize.CLASS_LONG.get(b['cls'], b['cls'])
        b['top_um'] = float(s.depth[b['first']])
        b['bottom_um'] = float(s.depth[b['last']])
        b['centre_um'] = float(s.depth[b['first']:b['last'] + 1].mean())
        bands.append(b)
    rid = localize.safe_id((name or ('live_' + os.path.basename(s.dir))) + '_' + time.strftime('%Y%m%d-%H%M%S'))
    loc = {'id': rid, 'name': name or ('Live: ' + os.path.basename(s.dir)), 'created': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'source_path': s.req.get('path') or 'rig', 'kind': 'live-' + s.kind, 'guard': s.guard,
           'probe': {'rows': rows, 'pitch_um': float(np.median(np.diff(s.depth))) if s.R > 1 else 20.0,
                     'settings': s.probe},
           'model': {'bundle': s.bundle['name'], 'title': s.bundle.get('title'), 'members': [os.path.basename(s.member)],
                     'what': 'live reading (fast model), %d windows, %.0f s of data' % (latest['windows'], latest['t_data'])},
           'result': {'classes': C, 'short': localize.SHORT, 'names': localize.CLASS_LONG,
                      'P': latest['P'], 'path': latest['path'], 'argmax': P.argmax(1).tolist(),
                      'agree': [1.0] * s.R, 'entropy': [0.0] * s.R, 'member_calls': [P.argmax(1).tolist()],
                      'bands': bands, 'borders': latest['borders'],
                      'sentence': localize.sentence(bands, latest['borders'], s.depth, rows)},
           'live': {'history': s.history, 'checkpoints': s.checkpoints, 'kalman': latest['kalman'],
                    'session_dir': s.dir},
           'evidence': {}, 'agreement': [], 'timing': {}}
    try:
        from . import evidence
        d = os.path.join(s.dir, 'live_shard')
        loc['evidence'] = evidence.compute(d, unit=s.unit, depth=s.depth)
        loc['agreement'] = evidence.agreement(s.unit, P, s.depth, C)
    except Exception as e:  # noqa: BLE001
        loc['evidence'] = {'error': str(e)}
    jobs.save(app.cfg, loc)
    return {'ok': True, 'id': rid}
