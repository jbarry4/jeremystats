"""Lucidify Beta: a live receiver for the Neuralynx rig.

    python lucidify_live.py            (then open http://127.0.0.1:8770, or use "Start Lucidify Beta.bat")

It takes 64 wide-band CSC channels (30 kHz) from one of two sources and shows them live in a browser page:
  * rig     -- LucidifyBridge.exe running on the rig PC (Cheetah's NetCom stream, re-served over TCP, LCF1 frames)
  * replay  -- a folder of .ncs files played back in real time, looped (for trying things without the rig)

Every 512-sample record block is cut to a 1250 Hz LFP copy (box-average by 8, an 8th-order low-pass at 450 Hz, keep
every 3rd sample), optionally notched at 60/120/180 Hz, and a 4-12 Hz theta copy is filtered alongside it. The page
asks for the last few seconds and gets three panels computed on demand: voltage traces, the CSD raster and the theta
CSD raster. Both CSDs follow Jarvis's StrataScope panels: -(V[i-1] - 2 V[i] + V[i+1]) / h^2, h = the contact pitch in
mm, edge contacts dropped, bad contacts interpolated from their neighbours first, an optional Gaussian smoothing
across contacts, sinks negative (blue on jet). Voltage sign follows Jarvis's reader (invert=True).

Standard library + numpy + scipy. The page binds to 127.0.0.1 only.
"""
import collections
import csv
import datetime as dt
import json
import os
import socket
import struct
import sys
import threading
import time
import glob
import re
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

import numpy as np
from scipy import signal
from scipy.ndimage import gaussian_filter1d

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, "lucidify.json")

FS_RAW = 30000.0
SPR = 512
BOX = 8                 # 30 kHz -> 3750 Hz by block mean (512 / 8 = 64 samples per record)
KEEP = 3                # 3750 Hz -> 1250 Hz
FS = FS_RAW / BOX / KEEP
RING_S = 300            # seconds of 1250 Hz LFP kept in memory (64 x 375000 float32 = 96 MB per copy)
THETA = (4.0, 12.0)     # Jarvis's THETA_BAND
HDR = struct.Struct("<4sBBHIq")
REC = struct.Struct("<QIII")
REC_LEN = 1044
NCS_HEADER = 16384


def now_us_local():
    # Cheetah's convention: microseconds since 1970-01-01 in LOCAL time
    return int((dt.datetime.now() - dt.datetime(1970, 1, 1)).total_seconds() * 1e6)


def load_config():
    cfg = {"rig_host": "132.198.72.150", "rig_port": 5150, "token": "", "n_channels": 64, "pitch_um": 20.0,
           "bad_channels": [59], "invert": True, "notch": True, "replay_folder": "replay_data/excerpt_m2",
           "http_port": 8770}
    try:
        with open(CONFIG) as f:
            cfg.update(json.load(f))
    except FileNotFoundError:
        pass
    return cfg


# ----------------------------------------------------------------------------------------------- signal processing

class Ring:
    def __init__(self, n_ch, n):
        self.a = np.zeros((n_ch, n), np.float32)
        self.n = n
        self.w = 0          # total samples ever written

    def write(self, x):
        k = x.shape[1]
        i = self.w % self.n
        j = min(k, self.n - i)
        self.a[:, i:i + j] = x[:, :j]
        if j < k:
            self.a[:, :k - j] = x[:, j:]
        self.w += k

    def last(self, k):
        k = min(k, self.w, self.n)
        i = self.w % self.n
        if k <= i:
            return self.a[:, i - k:i].copy()
        return np.concatenate([self.a[:, self.n - (k - i):], self.a[:, :i]], axis=1)


