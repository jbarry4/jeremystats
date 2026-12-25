# -*- coding: utf-8 -*-
"""Save does not count Prospector's flags as decided.

    python tools/check_save_counts_flags.py

`curation.progress` and Panning's bar keep Prospector's two flags with the
work that is left (2026-11-05). The Save button (`Sync.save_curation_set`,
2026-11-20) counted them as decided, so on 2026-12-07 and 12-09 a pool with
1,043 flags nobody had looked at saved as "1,717 of 1,717 decided ... Safe
to leave" on Blackbarry.

This builds a set of 10 events -- 4 called by a person, 3 likely-garbage and
2 likely-spike from Prospector, 1 undecided -- and saves it against a fake
shared database that keeps what it is sent and counts it the way PostgREST
would. It checks that the save says 4 decided and 5 flags, that the
database is asked the same question so the save is still confirmed, and
that a set with no flags reads as it always did.

Since 2026.12.12.1 it also checks the read-back counts only the events the
set holds now. On 2026-12-11 Strawbarry saved IED set s45965a6b13d3 (61 of
170 decided). The database also held 75 rows of events that earlier
versions of the set had, 11 of them decided, so the save said "72 of 245
... a colleague may be working in it too". A colleague's newer call on one
of the set's own events must still stop the save reading as confirmed.

Touches nothing: a temporary logs folder, no network.
"""
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
sys.path.insert(0, APP)

from backend import cloudsync, shards  # noqa: E402

PROSPECTOR = "Prospector (AI)"


class FakeCloud:
    """Keeps upserted rows; answers `count` for eq / neq / not.in filters."""

    configured = True

    def __init__(self):
        self.rows = {}

    def upsert(self, table, rows, on_conflict=None):
        keep = self.rows.setdefault(table, {})
        cols = [c for c in (on_conflict or "id").split(",") if c]
        for r in rows:
            keep[tuple(r.get(c) for c in cols)] = dict(r)
        return len(rows)

    def count(self, table, query=""):
        return len(self._match(table, query))

    def select_all(self, table, query="", columns=None):
        cols = [c for c in (columns or "").split(",") if c]
        return [{c: r.get(c) for c in cols} if cols else dict(r)
                for r in self._match(table, query)]

    def _match(self, table, query):
        rows = list(self.rows.get(table, {}).values())
        for part in [p for p in query.split("&") if p]:
            col, _, rest = part.partition("=")
            m = re.match(r"^not\.in\.\((.*)\)$", rest)
            if col == "order":
                rows = sorted(rows, key=lambda r: str(r.get(rest)))
            elif m:
                bad = set(m.group(1).split(","))
                rows = [r for r in rows
                        if r.get(col) is not None and r.get(col) not in bad]
            elif rest.startswith("neq."):
                rows = [r for r in rows
                        if r.get(col) is not None and r.get(col) != rest[4:]]
            elif rest.startswith("eq."):
                rows = [r for r in rows if r.get(col) == rest[3:]]
            else:
                raise AssertionError("filter this fake cannot read: " + part)
        return rows


class FakeCurate:
    def __init__(self, rec):
        self.rec = rec

    def get(self, gid, kind):
        if gid == self.rec["gid"] and kind == self.rec["kind"]:
            return self.rec
        return None


def make_set(labels):
    events = []
    for i, (lab, by) in enumerate(labels):
        ev = {"id": "e%010d" % i, "start": 1.0 + i, "channel": 1,
              "amplitude": 100.0}
        if lab:
            ev.update(label=lab, by=by, at="2026-12-09T12:00:00-0500")
        events.append(ev)
    return {
        "gid": "scheck0000001", "kind": "pooled.check00000001",
        "name": "check set", "session_label": "check",
        "labels": [
            {"id": "spike", "name": "Spike"},
            {"id": "garbage", "name": "Garbage"},
            {"id": "flag", "name": "Flag", "flagged": True},
            {"id": "likely_spike", "ai": True, "name": "Flag · likely spike"},
            {"id": "likely_garbage", "ai": True,
             "name": "Flag · likely garbage"},
        ],
        "events": events,
    }


class KeepsNewer(FakeCloud):
    """A row already up there with a later decided_at is kept, as the
    database's trigger keeps a colleague's newer call."""

    def upsert(self, table, rows, on_conflict=None):
        keep = self.rows.setdefault(table, {})
        cols = [c for c in (on_conflict or "id").split(",") if c]
        for r in rows:
            k = tuple(r.get(c) for c in cols)
            old = keep.get(k)
            if (old and old.get("decided_at")
                    and str(old["decided_at"]) > str(r.get("decided_at") or "")):
                continue
            keep[k] = dict(r)
        return len(rows)


