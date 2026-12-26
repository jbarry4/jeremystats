"""Loopback-only desktop app. The same incremental reader powers imports and live updates."""
import argparse
import copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from types import SimpleNamespace
import webbrowser

from localize import DEFAULT, HERE, analyze, readers, FS, SAMPLES, np


class Growing:
    """Follow the next complete sample after connecting. Never modify an acquisition."""
    def __init__(self, cancel, connected=None):
        self.cancel = cancel
        self.ids = None
        self.connected = connected

    @staticmethod
    def open_binary(det, probe):
        return SimpleNamespace(fs=probe["fs"], rows=readers.probe_rows(probe["n_channels"], probe),
                               uv=probe["uv_per_count"], file=Path(det["path"]), close=lambda: None)

    def edge(self, reader):
        if hasattr(reader,"receiver"):
            reader.connect()
            return 0
        if hasattr(reader, "file"):
            stats = [reader.file.stat()]
            end = stats[0].st_size // (2*len(reader.rows))
        else:
            stats = [os.stat(p) for p in reader.paths]
            nlx = reader.nlx
            end = min((max(0,s.st_size-nlx.HEADER_BYTES)//nlx.RECORD_DTYPE.itemsize)
                      * nlx.SAMPLES_PER_RECORD for s in stats)
        ids = [(s.st_dev,s.st_ino) for s in stats]
        if self.ids is not None and (self.ids != ids or end < self.last):
            raise ValueError("Acquisition restarted or truncated. Reconnect from the current position.")
        self.last, self.ids = end, ids
        return end

    def ready(self, reader, a, n):
        if hasattr(reader,"receiver"):
            ready=reader.ready(self.cancel,n)
            if ready and self.connected:
                self.connected()
                self.connected=None
            return ready
        if self.connected:
            self.connected()
            self.connected = None
        while not self.cancel.is_set():
            if self.edge(reader) >= a+n:
                return True
            self.cancel.wait(.25)
        return False

    def read(self, reader, a, n):
        if not hasattr(reader, "file"):
            return reader.read(a, a+n)
        width = len(reader.rows)
        with reader.file.open("rb") as f:
            f.seek(a*width*2)
            x = np.fromfile(f, dtype="<i2", count=n*width)
        if len(x) != n*width:
            raise ValueError("Truncated frame")
        order = [r["channel"]-1 for r in reader.rows]
        return x.reshape(n, width).T[order].astype("f") * (reader.uv*1.e-6)


class Session:
    def __init__(self):
        self.lock = threading.Lock()
        self.cancel = threading.Event()
        self.state = dict(phase="idle", windows=0)
        self.worker = None

    def snapshot(self):
        with self.lock:
            return self.state.copy()

    def stop(self):
        self.cancel.set()
        if self.worker:
            self.worker.join(5)
            if self.worker.is_alive():
                raise ValueError("Waiting for the current input read to finish")

    def start(self, req):
        self.stop()
        live = req.get("live") is True
        rig=req.get("rig") is True
        if rig and not live:
            raise ValueError("Lucidify bridge is a live source")
        src = None if rig else Path(req["path"].strip().strip('"'))
        if not rig and (not src.is_absolute() or str(src).startswith(("\\\\", "//"))):
            raise ValueError("Choose a local recording on this computer")
        if req.get("awake") is not True:
            raise ValueError("Confirm the awake mouse control before running")
        a = SimpleNamespace(input=src,rig=rig, new_awake_control=True, cells=req.get("cells") is True,
                            span=req.get("span") is True, pairs=req.get("pairs") is True,
                            survey=req.get("survey") is True, spectral=req.get("spectral") is True,
                            multiunit=req.get("multiunit") is True,
                            blocks=int(req.get("blocks",4)),
                            channels=int(req["channels"]), fs=float(req["fs"]), scale=float(req["scale"]),
                            pitch=float(req["pitch"]), reverse=req.get("reverse") is True,
                            bad=[int(x) for x in req["bad"].replace(",", " ").split()],
                            start=float(req["start"]), models=DEFAULT)
        self.cancel = threading.Event()
        with self.lock:
            self.state = dict(phase="loading", windows=0, session=os.urandom(6).hex())
        self.worker = threading.Thread(target=self.process, args=(a,live), daemon=True)
        self.worker.start()

    def process(self, a, live):
        def update(result, windows):
            with self.lock:
                self.state.update(phase="following" if live else "reading", windows=windows)
                if result:
                    self.state["reading"] = copy.deepcopy(result)
            return not self.cancel.is_set()
        try:
            def connected():
                with self.lock:
                    self.state["connected"] = True
            feed = Growing(self.cancel, connected) if live else None
            if live:
                update(None,0)
            analyze(a, update, feed)
            with self.lock:
                self.state.update(phase="stopped" if self.cancel.is_set() else "complete")
        except Exception as e:
            with self.lock:
                self.state.update(phase="error", error=str(e))


class App(BaseHTTPRequestHandler):
    def reply(self, body, status=200, media="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, allow_nan=False).encode("utf8")
        self.send_response(status)
        self.send_header("Content-Type", media+"; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            return self.reply({}, 403)
        if self.path == "/":
            return self.reply(self.server.page, 200, "text/html")
        if self.path == "/Label%20audit.html":
            return self.reply((HERE/"Label audit.html").read_bytes(),200,"text/html")
        if self.path == "/state":
            return self.reply(self.server.session.snapshot())
        self.reply({},404)

    def do_POST(self):
        if (self.headers.get("Host") != self.server.host
                or self.headers.get("Origin") != "http://"+self.server.host
                or self.headers.get_content_type() != "application/json"):
            return self.reply({},403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size < 8192:
                raise ValueError("Missing settings")
            req = json.loads(self.rfile.read(size))
            with self.server.changes:
                if self.path == "/browse":
                    mode = "folder" if req.get("folder") else "file"
                    proc = subprocess.run([sys.executable, "-B", str(HERE/"choose.py"), mode],
                                          capture_output=True, check=True)
                    return self.reply(dict(path=proc.stdout.decode("utf8").strip()))
                if self.path == "/start":
                    self.server.session.start(req)
                elif self.path == "/stop":
                    self.server.session.stop()
                else:
                    return self.reply({},404)
            self.reply(self.server.session.snapshot())
        except Exception as e:
            self.reply(dict(error=str(e)),400)

    def log_message(self,*args):
        pass


def serve(port=0):
    server = ThreadingHTTPServer(("127.0.0.1", port), App)
    server.host = "127.0.0.1:"+str(server.server_port)
    server.session = Session()
    server.changes = threading.Lock()
    html = (HERE/"Sexton v4.html").read_text(encoding="utf8")
    html = html.replace("default-src 'none';", "default-src 'none'; connect-src 'self';")
    server.page = html.replace("<!--STUDIO-->", (HERE/"controls.html").read_text(encoding="utf8")).encode("utf8")
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--port", default=0, type=int)
    args = parser.parse_args()
    with serve(args.port) as server:
        print("Sexton v4    http://"+server.host, flush=True)
        if args.open:
            webbrowser.open("http://"+server.host)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            server.session.stop()
