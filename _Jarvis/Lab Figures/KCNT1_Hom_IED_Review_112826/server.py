"""The KCNT1 Hom IED review: a small local web page, separate from Jarvis.

  python server.py            then open http://127.0.0.1:8765  (start_review.bat does both)

Serves this folder and keeps your calls in decisions.json beside it (every save also leaves the previous file as
decisions.prev.json). Listens on this computer only (127.0.0.1); nothing leaves the machine.
"""
import http.server
import json
import os
import shutil
import socketserver
import time
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("IED_REVIEW_PORT", "8765"))
# Two kinds of saved choices: your IED calls (decisions.json) and, since 2026-11-28, your band for each recording
# (bands.json, from bands.html). Each save leaves the previous file as <name>.prev.json.
STORES = {"/api/decisions": os.path.join(HERE, "decisions.json"), "/api/bands": os.path.join(HERE, "bands.json"),
          "/api/sep2": os.path.join(HERE, "sep2.json"), "/api/stories": os.path.join(HERE, "stories_pick.json"),
          "/api/sep": os.path.join(HERE, "sep.json")}   # DS1/DS2 separation check with contact 43 filled (sep.html)


def store_of(path):
    return next((f for p, f in STORES.items() if path.startswith(p)), None)


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=HERE, **k)

    def log_message(self, *a):
        pass

    def do_GET(self):
        f = store_of(self.path)
        if f:
            body = open(f, "rb").read() if os.path.isfile(f) else b"{}"
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def do_POST(self):
        f = store_of(self.path)
        if not f:
            self.send_error(404)
            return
        n = int(self.headers.get("Content-Length") or 0)
        data = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        if os.path.isfile(f):
            shutil.copy2(f, f[:-5] + ".prev.json")
        data["_saved"] = time.strftime("%Y-%m-%d %H:%M:%S")
        tmp = f + ".part"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1)
        os.replace(tmp, f)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"ok": true}')


if __name__ == "__main__":
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", PORT), Handler) as srv:
        url = "http://127.0.0.1:%d" % PORT
        print("KCNT1 Hom IED review at", url, "(Ctrl+C to stop); saves to", ", ".join(STORES.values()), flush=True)
        if os.environ.get("IED_REVIEW_NO_BROWSER") != "1":
            webbrowser.open(url)
        srv.serve_forever()