def save(rec, already=None, cloud_cls=FakeCloud):
    """Save `rec`; `already` are curation_events rows the database holds
    before the save."""
    with tempfile.TemporaryDirectory() as tmp:
        sync = cloudsync.Sync(tmp, None, curate=FakeCurate(rec))
        sync.cloud = cloud_cls()
        if already:
            sync.cloud.upsert("curation_events", already,
                              on_conflict=sync.ON_CONFLICT.get(
                                  "curation_events"))
        return sync.save_curation_set(rec["gid"], rec["kind"])


def old_rows(rec, n, decided):
    """Rows of events an earlier version of the set had: same set id, ids
    the set no longer holds, `decided` of them called."""
    sid = "%s__%s" % (rec["gid"], rec["kind"])
    return [{"set_id": sid, "event_id": "eold%07d" % i,
             "start_s": 184.23, "label": "solid" if i < decided
             else "unspecified", "decided_by": "Shahriar Tafti" if i < decided
             else None, "decided_at": "2026-09-25T14:00:00+00:00"}
            for i in range(n)]


def main():
    shards.safe_on = lambda: False          # never the practice layer here
    fails = 0

    def expect(what, got, want):
        nonlocal fails
        ok = got == want
        fails += 0 if ok else 1
        print("%-4s %s: %r%s" % ("ok" if ok else "FAIL", what, got,
                                 "" if ok else " (want %r)" % (want,)))

    mixed = make_set(
        [("spike", "Maddie Massad"), ("garbage", "Maddie Massad"),
         ("flag", "Maddie Massad"), ("spike", PROSPECTOR)]
        + [("likely_garbage", PROSPECTOR)] * 3
        + [("likely_spike", PROSPECTOR)] * 2
        + [(None, None)])
    r = save(mixed)
    print("with flags:", {k: r.get(k) for k in
                          ("total", "decided", "ai_flags", "cloud_total",
                           "cloud_decided", "confirmed")})
    expect("total", r.get("total"), 10)
    expect("decided leaves Prospector's flags out", r.get("decided"), 4)
    expect("flags said apart", r.get("ai_flags"), 5)
    expect("the database is asked the same question",
           r.get("cloud_decided"), 4)
    expect("still confirmed", r.get("confirmed"), True)

    plain = make_set([("spike", "Rain Younger"), ("garbage", "Rain Younger"),
                      (None, None)])
    r = save(plain)
    print("no flags:  ", {k: r.get(k) for k in
                          ("total", "decided", "ai_flags", "cloud_decided",
                           "confirmed")})
    expect("a set without flags reads as before", r.get("decided"), 2)
    expect("no flags", r.get("ai_flags") or 0, 0)
    expect("confirmed", r.get("confirmed"), True)

    # 2026-12-11, Strawbarry: IED set s45965a6b13d3 saved 61 of 170, and the
    # database also held 75 rows of events earlier versions of the set had,
    # 11 of them decided. The save said "72 of 245 ... a colleague may be
    # working in it too". Only this set's events are read back.
    r = save(plain, already=old_rows(plain, 7, 3))
    print("old rows:  ", {k: r.get(k) for k in
                          ("total", "decided", "cloud_total", "cloud_decided",
                           "confirmed")})
    expect("rows the set no longer holds are not counted",
           (r.get("cloud_total"), r.get("cloud_decided")), (3, 2))
    expect("so the save is confirmed", r.get("confirmed"), True)

    # The control: a colleague's newer call on one of this set's own events
    # must still keep the save from reading as confirmed.
    sid = "%s__%s" % (plain["gid"], plain["kind"])
    theirs = [{"set_id": sid, "event_id": plain["events"][2]["id"],
               "label": "spike", "decided_by": "Rain Younger",
               "decided_at": "2099-01-01T00:00:00+00:00"}]
    r = save(plain, already=theirs, cloud_cls=KeepsNewer)
    print("colleague: ", {k: r.get(k) for k in
                          ("total", "decided", "cloud_total", "cloud_decided",
                           "confirmed")})
    expect("a colleague's call on this set's event is still seen",
           (r.get("cloud_decided"), r.get("confirmed")), (3, False))

    print("FAILED: %d" % fails if fails else "PASSED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
