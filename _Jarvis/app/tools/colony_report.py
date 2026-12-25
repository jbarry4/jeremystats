# -*- coding: utf-8 -*-
"""The weekly colony report, built and emailed with no server and no page
(asked 2026-12-14; backend/colonyreport.py says what is in it).

    python tools/colony_report.py              build it, email the colony list
    python tools/colony_report.py --test       build it, email the test list
    python tools/colony_report.py --id ID      email a report already built
    python tools/colony_report.py --dry        build it and print the text only

The colony list is "colony" in %LOCALAPPDATA%\\Jarvis\\weekly\\mail.json, or
"lab" when there is none. Each run adds a line to
%LOCALAPPDATA%\\Jarvis\\colony\\report.log. It never commits.
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                        # noqa: BLE001
    pass

from backend import (colonyreport, device as devicemod, profile as profilemod,  # noqa: E402
                     shards, softmouse, store, vos, weekly)
from backend.paths import LOGS_DIR  # noqa: E402

LOG = os.path.join(colonyreport.HOME, "report.log")


def log(text):
    line = "%s  %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), text)
    print(line, flush=True)
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def wire():
    """Which computer, for the report and for each sync's record."""
    st = store.Store(LOGS_DIR, auto_stage=False)
    prof = profilemod.Profile(LOGS_DIR, st)
    st.profile = prof
    dev = devicemod.Device(LOGS_DIR, st)
    st.device = dev
    try:
        machine = (dev.get(prof) or {}).get("name") or shards.machine_id()
    except Exception:                                    # noqa: BLE001
        machine = shards.machine_id()
    vos.WHO["fn"] = softmouse.WHO["fn"] = lambda: ("Jarvis (colony report)", machine)
    return machine


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="email only the test list")
    ap.add_argument("--id", default="", help="email this report instead of building a new one")
    ap.add_argument("--dry", action="store_true", help="build it and print it; send nothing")
    a = ap.parse_args()

    if not a.dry:
        ok, words = weekly.check_mailer()
        if not ok:
            log("not sent: " + words)
            return 1
    machine = wire()
    if a.id:
        rep = colonyreport.load(a.id)
        log("emailing colony report %s" % a.id)
    else:
        log("building the colony report")
        rep = colonyreport.build(say=lambda t: print("..", t, flush=True), machine=machine)
        n, new = colonyreport._counts(rep)
        log("built %s: %d to do, %d new" % (rep["id"], n, new))
    if a.dry:
        print(colonyreport.as_text(rep))
        return 0
    who = "test" if a.test else "colony"
    try:
        got, to = colonyreport.send(rep, who)
    except Exception as e:                               # noqa: BLE001
        log("not sent to the %s list: %s" % (who, e))
        return 1
    log("sent to the %s list (%d), %s more allowed today" % (who, len(to), got.get("quota")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
