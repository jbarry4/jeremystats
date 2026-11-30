# -*- coding: utf-8 -*-
"""A day the computer was off at six, and off all the next day, still gets
its end-of-day report.

    python tools/check_dayreport_backfill.py

Rainberry, 2026-11-27: a braces/profile fault at 14:00 local. Jarvis was
closed before six, stayed closed on 11-28, and next started on 11-29 at
19:16. That start-up wrote 11-28 ("yesterday") and 11-29 ("today"), but
never 11-27: the report loop only ever looked at yesterday and today. The
fault reached nobody's report.

The loop is run once with the clock at 19:30 two days after a day with a
fault (the Rain case):

1. The missed day's report is written, and it counts the fault.
2. Yesterday and today are written as before.
3. A day in the window with no records of this computer's gets no report
   (no records means Jarvis did not run that day).
4. A day older than the week gets no report.
5. A second tick writes nothing: every stamp is up to date.

Writes only to a temp folder. `git add` (STORE._stage) and the error log
are stubbed, so nothing under GUI_logs changes.
"""
import datetime
import json
import os
import shutil
import sys
import tempfile
import types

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
NOW = datetime.datetime(2026, 1, 9, 19, 30, 0)
MISSED = "2026-01-07"       # fault, then off at six and all of 01-08
QUIET = "2026-01-05"        # no records at all
OLD = "2026-01-01"          # records, but more than a week back
YDAY = "2026-01-08"
TODAY = "2026-01-09"


def check(what, ok, note=""):
    print(("  ok   " if ok else "  FAIL ") + what
          + ("   [%s]" % note if note and not ok else ""))
    if not ok:
        FAILS.append(what)


def _put(log, day, rec):
    path = log.path(day)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")


def main():
    from backend import app as A
    from backend import shards

    class Clock(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW

    tmp = tempfile.mkdtemp(prefix="dayreport-backfill-")
    reports = os.path.join(tmp, "error_reports")
    saved = {"REPORTS_DIR": A.REPORTS_DIR, "datetime": A.datetime,
             "error_log": A.STORE.error_log,
             "activity_log": A.STORE.activity_log,
             "_stage": A.STORE._stage, "record_error": A.STORE.record_error,
             "_dayreport_put": A._dayreport_put}
    logged, written = [], []
    real_put = A._dayreport_put

    def counting_put(path, text, newline=None):
        if path.endswith(".txt"):
            written.append(os.path.basename(path)[:10])
        return real_put(path, text, newline=newline)

    A.REPORTS_DIR = reports
    A.datetime = types.SimpleNamespace(
        datetime=Clock, date=datetime.date, timedelta=datetime.timedelta)
    A.STORE.error_log = shards.DayLog(os.path.join(tmp, "errors"), A.STORE)
    A.STORE.activity_log = shards.DayLog(os.path.join(tmp, "activity"),
                                         A.STORE)
    A.STORE._stage = lambda path: None
    A.STORE.record_error = lambda *a, **k: logged.append(
        "%s: %s" % (a[0], a[1] if len(a) > 1 else ""))
    A._dayreport_put = counting_put
    try:
        fault = {"at": MISSED + "T14:00:10", "where": "braces/profile",
                 "message": "None of those channels could be read here.",
                 "detail": "", "context": {"set": "bre1fa5fb2eb"}}
        _put(A.STORE.error_log, MISSED, fault)
        _put(A.STORE.activity_log, MISSED,
             {"at": MISSED + "T13:59:50", "action": "braces.open"})
        _put(A.STORE.activity_log, OLD,
             {"at": OLD + "T10:00:00", "action": "view.enter"})

        print("one tick at %s" % NOW.isoformat(" "))
        A._dayreport_tick()
        have = sorted(n for n in os.listdir(reports)
                      if n.endswith(".txt")) if os.path.isdir(reports) else []
        days = [n[:10] for n in have]

        check("1. the missed day %s has a report" % MISSED, MISSED in days,
              have)
        text = ""
        for n in have:
            if n.startswith(MISSED):
                with open(os.path.join(reports, n), encoding="utf-8") as fh:
                    text = fh.read()
        check("   and it counts the fault",
              "1 error(s), 1 distinct" in text
              and "braces/profile" in text, text[:300])
        check("2. yesterday %s has a report" % YDAY, YDAY in days, have)
        check("   and today %s, after six" % TODAY, TODAY in days, have)
        check("3. a day with no records gets none", QUIET not in days, have)
        check("4. a day more than a week back gets none", OLD not in days,
              have)
        check("   nothing was filed as a fault", not logged,
              "; ".join(logged))

        del written[:]
        A._dayreport_tick()
        check("5. a second tick writes nothing", not written, written)
    finally:
        A.REPORTS_DIR = saved["REPORTS_DIR"]
        A.datetime = saved["datetime"]
        A.STORE.error_log = saved["error_log"]
        A.STORE.activity_log = saved["activity_log"]
        A.STORE._stage = saved["_stage"]
        A.STORE.record_error = saved["record_error"]
        A._dayreport_put = saved["_dayreport_put"]
        shutil.rmtree(tmp, ignore_errors=True)

    print("")
    if FAILS:
        print("%d check(s) FAILED" % len(FAILS))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
