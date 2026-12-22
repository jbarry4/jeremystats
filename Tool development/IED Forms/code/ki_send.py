"""Send the IED-state report through Jarvis Mailer (mailer/Code.js).

  python ki_send.py --to <address> --subject "..." --text body.txt [--html body.html] [file1.pdf file2.pdf]

With files, they go as `attachments`, which only a mailer deployed with that field can send (the deployed one, as of
12-18, cannot). Without files: a plain text/html email, which every deployed mailer sends.
Uses Jarvis's own mail settings (backend/weekly.mail_config: the mailer's URL and secret on this computer). The mailer
itself only sends to addresses on its allowed list.
"""
import argparse
import base64
import json
import os
import sys
import urllib.request

APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
sys.path.insert(0, APP)
from backend import weekly  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--to", required=True)
ap.add_argument("--subject", required=True)
ap.add_argument("--text", required=True)
ap.add_argument("--html")
ap.add_argument("files", nargs="*")
a = ap.parse_args()
cfg = weekly.mail_config()
if not cfg.get("url") or not cfg.get("secret"):
    sys.exit("no mailer is set up on this computer")
atts = []
for f in a.files:
    with open(f, "rb") as fh:
        atts.append({"name": os.path.basename(f), "type": "application/pdf",
                     "b64": base64.b64encode(fh.read()).decode("ascii")})
body = {"kind": "weekly_email", "secret": cfg["secret"], "to": [a.to], "subject": a.subject,
        "text": open(a.text, encoding="utf-8").read(),
        "html": open(a.html, encoding="utf-8").read() if a.html else ""}
if atts:
    print("attachments: %s (%.1f MB)" % (", ".join(x["name"] for x in atts),
                                         sum(len(x["b64"]) * 3 / 4 for x in atts) / 1e6))
    body["attachments"] = atts
req = urllib.request.Request(cfg["url"], data=json.dumps(body).encode("utf-8"),
                             headers={"Content-Type": "text/plain;charset=utf-8"})
with urllib.request.urlopen(req, timeout=300) as r:
    got = json.loads(r.read().decode("utf-8", "replace"))
print({k: v for k, v in got.items() if k != "secret"})
sys.exit(0 if got.get("ok") else 1)
