# -*- coding: utf-8 -*-
"""An activity line written after a push started still goes up.

    python tools/check_activity_push_cursor.py

The incremental push (`Sync.push`) sends a row only if its `updated_at`
is after `last_push`, the time the last push *started*. For activity that
was the line's `at`, which the page stamps. A sealed click-trail batch
(`/api/trail`) is stamped with its first click and written about a minute
later, when the batch is sent. A push that started inside that minute moved
the cursor past `at`, so the line was never sent. On 2026-12-17 one of
Bluebarry's three batches (`fabef9ca2d`, `at` 21:55:55Z) is on disk and not
in the cloud. Every other Bluebarry line since 12-01 is up there (833 of
834).

Since 2026.12.18.1 `Store.record_activity` stamps each line `written`, on
this server's clock to the microsecond, and `rows_activity` sends that as
`updated_at`. This writes lines through the real Store into a temporary
logs folder and pushes them through the real `Sync.push`, against a fake
database that keeps what it is sent:

  1. a batch stamped 60 s ago, written after a push that started 30 s ago,
     is sent;
  2. a line written before that push started is not sent again;
  3. a line the server stamps itself (`at` cut to the second), written
     just after a push that started earlier in the same second, is sent;
  4. a line from before the fix, with no `written`, still goes by `at`.

Touches nothing: a temporary logs folder, no network.
"""
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
sys.path.insert(0, APP)

from backend import cloudsync, shards          # noqa: E402
from backend import store as storemod          # noqa: E402

ok = bad = 0


def check(name, got, want=True):
    global ok, bad
    if got == want:
        ok += 1
        print("  ok    %s" % name)
    else:
        bad += 1
        print("  FAIL  %s\n        got %r\n        want %r" % (name, got, want))


class FakeCloud:
    """The parts of `cloud.Cloud` a push uses: its state, and upsert."""

    configured = True

    def __init__(self, last_push):
        self._state = {"last_push": last_push}
        self.sent = {}

    def state(self):
        return dict(self._state)

    def save_state(self, patch):
        self._state.update(patch)

    def upsert(self, table, rows, on_conflict=None):
        self.sent.setdefault(table, []).extend(r.get("id") for r in rows)
        return len(rows)


def push_activity(sync, last_push):
    """Run the real push with only the activity table collected, so the
    cursor filter under test is the one `_push` applies."""
    sync.cloud = FakeCloud(last_push)
    sync.collect = lambda include_history=True: sync.rows_activity()
    sync.push(include_history=True)
    return set(sync.cloud.sent.get("activity") or [])


def iso(t):
    return t.isoformat()


def ids_by_action(store):
    return {a["action"]: a["id"]
            for a in store.list_activity(limit=1000, trail=True)}


def main():
    if shards.safe_on():
        print("The PI practice layer is on, so a push sends nothing. "
              "Turn it off to run this check.")
        return 2
    tmp = tempfile.mkdtemp(prefix="actpush_")
    try:
        return run(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run(tmp):
    store = storemod.Store(tmp)
    sync = cloudsync.Sync(tmp, store)
    now = datetime.now(timezone.utc)

    print("1. A SEALED BATCH STAMPED 60 S AGO, WRITTEN AFTER A PUSH STARTED")
    # Written before the push below started: it went up last time.
    store.record_activity([{"action": "early.line",
                            "at": iso(now - timedelta(seconds=90))}])
    time.sleep(0.05)
    cursor = iso(datetime.now(timezone.utc))
    time.sleep(0.05)
    store.record_activity([{"action": "trail.sealed",
                            "at": iso(now - timedelta(seconds=60)),
                            "detail": {"v": 1, "n": 3}}])
    ids = ids_by_action(store)
    sent = push_activity(sync, cursor)
    check("the batch is sent", ids["trail.sealed"] in sent)
    print("2. A LINE WRITTEN BEFORE THE PUSH STARTED")
    check("it is not sent again", ids["early.line"] in sent, False)

    print("3. A LINE THE SERVER STAMPS, IN THE SAME SECOND AS A PUSH")
    # provenance()["at"] is local time cut to the second. Wait for the
    # start of a fresh second, so the push starts after its `at` but
    # within that second, and the line is written after the push.
    t = time.time()
    time.sleep(1.0 - (t - int(t)) + 0.05)
    cursor = iso(datetime.now(timezone.utc))
    time.sleep(0.05)
    store.record_activity([{"action": "server.stamped"}])
    ids = ids_by_action(store)
    line = [a for a in store.list_activity(limit=1000)
            if a["action"] == "server.stamped"][0]
    check("its `at` is behind the push (the race exists)",
          cloudsync._after(line["at"], cursor), False)
    sent = push_activity(sync, cursor)
    check("it is sent", ids["server.stamped"] in sent)

    print("4. A LINE FROM BEFORE THE FIX, WITH NO `written`")
    old_at = iso(now + timedelta(seconds=30))
    with open(store.activity_log.path(old_at[:10]), "a",
              encoding="utf-8") as fh:
        fh.write(json.dumps({"id": "old0000001", "at": old_at,
                             "action": "old.line", "detail": {},
                             "session": {}, "view": None}) + "\n")
    rows = {r["id"]: r for r in sync.rows_activity()["activity"]}
    check("it is read", "old0000001" in rows)
    if "old0000001" in rows:
        check("its updated_at is its `at`",
              rows["old0000001"]["updated_at"],
              datetime.fromisoformat(old_at).isoformat())
        sent = push_activity(sync, iso(datetime.now(timezone.utc)))
        check("it is sent while its `at` is ahead of the cursor",
              "old0000001" in sent)

    print("\n%d passed, %d failed" % (ok, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
