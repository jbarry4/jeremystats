# -*- coding: utf-8 -*-
"""The Confluence's routes, end to end, against a throwaway bank. Offline.

    python tools/test_confluence_routes.py

The app is imported for its routes, and its bank and curation store are
swapped for empty ones in a temp folder before anything is asked of them --
a pool banked here would otherwise be a real entry, synced to everybody.
The activity log and the cloud mirror are stubbed for the same reason.

What is guarded:

  * /api/confluence/recordings lists a recording only when it has BOTH a
    dentate-spike entry and an IED entry, with the pools already made;
  * /plan answers the counts without writing anything, and leaves out what
    was called Garbage;
  * /plan reads an OLDER version when asked, from its snapshot;
  * /merge banks one entry of type `pooled` with origin and pair_t on its
    events and the inputs in its parameters; asked again with the same
    inputs it answers with the one already there (`cached`), and `force`
    makes a second;
  * two entries from different recordings are refused in a sentence;
  * /batch pools several and says, per recording, what happened;
  * a set made from the pool, merged in Panning through the route, and
    undone through the route, ends as it began;
  * Root Canal lists a pooled set (once curated) next to the DS sets, with
    its type;
  * an alignment keeps every event's origin (it reads from a version, and a
    version's snapshot holds a time and a label), and where an older one
    already took them off, they come back from the pool run again on the
    two sets the entry records -- the same origins, and nothing at all when
    the rebuild disagrees with the counts the pool recorded (2026-12-18).
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:                                        # noqa: BLE001
    pass

FAILED = []


def check(name, ok, detail=""):
    print("  %-70s %s" % (name, "ok" if ok else "FAILED"))
    if detail and not ok:
        print("      " + str(detail)[:500])
    if not ok:
        FAILED.append(name)


def main():
    from backend import app as A                         # noqa: E402
    from backend import curation as C, eventbank as EB   # noqa: E402

    tmp = tempfile.mkdtemp(prefix="jarvis-confluence-routes-")
    saved = (A.BANK, A.CURATE, A.STORE.record_activity, A.mirror_bank_soon,
             A._session_by_gid)
    try:
        A.BANK = EB.EventBank(tmp, A.STORE)
        A.CURATE = C.Curation(tmp, A.STORE)
        A.STORE.record_activity = lambda *a, **k: None
        A.mirror_bank_soon = lambda: None
        # The test recordings are not registered; the routes that ask for
        # one are told about them and nothing else.
        real = saved[4]
        A._session_by_gid = lambda gid: ({"gid": gid, "label": gid + " label"}
                                         if str(gid).startswith("g")
                                         else real(gid))
        cli = A.app.test_client()

        def bank(gid, typ, events, name, pipeline):
            return A.BANK.add({"gid": gid, "type": typ, "name": name,
                               "session_label": gid + " label",
                               "project": "TEST", "mouse": 1, "session": 2,
                               "events": events, "pipeline": pipeline,
                               "added_by": "confluence-test"})

        ds = bank("g1", "ds", [{"start": 1.0, "channel": 12},
                               {"start": 2.0, "label": "Garbage",
                                "label_id": "garbage"},
                               {"start": 3.0}], "DS one", "Incisor")
        ied = bank("g1", "ied", [{"start": 1.003, "channel": 30},
                                 {"start": 5.0}], "IED one",
                   "Doppler (line length)")
        bank("g2", "ds", [{"start": 1.0}], "DS only", "Incisor")
        ds3 = bank("g3", "ds", [{"start": 7.0}], "DS three", "Incisor")
        ied3 = bank("g3", "ied", [{"start": 7.002}], "IED three",
                    "Doppler (line length)")

        print("\nwhich recordings")
        got = cli.get("/api/confluence/recordings").get_json()
        gids = sorted(r["gid"] for r in got["recordings"])
        check("only recordings with both kinds are listed", gids == ["g1", "g3"],
              gids)
        check("with the default window", got.get("window_ms") == 20.0, got)
        g1 = next(r for r in got["recordings"] if r["gid"] == "g1")
        check("every input says outright whether it is aligned",
              all(e.get("aligned") is False and e.get("aligned_names") == []
                  for e in g1["ds"] + g1["ied"]), g1)

        print("\nwhich versions are aligned")
        fake = {"versions": [
            {"v": 0, "id": "a0", "at": "2026-10-01T00:00:00"},
            {"v": 1, "id": "a1", "from_v": 0, "at": "2026-10-02T00:00:00",
             "aligned": {"tool": "jarvis.braces/1"}},
            {"v": 2, "id": "a2", "from_v": 1, "at": "2026-10-03T00:00:00"},
            {"v": 3, "id": "a3", "from_v": 0, "from_id": "a0",
             "at": "2026-10-04T00:00:00"},
        ], "aligned": {"tool": "jarvis.braces/1", "by": "Rain"}}
        al = A._cf_aligned(fake)
        names = [n for _v, n in A.versionsmod.label_rows(fake["versions"])]
        check("the alignment's version and the pass after it are aligned; "
              "v0 and a branch off it are not",
              al["aligned"] and al["aligned_by"] == "Rain"
              and al["aligned_v"] == "1"
              and sorted(al["aligned_names"]) == ["1", "2"], (al, names))

        print("\nthe plan")
        body = {"gid": "g1", "ds_entry": ds["id"], "ied_entry": ied["id"],
                "window_ms": 5}
        n_before = len(A.BANK.all())
        p = cli.post("/api/confluence/plan", json=body).get_json()
        st = p.get("stats") or {}
        check("it counts without writing",
              p.get("ok") and len(A.BANK.all()) == n_before, p)
        check("Garbage left out, one merged, one each alone",
              st.get("n_ds") == 2 and st.get("ds_left_out") == 1
              and st.get("merged") == 1 and st.get("incisor_only") == 1
              and st.get("doppler_only") == 1 and st.get("n") == 3, st)
        check("the events come back by origin, for the picture",
              [e["o"] for e in p.get("events", [])]
              == ["both", "incisor", "doppler"], p.get("events"))

        # An older version: re-bank the DS entry with one more event, then
        # ask for v0 by its id.
        v0 = A.BANK.get(ds["id"])["versions"][0]
        A.BANK.add(dict(A.BANK.get(ds["id"]),
                        events=A.BANK.get(ds["id"])["events"]
                        + [{"start": 5.001}],
                        pipeline="Incisor", added_by="confluence-test",
                        version_note="one more"))
        now = cli.post("/api/confluence/plan", json=body).get_json()["stats"]
        old = cli.post("/api/confluence/plan",
                       json=dict(body, ds_version=v0["id"])).get_json()
        check("the newest version by default",
              now.get("merged") == 2, now)
        check("an older version when asked, from its snapshot",
              old.get("ok") and old["stats"].get("merged") == 1
              and old["params"]["ds_version"] == "0", old)

        # Two machines both minted the next number (m1609 s1, 2026-11-04):
        # the page names the second one by `label_rows`, and Many at once
        # sends that NAME back. It has to find the version the page showed,
        # not a stored number nobody was shown.
        print("\na version number two machines both minted")
        ent = A.BANK.get(ds["id"])
        v1 = [v for v in ent["versions"] if v.get("v") == 1][0]
        twin = dict(v1, id="zz-second-v1", by="other machine",
                    at="2099-01-01T00:00:00+00:00", snap=v0.get("snap"))
        real_get = A.BANK.get
        A.BANK.get = lambda eid: (dict(real_get(eid), versions=list(
            real_get(eid)["versions"]) + [twin])
            if eid == ds["id"] else real_get(eid))
        try:
            named = A.versionsmod.label_rows(
                A.BANK.repaired(A.BANK.get(ds["id"]))["versions"])
            shown = {v.get("id"): n for v, n in named}
            twin_name = shown.get("zz-second-v1")
            check("the page is shown the twin under a name of its own",
                  twin_name not in (None, shown.get(v1.get("id"))), shown)
            by_name = cli.post("/api/confluence/plan", json=dict(
                body, ds_version=twin_name)).get_json()
            check("asked by that name, the twin is pooled (its own events)",
                  by_name.get("ok") and by_name["stats"].get("merged") == 1,
                  by_name)
            by_id = cli.post("/api/confluence/plan", json=dict(
                body, ds_version="zz-second-v1")).get_json()
            check("asked by its id, the same",
                  by_id.get("ok") and by_id["stats"].get("merged") == 1, by_id)
            first = cli.post("/api/confluence/plan", json=dict(
                body, ds_version=shown.get(v1.get("id")))).get_json()
            check("and the first one's name still finds the first one",
                  first.get("ok") and first["stats"].get("merged") == 2, first)
            check("the pool records the name the page showed",
                  by_name["params"]["ds_version"] == twin_name,
                  by_name.get("params"))
            nope = cli.post("/api/confluence/plan", json=dict(
                body, ds_version="v9"))
            check("a version nobody has is refused, naming the ones there are",
                  nope.status_code == 400 and "Its versions are"
                  in (nope.get_json() or {}).get("error", ""),
                  nope.get_json())
        finally:
            A.BANK.get = real_get

        bad = cli.post("/api/confluence/plan",
                       json={"gid": "g1", "ds_entry": ds3["id"],
                             "ied_entry": ied["id"]})
        check("entries from two recordings are refused in a sentence",
              bad.status_code == 400
              and (bad.get_json() or {}).get("error", "").endswith("."),
              bad.get_json())

        print("\nthe merge")
        m = cli.post("/api/confluence/merge", json=body).get_json()
        ent = A.BANK.get((m.get("entry") or {}).get("id"))
        check("one entry of type pooled is banked",
              m.get("ok") and not m.get("cached") and ent
              and ent["type"] == "pooled", m)
        evs = (ent or {}).get("events") or []
        check("its events carry origin and pair_t",
              [e.get("origin") for e in evs] == ["both", "incisor", "both"]
              and evs[0].get("pair_t") == 1.003, evs)
        prm = ((ent or {}).get("source") or {}).get("parameters") or {}
        check("its parameters name the inputs and the window",
              prm.get("ds_entry") == ds["id"] and prm.get("ied_entry")
              == ied["id"] and prm.get("window_ms") == 5.0, prm)
        m2 = cli.post("/api/confluence/merge", json=body).get_json()
        check("the same inputs again answer with the one already there",
              m2.get("cached") and m2["entry"]["id"] == ent["id"], m2)
        m3 = cli.post("/api/confluence/merge",
                      json=dict(body, force=True)).get_json()
        check("force makes a second",
              m3.get("ok") and not m3.get("cached")
              and m3["entry"]["id"] != ent["id"], m3)
        check("its parameters say whether each input was aligned",
              prm.get("ds_aligned") is False and prm.get("ied_aligned") is False
              and prm.get("keep") == "incisor", prm)

        print("\nmerged to Doppler's time")
        pd = cli.post("/api/confluence/plan",
                      json=dict(body, keep="doppler")).get_json()
        check("the plan counts the same pairs",
              pd.get("ok") and pd["stats"].get("merged") == now.get("merged")
              and pd["stats"].get("keep") == "doppler", pd)
        md = cli.post("/api/confluence/merge",
                      json=dict(body, keep="doppler")).get_json()
        dent = A.BANK.get((md.get("entry") or {}).get("id")) or {}
        devs = dent.get("events") or []
        check("a pool from the same inputs keeping Doppler's is not the "
              "Incisor one", md.get("ok") and not md.get("cached")
              and dent.get("id") not in (ent["id"], m3["entry"]["id"]), md)
        m1 = next((e for e in devs if e.get("origin") == "both"), {})
        check("its merged events are at Doppler's time, filed as such",
              m1.get("start") == 1.003 and m1.get("pair_t") == 1.0
              and m1.get("stamp") == "doppler", devs)
        check("and its name says so",
              "Doppler's time" in (dent.get("name") or ""), dent.get("name"))
        bad_keep = cli.post("/api/confluence/plan",
                            json=dict(body, keep="nobody"))
        check("a time that is neither detector's is refused in a sentence",
              bad_keep.status_code == 400, bad_keep.get_json())

        print("\nmany at once")
        b = cli.post("/api/confluence/batch", json={
            "window_ms": 5, "items": [
                {"gid": "g3", "ds_entry": ds3["id"], "ied_entry": ied3["id"]},
                {"gid": "g2", "ds_entry": ds3["id"], "ied_entry": ied["id"]},
            ]}).get_json()
        rows = {r["gid"]: r for r in b.get("rows", [])}
        check("each recording says what happened",
              rows.get("g3", {}).get("ok")
              and (rows["g3"].get("stats") or {}).get("merged") == 1
              and rows.get("g2", {}).get("ok") is False
              and rows["g2"].get("error"), b)

        print("\nPanning through the routes")
        r = cli.post("/api/curation/from-bank", json={
            "gid": "g1", "kind": "pooled", "entry": ent["id"],
            "replace": True, "version": 0}).get_json()
        # The set's kind names its entry since 2026-10-20 ("pooled.e<id>"):
        # a set belongs to one bank entry. Every route below asks by it.
        sk = r.get("kind") or "pooled"
        check("the set is the pool's own (pooled.e<entry>)",
              sk == "pooled.e" + ent["id"], r)
        st_ = cli.get("/api/curation/g1/" + sk).get_json().get("set") or {}
        pev = st_.get("events") or []
        check("a set made from the pool carries the origins",
              r.get("ok") is not False
              and [e.get("origin") for e in pev] == ["both", "incisor", "both"],
              pev)
        a_, b_ = pev[1], pev[0]          # the Incisor-only one, and a merged one
        # A merged one already holds Incisor's stamp, and a merge never pairs
        # two of one detector's (2026-11-23) -- refused, in a sentence.
        no = cli.post("/api/curation/g1/" + sk + "/merge",
                      json={"keep": a_["id"], "drop": b_["id"]})
        check("an Incisor-only one is not merged into one Incisor has already",
              no.status_code == 400, no.get_json())
        # The pair this exists to merge: Incisor's and Doppler's.
        recx = A.CURATE.get("g1", sk)
        for e in recx["events"]:
            if e["id"] == b_["id"]:
                e["origin"] = "doppler"
                e.pop("pair_t", None)
                e.pop("stamp", None)
        A.CURATE._write(recx)
        pev = (cli.get("/api/curation/g1/" + sk).get_json().get("set")
               or {}).get("events") or []
        a_, b_ = pev[1], pev[0]
        mg = cli.post("/api/curation/g1/" + sk + "/merge",
                      json={"keep": a_["id"], "drop": b_["id"]}).get_json()
        check("merging through the route keeps Incisor's earlier-time one",
              mg.get("ok") and mg.get("event", {}).get("id") in (a_["id"], b_["id"]),
              mg)
        after = cli.get("/api/curation/g1/" + sk).get_json()["set"]["events"]
        check("and the set is one shorter", len(after) == len(pev) - 1,
              [e["start"] for e in after])
        survivor = mg["event"]
        gone = next(e for e in (a_, b_) if e["id"] == mg["dropped"])
        before = {k: v for k, v in (a_ if survivor["id"] == a_["id"] else b_)
                  .items() if k in ("origin", "pair_t", "label", "channel")}
        un = cli.post("/api/curation/g1/" + sk + "/unmerge", json={
            "keep": survivor["id"], "before": before,
            "dropped": {k: gone.get(k) for k in ("start", "origin",
                                                 "pair_t", "channel")}
        }).get_json()
        back = cli.get("/api/curation/g1/" + sk).get_json()["set"]["events"]
        check("undone through the route, it ends as it began",
              un.get("ok") and sorted(e["start"] for e in back)
              == sorted(e["start"] for e in pev)
              and sorted(str(e.get("origin")) for e in back)
              == sorted(str(e.get("origin")) for e in pev), back)

        print("\nRoot Canal")
        # Curated: label everything a spike and bank the set back.
        for e in back:
            cli.post("/api/curation/g1/" + sk + "/label",
                     json={"event": e["id"], "label": "spike"})
        # Banked straight onto the pool: the route that does this in the
        # app wants a registered recording, which a test gid is not.
        bundle = A.CURATE.bank_one(A.CURATE.get("g1", sk))
        A.BANK.add(dict(A.BANK.get(ent["id"]), events=bundle["events"],
                        by_label=bundle["by_label"],
                        label_names=bundle["label_names"], curated=True,
                        curation_label="*", pipeline="Jarvis curation",
                        added_by="confluence-test"))
        rc = cli.get("/api/rootcanal/candidates?gid=g1").get_json()
        types = {s.get("entry_id"): s.get("type") for s in rc.get("sets", [])}
        check("a curated pooled set is offered beside the DS sets, with "
              "its type", types.get(ent["id"]) == "pooled", rc)
        kept = (A.BANK.get(ent["id"]).get("events") or [])
        check("and banking it from the set kept every origin",
              sorted(str(e.get("origin")) for e in kept)
              == sorted(str(e.get("origin")) for e in pev), kept)

        # LOCK USED TO DESTROY THE ORIGINS (2026-12-18). An alignment reads
        # its events from a VERSION, and a version's snapshot holds a time
        # and a label -- so the version Lock wrote came out with no origin
        # on it, and the entry's own events were replaced by it. Sixteen of
        # the eighteen PTEN baseline pools had lost which detector found
        # each spike that way, and nothing downstream could work it out
        # again. Both halves of the repair are guarded here.
        print("\nLock, and the origins")
        # Its own recording, pooled and never touched by hand: Panning's
        # merge and unmerge are a person's answer and may legitimately
        # differ from the pool's, which is what makes a hand-worked set the
        # wrong thing to measure a rebuild against.
        ds4 = bank("g4", "ds", [{"start": 1.0}, {"start": 3.0},
                                {"start": 8.0}], "DS four", "Incisor")
        ied4 = bank("g4", "ied", [{"start": 1.004}, {"start": 5.0}],
                    "IED four", "Doppler (line length)")
        pool4 = cli.post("/api/confluence/merge", json={
            "gid": "g4", "ds_entry": ds4["id"], "ied_entry": ied4["id"],
            "window_ms": 20.0}).get_json()["entry"]
        rec = A.BANK.get(pool4["id"])
        was = {round(float(e["start"]), 4): e.get("origin")
               for e in (rec.get("events") or [])}
        check("the pool to align says where each of its 4 events came from",
              sorted(was.values()) == ["both", "doppler", "incisor",
                                       "incisor"], was)
        vers = sorted(A.BANK.repaired(rec).get("versions") or [],
                      key=lambda v: v.get("v") or 0)
        tip = vers[-1]
        evs, _drop = A.BANK.events_at(rec, tip.get("id"))
        moves = {0: round(float(evs[0]["start"]) + 0.012, 6)}
        A.BANK.align(pool4["id"], moves,
                     {"tool": "jarvis.lock/1", "n_channels": 16,
                      "window_ms": 200.0, "measure": "csd"},
                     dry_run=False, from_version=tip.get("id"),
                     by="confluence-test")
        now = A.BANK.get(pool4["id"]).get("events") or []
        check("an aligned version still says where every event came from",
              bool(now) and all(e.get("origin") for e in now),
              [{k: e.get(k) for k in ("start", "origin")} for e in now])
        moved = [e for e in now if e.get("from_t") is not None]
        check("including the one whose stamp moved",
              len(moved) == 1
              and moved[0].get("origin")
              == was.get(round(float(moved[0]["from_t"]), 4)), moved)

        # And where an older alignment already took them off, the pool is
        # run again from the two sets the entry records.
        hurt = dict(A.BANK.get(pool4["id"]))
        hurt["events"] = [{k: v for k, v in e.items() if k != "origin"}
                          for e in (hurt.get("events") or [])]
        check("the damaged copy really has none",
              not any(e.get("origin") for e in hurt["events"]),
              hurt["events"])
        A._POOL_REBUILT.clear()
        back_org = A._rootcanal_origins(hurt, None)

        def org_of(e):
            return (back_org.get(A.curation._tkey(e.get("start")))
                    or back_org.get(A.curation._tkey(e.get("from_t"))))
        check("and the origins come back, rebuilt from the pool's own inputs",
              bool(back_org) and all(org_of(e) for e in hurt["events"]),
              len(back_org))
        check("each one the same as before it was lost",
              all(org_of(e) == e.get("origin") for e in now),
              [(e.get("start"), e.get("origin"), org_of(e)) for e in now])
        # A rebuild that does not reproduce the pool's own counts is thrown
        # away rather than believed.
        A._POOL_REBUILT.clear()
        liar = dict(hurt)
        liar["source"] = dict(hurt.get("source") or {})
        liar["source"]["parameters"] = dict(
            (liar["source"].get("parameters") or {}),
            stats={"n": 99, "n_ds": 99, "n_ied": 99, "merged": 99,
                   "incisor_only": 99, "doppler_only": 99})
        check("a rebuild that disagrees with the pool's recorded counts is "
              "thrown away", A._pool_origins_rebuilt(liar) == {},
              A._pool_origins_rebuilt(liar))
        A._POOL_REBUILT.clear()
    finally:
        (A.BANK, A.CURATE, A.STORE.record_activity,
         A.mirror_bank_soon, A._session_by_gid) = saved
        shutil.rmtree(tmp, ignore_errors=True)

    print("\n%s" % ("ALL PASS" if not FAILED else
                    "%d FAILED: %s" % (len(FAILED), "; ".join(FAILED))))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
