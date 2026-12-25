"""Read the sealed click/keystroke trail. Needs the private key on netfiles.

    python tools/trail_read.py                          # this machine's log, every day
    python tools/trail_read.py --day 2026-11-09         # one day
    python tools/trail_read.py --cloud --machine LCOM549913 --since 2026-11-09 --until 2026-11-10
    python tools/trail_read.py --day 2026-12-14 --json  # one JSON line per event

Local reads GUI_logs/activity/*.jsonl; --cloud reads the activity table, so
every machine's trail is there. See backend/trail.py.
"""
import argparse
import glob
import json
import os
import sys
from datetime import datetime, timedelta

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
from backend import trail  # noqa: E402


def local_rows(day):
    pat = os.path.join(APP, "GUI_logs", "activity", (day or "*") + "@*.jsonl")
    for fn in sorted(glob.glob(pat)):
        with open(fn, encoding="utf-8") as fh:
            for ln in fh:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if r.get("action") == trail.ACTION:
                    yield r


def cloud_rows(machine, since, until):
    from backend import cloud
    c = cloud.Cloud(os.path.join(APP, "GUI_logs"))
    q = ["action=eq.%s" % trail.ACTION, "order=at.asc"]
    if machine:
        q.append("machine=ilike.*%s*" % machine)
    if since:
        q.append("at=gte.%s" % since)
    if until:
        q.append("at=lt.%s" % until)
    for r in c.select("activity", query="&".join(q), limit=100000) or []:
        yield {"at": r.get("at"), "user": r.get("git_user"), "machine": r.get("machine"),
               "view": r.get("view"), "detail": r.get("detail")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--day")
    ap.add_argument("--cloud", action="store_true")
    ap.add_argument("--machine")
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--key", default=trail.NETFILES_KEY)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    sk = trail.read_private(a.key)
    if a.cloud:
        until = a.until or (a.day and (datetime.fromisoformat(a.day) + timedelta(days=1)).date().isoformat())
        rows = cloud_rows(a.machine, a.since or a.day, until)
    else:
        rows = local_rows(a.day)
    bad = 0
    for r in rows:
        try:
            events = trail.open_sealed(r["detail"], sk)
        except (ValueError, KeyError):
            bad += 1
            continue
        start = datetime.fromisoformat(str(r["at"]).replace("Z", "+00:00"))
        for e in events:
            when = start + timedelta(milliseconds=e.get("t") or 0)
            if a.json:
                print(json.dumps(dict(e, at=when.isoformat(), user=r.get("user"), machine=r.get("machine"))))
                continue
            el = e.get("el") or {}
            what = el.get("text") or el.get("id") or el.get("cls") or el.get("tag") or ""
            extra = e.get("key") or (e.get("val") if e.get("val") is not None else "")
            if e.get("n"):
                extra = "%s keys" % e["n"]
            print("%s  %-16s %-14s %-5s %-12s %s  %s" % (
                when.astimezone().strftime("%Y-%m-%d %H:%M:%S"), (r.get("user") or "")[:16],
                (r.get("machine") or "")[:14], e.get("k"), (e.get("view") or "")[:12], what, extra))
    if bad:
        print("(%d batch(es) were sealed to a different key or altered, skipped)" % bad, file=sys.stderr)


if __name__ == "__main__":
    main()