class Processor:
    """30 kHz int16 blocks in, 1250 Hz microvolt LFP and theta rings out."""

    def __init__(self, n_ch, notch=True):
        self.n_ch = n_ch
        self.lock = threading.Lock()
        self.notch = notch
        self.reset(1.0)

    def reset(self, uv_per_count, sign=-1.0):
        with self.lock:
            n = self.n_ch
            self.gain = np.full((n, 1), sign * uv_per_count * 1e6, np.float32) if np.isscalar(uv_per_count) else \
                (sign * np.asarray(uv_per_count, np.float32).reshape(n, 1) * 1e6)
            self.sos_lp = signal.butter(8, 450, fs=FS_RAW / BOX, output="sos")
            self.zi_lp = np.zeros((self.sos_lp.shape[0], n, 2))
            sos_n = [signal.tf2sos(*signal.iirnotch(f0, 30, fs=FS)) for f0 in (60.0, 120.0, 180.0)]
            self.sos_notch = np.vstack(sos_n)
            self.zi_notch = np.zeros((self.sos_notch.shape[0], n, 2))
            self.sos_th = signal.butter(2, THETA, btype="band", fs=FS, output="sos")
            self.zi_th = np.zeros((self.sos_th.shape[0], n, 2))
            self.phase = 0
            self.lfp = Ring(n, int(RING_S * FS))
            self.theta = Ring(n, int(RING_S * FS))
            self.blocks = 0
            self.last_ts = 0

    def push(self, block_i16, ts_us):
        """block_i16: [n_ch x 512] int16 counts at 30 kHz."""
        x = block_i16.astype(np.float32) * self.gain
        x = x.reshape(self.n_ch, SPR // BOX, BOX).mean(axis=2)                # 3750 Hz
        y, self.zi_lp = signal.sosfilt(self.sos_lp, x, axis=1, zi=self.zi_lp)
        y = y[:, self.phase::KEEP]                                            # 1250 Hz
        self.phase = (self.phase - x.shape[1]) % KEEP
        if self.notch:
            y, self.zi_notch = signal.sosfilt(self.sos_notch, y, axis=1, zi=self.zi_notch)
        th, self.zi_th = signal.sosfilt(self.sos_th, y, axis=1, zi=self.zi_th)
        with self.lock:
            self.lfp.write(y.astype(np.float32))
            self.theta.write(th.astype(np.float32))
            self.blocks += 1
            self.last_ts = ts_us

    def window(self, seconds):
        k = int(seconds * FS)
        with self.lock:
            return self.lfp.last(k), self.theta.last(k), self.lfp.w


def interpolate_bad(x, bad):
    """Replace bad rows (0-based) by linear interpolation along depth from the nearest good rows."""
    if not bad:
        return x
    n = x.shape[0]
    good = np.array([i for i in range(n) if i not in bad])
    if good.size < 2:
        return x
    x = x.copy()
    for b in bad:
        if b < 0 or b >= n:
            continue
        lo = good[good < b]
        hi = good[good > b]
        if lo.size and hi.size:
            a, c = lo[-1], hi[0]
            w = (b - a) / float(c - a)
            x[b] = (1 - w) * x[a] + w * x[c]
        else:
            x[b] = x[lo[-1]] if lo.size else x[hi[0]]
    return x


def csd(x, pitch_um, smooth):
    """Jarvis csc.compute_csd: -(second difference) / h^2 with h in mm; edges dropped -> [n-2 x t]."""
    h = pitch_um * 1e-3
    c = -(x[:-2] - 2.0 * x[1:-1] + x[2:]) / (h * h)
    if smooth and smooth > 0:
        c = gaussian_filter1d(c, smooth, axis=0, mode="nearest")
    return c


def bin_mean(x, cols):
    t = x.shape[1]
    if t <= cols:
        return x
    k = t // cols
    return x[:, -k * cols:].reshape(x.shape[0], cols, k).mean(axis=2)


def bin_minmax(x, cols):
    t = x.shape[1]
    if t <= cols:
        return x, x
    k = t // cols
    r = x[:, -k * cols:].reshape(x.shape[0], cols, k)
    return r.min(axis=2), r.max(axis=2)


# ----------------------------------------------------------------------------------------------- sources

class Source(threading.Thread):
    daemon = True

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.stop_flag = threading.Event()
        self.connected = False
        self.error = ""
        self.bytes = 0
        self.meta = {}

    def stop(self):
        self.stop_flag.set()


class ReplaySource(Source):
    name = "replay"

    def __init__(self, app, folder):
        super().__init__(app)
        self.folder = folder if os.path.isabs(folder) else os.path.join(HERE, folder)

    def run(self):
        app = self.app
        files = {}
        for p in glob.glob(os.path.join(self.folder, "*.ncs")):
            m = re.match(r"^CSC(\d+)\.ncs$", os.path.basename(p), re.I)
            if m and int(m.group(1)) <= app.n_ch:
                files[int(m.group(1))] = p
        if not files:
            self.error = "no CSCn.ncs files in " + self.folder
            return
        chans = sorted(files)
        bitvolts = []
        for k in chans:
            with open(files[k], "rb") as f:
                head = f.read(NCS_HEADER).split(b"\0", 1)[0].decode("latin-1", "replace")
            m = re.search(r"-ADBitVolts\s+([0-9.eE+-]+)", head)
            bitvolts.append(float(m.group(1)) if m else 9.1552734375e-8)
        self.meta = {"source": "replay", "folder": self.folder, "channels": len(chans)}
        try:
            with open(os.path.join(self.folder, "excerpt.json")) as f:
                self.meta["excerpt"] = json.load(f)
        except Exception:
            pass
        app.begin(np.array(bitvolts), chans)
        fh = {k: open(files[k], "rb") for k in chans}
        for f in fh.values():
            f.seek(NCS_HEADER)
        self.connected = True
        t0 = time.perf_counter()
        i = 0
        block = np.zeros((app.n_ch, SPR), np.int16)
        loops = 0
        while not self.stop_flag.is_set():
            due = t0 + i * SPR / FS_RAW
            wait = due - time.perf_counter()
            if wait > 0:
                time.sleep(min(wait, 0.05))
                continue
            eof = False
            for r, k in enumerate(chans):
                b = fh[k].read(REC_LEN)
                if len(b) < REC_LEN:
                    eof = True
                    break
                block[k - 1] = np.frombuffer(b, "<i2", SPR, 20)
            if eof:
                loops += 1
                self.meta["loops"] = loops
                for f in fh.values():
                    f.seek(NCS_HEADER)
                continue
            self.bytes += REC_LEN * len(chans)
            app.proc.push(block, now_us_local())
            app.note_block(0.0)
            i += 1
        for f in fh.values():
            f.close()
        self.connected = False

    def send(self, line):
        return False


class RigSource(Source):
    """Client of LucidifyBridge.exe (LCF1 frames)."""
    name = "rig"

    def __init__(self, app, host, port, token):
        super().__init__(app)
        self.host, self.port, self.token = host, int(port), token
        self.sock = None
        self.slock = threading.Lock()

    def send(self, line):
        with self.slock:
            if not self.sock:
                return False
            try:
                self.sock.sendall((line.strip() + "\n").encode("utf-8"))
                return True
            except OSError:
                return False

    def run(self):
        while not self.stop_flag.is_set():
            try:
                self.session()
            except (socket.timeout, TimeoutError, ConnectionRefusedError, OSError) as e:
                if isinstance(e, (socket.timeout, TimeoutError, ConnectionRefusedError)) and not self.connected:
                    self.error = ("can't reach the rig bridge at %s:%d (%s). Is it running on the rig, and is this "
                                  "computer on the UVM network? Retrying." % (self.host, self.port, type(e).__name__))
                else:
                    self.error = "%s: %s (retrying)" % (type(e).__name__, e)
            except Exception as e:
                self.error = "%s: %s (retrying)" % (type(e).__name__, e)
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
                raise ConnectionAbortedError("stopped")
            try:
                chunk = self.sock.recv(n - len(buf))
            except socket.timeout:
                continue
            if not chunk:
                raise ConnectionResetError("the bridge closed the connection")
            buf += chunk
        return bytes(buf)

    def session(self):
        app = self.app
        if not self.error:
            self.error = "connecting to %s:%d ..." % (self.host, self.port)
        s = socket.create_connection((self.host, self.port), timeout=5)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8 << 20)
        s.settimeout(1.0)
        with self.slock:
            self.sock = s
        if self.token:
            s.sendall(("AUTH %s\n" % self.token).encode())
        queues = {}
        expect = None
        last_data = time.time()
        while not self.stop_flag.is_set():
            try:
                h = self._recv(HDR.size)
            except socket.timeout:
                continue
            magic, kind, _, chan, n, arrival = HDR.unpack(h)
            if magic != b"LCF1":
                raise ValueError("not a Lucidify bridge (bad frame header)")
            payload = self._recv(n)
            self.bytes += HDR.size + n
            if kind == 3:
                self.meta = json.loads(payload.decode("utf-8", "replace"))
                chans = sorted(int(k[3:]) for k in self.meta.get("channels", {}) if k.upper().startswith("CSC"))
                chans = [c for c in chans if c <= app.n_ch] or list(range(1, app.n_ch + 1))
                bv = []
                for c in range(1, app.n_ch + 1):
                    v = (self.meta.get("channels", {}).get("CSC%d" % c) or {})
                    txt = str(v.get("voltage_conversion") or v.get("ADBitVolts") or "")
                    nums = re.findall(r"[0-9.]+[eE][+-]?\d+|\d+\.\d+", txt)
                    bv.append(float(nums[-1]) if nums else 9.1552734375e-8)
                app.begin(np.array(bv), chans)
                expect = chans
                queues = {c: collections.deque() for c in chans}
                self.connected = True
                self.error = ""
                continue
            if kind == 1 and expect is not None:
                if chan not in queues:
                    continue
                ts, _ch, fs, nv = REC.unpack_from(payload, 0)
                queues[chan].append((ts, np.frombuffer(payload, "<i2", SPR, 20)))
                last_data = time.time()
                self._assemble(queues, expect, arrival)
            elif kind == 2:
                ts = struct.unpack_from("<q", payload, 0)[0]
                text = payload[12:].decode("utf-8", "replace")
                app.on_event(ts, text)
            elif kind == 4:
                app.on_reply(payload.decode("utf-8", "replace"))
            if time.time() - last_data > 10 and expect is not None:
                self.error = "connected, but no data for 10 s (is Cheetah acquiring?)"

    def _assemble(self, queues, chans, arrival):
        half = 0.5 * SPR / FS_RAW * 1e6
        while True:
            heads = [queues[c][0][0] for c in chans if queues[c]]
            if len(heads) < len(chans):
                # one channel missing: wait, unless the others have run far ahead (a dropped record)
                if max(len(q) for q in queues.values()) < 30:
                    return
                newest = max(heads)
                for c in chans:
                    if not queues[c]:
                        queues[c].append((newest, np.zeros(SPR, np.int16)))
                        self.app.gaps += 1
                continue
            tmax = max(heads)
            stale = False
            for c in chans:
                while queues[c] and queues[c][0][0] < tmax - half:
                    queues[c].popleft()
                    self.app.gaps += 1
                    stale = True
            if stale:
                continue
            block = np.zeros((self.app.n_ch, SPR), np.int16)
            for c in chans:
                block[c - 1] = queues[c].popleft()[1]
            lag_ms = (now_us_local() - arrival) / 1000.0
            self.app.proc.push(block, int(tmax))
            self.app.note_block(lag_ms)


