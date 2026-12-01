# -*- coding: utf-8 -*-
"""Two writers of the end-of-day report at once.

    python tools/check_dayreport_race.py

Homebarry, 2026-11-27 18:00:12: "dayreport.write: [WinError 2] The system
cannot find the file specified: '...stamps@home-14fe.json.tmp' -> '...
stamps@home-14fe.json'". Every writer used the same "<file>.tmp", so when
two wrote at once the second one's rename found its scratch file already
renamed by the first. Two writers are ordinary: the report loop and the
Errors view's "write it now" in one server, a second Jarvis on the same
computer, or any script that imports backend.app and runs past the loop's
first 90 s.

1. A second writer runs to the end between the first one writing its
   stamps and renaming them. Both must finish, nothing is filed as a fault,
   and no scratch file is left behind.
2. Windows refuses one rename (something has the report open for a
   moment). The write is tried again, not filed as a fault.

Writes only to a temp folder. `git add` (STORE._stage) and the error log
are stubbed, so nothing under GUI_logs changes.
"""
import glob
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
sys.path.insert(0, APP)
# A test process: no report loop, no warm-up threads, records marked test.
os.environ.setdefault("BARRY_HARNESS_SERVER", "1")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                        # noqa: BLE001
    pass

FAILS = []
DAY = "2026-01-02"


def check(what, ok, note=""):
    print(("  ok   " if ok else "  FAIL ") + what
          + ("   [%s]" % note if note and not ok else ""))
    if not ok:
        FAILS.append(what)


def main():
    from backend import app as A
    tmp = tempfile.mkdtemp(prefix="dayreport-race-")
    real_replace = os.replace
    saved = {"REPORTS_DIR": A.REPORTS_DIR, "_own_day": A._own_day}
    real_stage = A.STORE._stage
    real_err = A.STORE.record_error
    logged = []
    A.REPORTS_DIR = tmp
    A._own_day = lambda log, day: []
    A.STORE._stage = lambda path: None
    A.STORE.record_error = lambda *a, **k: logged.append(
        "%s: %s" % (a[0], a[1] if len(a) > 1 else ""))
    try:
        stamps = A._dayreport_stamps_path()
        report = os.path.join(tmp, "%s@" % DAY)

        print("1. a second writer finishes inside the first one's write")
        got = {}

        def interleave(src, dst):
            if dst == stamps and "inner" not in got:
                got["inner"] = None          # the inner one goes straight through
                got["inner"] = A._dayreport_write(DAY, force=True)
            return real_replace(src, dst)

        os.replace = interleave
        try:
            got["outer"] = A._dayreport_write(DAY, force=True)
        finally:
            os.replace = real_replace
        check("the second writer finished",
              bool((got.get("inner") or {}).get("written")),
              got.get("inner"))
        check("the first writer finished too",
              bool((got.get("outer") or {}).get("written")),
              (got.get("outer") or {}).get("error"))
        check("nothing was filed as a fault", not logged, "; ".join(logged))
        try:
            with open(stamps, "r", encoding="utf-8") as fh:
                have = json.load(fh)
        except (OSError, ValueError) as exc:
            have = {"error": str(exc)}
        check("the stamps file holds the day", DAY in have, have)
        check("the report is there",
              len(glob.glob(report + "*.txt")) == 1,
              os.listdir(tmp))
        left = [n for n in os.listdir(tmp) if n.endswith(".tmp")]
        check("no scratch file is left behind", not left, left)

        print("2. Windows refuses one rename")
        del logged[:]
        refused = {}

        def refuse_once(src, dst):
            if dst.endswith(".txt") and not refused:
                refused["at"] = dst
                raise PermissionError(
                    13, "The process cannot access the file because it is "
                        "being used by another process", dst)
            return real_replace(src, dst)

        os.replace = refuse_once
        try:
            out = A._dayreport_write(DAY, force=True)
        finally:
            os.replace = real_replace
        check("the refusal happened", bool(refused))
        check("the report was still written", bool(out.get("written")),
              out.get("error"))
        check("and nothing was filed as a fault", not logged,
              "; ".join(logged))
        left = [n for n in os.listdir(tmp) if n.endswith(".tmp")]
        check("no scratch file is left behind", not left, left)
    finally:
        os.replace = real_replace
        A.REPORTS_DIR = saved["REPORTS_DIR"]
        A._own_day = saved["_own_day"]
        A.STORE._stage = real_stage
        A.STORE.record_error = real_err
        shutil.rmtree(tmp, ignore_errors=True)

    print("")
    if FAILS:
        print("%d check(s) FAILED" % len(FAILS))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
