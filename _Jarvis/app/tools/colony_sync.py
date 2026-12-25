# -*- coding: utf-8 -*-
"""Jarvis's daily colony sync, with no server and no page (asked 2026-12-11).

VOS -> the Lab Operations schedule (a row for every mouse on a card,
RETIRED for mice off the cards), then SoftMouse -> the schedule (genotypes).
The same syncs as Misc's buttons, under the same rules: a batch big enough
to look like a broken read (vos.AUTO_RETIRE_MAX, softmouse.AUTO_OVERWRITE_MAX)
waits for a person, and the weekly report says so.

    python tools/colony_sync.py          run both now
    powershell -File tools/colony_sync.ps1 -Register    every day at 07:30

Each run adds a line to %LOCALAPPDATA%\\Jarvis\\colony_sync.log. Each sync
keeps its record in Colony Management/<source> Exports/Jarvis/syncs.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                        # noqa: BLE001
    pass

from backend import (device as devicemod, profile as profilemod,  # noqa: E402
                     shards, softmouse, store, vos, weekly)
from backend.paths import LOGS_DIR  # noqa: E402

LOG = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                   "Jarvis", "colony_sync.log")


def log(text):
    line = "%s  %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), text)
    print(line, flush=True)
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def wire():
    """Who and which computer, for each sync's record."""
    st = store.Store(LOGS_DIR, auto_stage=False)
    prof = profilemod.Profile(LOGS_DIR, st)
    st.profile = prof
    dev = devicemod.Device(LOGS_DIR, st)
    st.device = dev

    def who():
        try:
            machine = (dev.get(prof) or {}).get("name") or shards.machine_id()
        except Exception:                                # noqa: BLE001
            machine = shards.machine_id()
        return "Jarvis (daily)", machine
    vos.WHO["fn"] = who
    softmouse.WHO["fn"] = who


SNAPS = os.path.join(os.path.dirname(LOG), "schedule_snapshots")
NETFILES_SNAPS = r"\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Lab Operations schedule snapshots"


def snapshot():
    """The Lab Operations schedule as it stood this morning, before Jarvis's
    syncs touch it (asked 2026-12-14, for record keeping). One CSV a day,
    kept on this computer only: it carries genotypes and the repo is public."""
    text, why = weekly.read_sheet()
    if text is None:
        log("schedule snapshot: could not read the sheet: %s" % why)
        return 1
    name = "Lab Operations schedule %s.csv" % time.strftime("%Y-%m-%d")
    bad = 0
    for where in (SNAPS, NETFILES_SNAPS):         # this computer, then netfiles
        try:
            os.makedirs(where, exist_ok=True)
            p = os.path.join(where, name)
            if os.path.exists(p):
                continue                        # today's is kept; the first one wins
            with open(p + ".tmp", "w", encoding="utf-8", newline="") as fh:
                fh.write(text)
            os.replace(p + ".tmp", p)
            log("schedule snapshot: %s in %s (%d rows)" % (name, where, text.count("\n")))
        except OSError as e:
            bad = 1
            log("schedule snapshot: could not write to %s: %s" % (where, e))
    return bad


def main():
    wire()
    bad = snapshot()
    for name, mod in (("VOS", vos), ("SoftMouse", softmouse)):
        ran, err = weekly._run_sync(mod)
        if not ran:
            bad += 1
            log("%s: not synced: %s" % (name, (err or "").replace("|", " ")))
        elif mod.HOLD.get("preview"):
            bad += 1
            log("%s: held for a person (too many changes at once); see the weekly report" % name)
        else:
            res = (vos._read(mod.STATUS, {}).get("last_sync") or {}).get("result") or {}
            if mod is vos:
                log("VOS: synced, %d added, %d retired" % (len(res.get("added") or []),
                                                          len(res.get("newlyRetired") or [])))
            else:
                log("SoftMouse: synced, %d change(s)" % len(res.get("changes") or []))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