# ----------------------------------------------------------------------------------------------- the app

class App:
    def __init__(self):
        self.cfg = load_config()
        self.n_ch = int(self.cfg["n_channels"])
        self.proc = Processor(self.n_ch, notch=bool(self.cfg["notch"]))
        self.bad = set(int(b) - 1 for b in self.cfg.get("bad_channels", []))
        self.src = None
        self.lock = threading.Lock()
        self.events = collections.deque(maxlen=50)
        self.replies = collections.deque(maxlen=20)
        self.checkpoints = []
        self.session_dir = None
        self.gaps = 0
        self.lags = collections.deque(maxlen=600)
        self.started = 0.0
        self.channels = list(range(1, self.n_ch + 1))

    # source callbacks
    def begin(self, bitvolts, chans):
        sign = -1.0 if self.cfg.get("invert", True) else 1.0
        bv = np.full(self.n_ch, 9.1552734375e-8)
        bv[:len(bitvolts)] = bitvolts[:self.n_ch]
        self.proc.reset(bv, sign)
        self.channels = chans
        self.gaps = 0
        self.lags.clear()

    def note_block(self, lag_ms):
        self.lags.append(lag_ms)

    def on_event(self, ts, text):
        self.events.appendleft({"ts_us": ts, "text": text, "local": dt.datetime.now().strftime("%H:%M:%S.%f")[:-3]})
        for cp in reversed(self.checkpoints):
            if cp.get("cheetah_ts_us") is None and cp["text"] == text:
                cp["cheetah_ts_us"] = ts
                self._write_checkpoints()
                break

    def on_reply(self, text):
        self.replies.appendleft({"local": dt.datetime.now().strftime("%H:%M:%S"), "text": text})

    # control
    def activate(self, mode, **kw):
        self.deactivate()
        stamp = dt.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        self.session_dir = os.path.join(HERE, "sessions", stamp + "_" + mode)
        os.makedirs(self.session_dir, exist_ok=True)
        self.checkpoints = []
        self.events.clear()
        if mode == "rig":
            host = kw.get("host") or self.cfg["rig_host"]
            port = int(kw.get("port") or self.cfg["rig_port"])
            self.src = RigSource(self, host, port, self.cfg.get("token", ""))
        else:
            self.src = ReplaySource(self, kw.get("folder") or self.cfg["replay_folder"])
        self.started = time.time()
        self.src.start()

    def deactivate(self):
        if self.src:
            self.src.stop()
            self.src.join(timeout=3)
            self.src = None

    def checkpoint(self, depth, note):
        text = "Lucidify depth %s um" % str(depth).strip()
        if note:
            text += " " + note.strip().replace('"', "'")
        text = text[:127]
        sent = bool(self.src and self.src.send("POST " + text))
        with self.proc.lock:
            data_ts = self.proc.last_ts
        cp = {"local_time": dt.datetime.now().isoformat(timespec="milliseconds"), "depth_um": depth, "note": note,
              "text": text, "sent_to_cheetah": sent, "data_ts_us": data_ts, "cheetah_ts_us": None}
        self.checkpoints.append(cp)
        self._write_checkpoints()
        return cp

    def _write_checkpoints(self):
        if not self.session_dir:
            return
        p = os.path.join(self.session_dir, "checkpoints.csv")
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["local_time", "depth_um", "note", "text", "sent_to_cheetah",
                                              "data_ts_us", "cheetah_ts_us"])
            w.writeheader()
            w.writerows(self.checkpoints)

    def save(self, seconds):
        lfp, th, _ = self.proc.window(seconds)
        p = os.path.join(self.session_dir or HERE, "snapshot_%s.npz" % dt.datetime.now().strftime("%H-%M-%S"))
        np.savez(p, lfp_uv=lfp, fs=FS, channels=np.array(self.channels), bad=np.array(sorted(self.bad)) + 1,
                 pitch_um=self.cfg["pitch_um"], last_ts_us=self.proc.last_ts,
                 checkpoints=json.dumps(self.checkpoints))
        return p

    def status(self):
        s = self.src
        lags = sorted(self.lags)
        up = time.time() - self.started if s else 0
        meta = dict(s.meta) if s else {}
        meta.pop("channels", None)
        return {
            "active": bool(s), "mode": s.name if s else None, "connected": bool(s and s.connected),
            "error": s.error if s else "", "uptime_s": round(up, 1),
            "MB_per_s": round((s.bytes / up / 1e6) if s and up > 0 else 0, 2),
            "seconds_buffered": round(min(self.proc.lfp.w, self.proc.lfp.n) / FS, 1),
            "blocks": self.proc.blocks, "gaps": self.gaps,
            "lag_ms_median": round(lags[len(lags) // 2], 1) if lags else None,
            "meta": meta, "events": list(self.events)[:12], "replies": list(self.replies)[:5],
            "checkpoints": self.checkpoints[-12:], "bad": sorted(b + 1 for b in self.bad),
            "notch": self.proc.notch, "pitch_um": self.cfg["pitch_um"], "fs": FS,
            "session_dir": self.session_dir, "rig": "%s:%s" % (self.cfg["rig_host"], self.cfg["rig_port"]),
            "replay_folder": self.cfg["replay_folder"],
        }

    def view(self, seconds, cols, smooth, tsmooth):
        lfp, th, w = self.proc.window(seconds)
        n = lfp.shape[1]
        if n < 8:
            return None
        bad = sorted(self.bad)
        lfp_i = interpolate_bad(lfp, bad)
        th_i = interpolate_bad(th, bad)
        lfp_i -= lfp_i.mean(axis=1, keepdims=True)           # per-channel offset off, for the traces
        pitch = float(self.cfg["pitch_um"])
        c1 = bin_mean(csd(lfp_i, pitch, smooth), cols)
        c2 = bin_mean(csd(th_i, pitch, tsmooth), cols)
        lo, hi = bin_minmax(lfp_i, cols)
        tr = np.stack([lo, hi], axis=2)                       # [n_ch x cols x 2]
        rob = lambda a: float(np.percentile(np.abs(a), 99)) if a.size else 1.0
        head = {"seconds": n / FS, "cols": int(c1.shape[1]), "n_ch": int(lfp.shape[0]), "csd_rows": int(c1.shape[0]),
                "scale_traces": rob(lfp_i), "scale_csd": rob(c1), "scale_theta": rob(c2),
                "units_csd": "uV/mm^2 (Jarvis's 'uA/mm3')", "bad": [b + 1 for b in bad], "written": int(w)}
        body = tr.astype(np.float32).tobytes() + c1.astype(np.float32).tobytes() + c2.astype(np.float32).tobytes()
        return head, body


APP = App()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj).encode(), "application/json")

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path in ("/", "/index.html"):
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                return self._send(200, f.read(), "text/html; charset=utf-8")
        if u.path == "/api/status":
            return self._json(APP.status())
        if u.path == "/api/view":
            r = APP.view(float(q.get("s", 4)), max(50, min(2000, int(q.get("cols", 600)))),
                         float(q.get("smooth", 0)), float(q.get("tsmooth", 1)))
            if r is None:
                return self._send(204, b"", "application/octet-stream")
            head, body = r
            hb = json.dumps(head).encode()
            return self._send(200, struct.pack("<I", len(hb)) + hb + body, "application/octet-stream")
        self._send(404, b"not found", "text/plain")

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            body = {}
        p = urlparse(self.path).path
        try:
            if p == "/api/activate":
                APP.activate(body.get("mode", "replay"), host=body.get("host"), port=body.get("port"),
                             folder=body.get("folder"))
            elif p == "/api/deactivate":
                APP.deactivate()
            elif p == "/api/bad":
                ch = int(body["ch"]) - 1
                APP.bad.symmetric_difference_update({ch})
            elif p == "/api/notch":
                APP.proc.notch = bool(body.get("on"))
            elif p == "/api/checkpoint":
                return self._json(APP.checkpoint(body.get("depth", ""), body.get("note", "")))
            elif p == "/api/save":
                return self._json({"saved": APP.save(float(body.get("seconds", 60)))})
            else:
                return self._send(404, b"not found", "text/plain")
        except Exception as e:
            return self._json({"error": "%s: %s" % (type(e).__name__, e)}, 400)
        self._json(APP.status())


def main():
    try:
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
    except Exception:
        pass
    port = int(APP.cfg.get("http_port", 8770))
    class Server(ThreadingHTTPServer):
        allow_reuse_address = False      # on Windows reuse would let two servers share the port silently
        daemon_threads = True
    try:
        srv = Server(("127.0.0.1", port), Handler)
    except OSError:
        sys.exit("port %d is already in use: Lucidify Beta is probably running already (or set http_port in "
                 "lucidify.json)" % port)
    print("Lucidify Beta on http://127.0.0.1:%d   (Ctrl+C to quit)" % port)
    if "--replay" in sys.argv:
        APP.activate("replay")
    elif "--rig" in sys.argv:
        APP.activate("rig")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    APP.deactivate()


if __name__ == "__main__":
    main()
