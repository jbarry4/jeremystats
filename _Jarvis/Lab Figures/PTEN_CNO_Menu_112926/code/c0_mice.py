"""PTEN CNO supplement, step 0: the mice, their baseline (Jeremy menu) and CNO recordings, and each CNO recording's
pooled (Confluence) Lock set. Read only: writes cmice.json beside this file.

Which recordings (the user, 2026-11-29):
  - every PTEN-study mouse with a Locked CNO session (checked against the lab's Supabase the same day);
  - m59 has two (s10, s11): the one that goes with the Jeremy menu's baseline (m59 s4, 2025-07-07) is s10, recorded the
    same day; s11 (two days later) is pooled in Root Canal but in no test;
  - m6 (excluded by the lab) is pooled in Root Canal, as at baseline, and in no test;
  - DKO mice are not part of this question.
"""
import json
import os
import sys

APP = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app"
sys.path.insert(0, APP)
from backend import shards  # noqa: E402
from backend import eventbank as EB  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.join(APP, "GUI_logs")

# lab: (group, subgroup, baseline gid (Jeremy menu, m0_data.py), CNO gid, CNO pooled Lock entry, in tests)
MICE = [
    ("m2", "CTL", "CTL", "s79ba9ba163c4", "sddf3e5010ff2", "cb74d97dac17", True),
    ("m21", "CTL", "CTL", "s37c7c8edfe10", "sb00c1b34d80b", "b0bc31123462", True),
    ("m22", "CTL", "CTL", "s0a9e96cf1739", "sf357f48d27eb", "a4eeaa794729", True),
    ("m26", "CTL", "CTL", "s016e132432c8", "s0d29c92fef19", "4acbac930c91", True),
    ("m59", "CTL", "CTL", "sd42a6992b76c", "sef04f3b4eb4d", "7bf60917e493", True),
    ("m60", "CTL", "CTL", "s8d7f397b9708", "se0695d94e768", "6f26e207fd03", True),
    ("m61", "CTL", "CTL", "s43b16cd74bcb", "s110a7941c417", "a7369cdf5fe8", True),
    ("m8", "PTEN", "IED-", "sba57286bdee3", "s83ce541881d3", "ff963f6c4f30", True),
    ("m33", "PTEN", "IED-", "s6cdd64d005c4", "s0a1cd99454b9", "7a1fb57293ae", True),
    ("m13", "PTEN", "IED+", "s38b9e61c5684", "s838980579a4b", "05bf008c6ec3", True),
    ("m28", "PTEN", "IED+", "s4a67210fc7ac", "s1563f9c932bc", "0d93df89cafd", True),
    ("m5", "PTEN", "IED+", "sc74c98b2495d", "s81e818bd402d", "114ab036831c", True),
    ("m34", "PTEN", "IED+", "s14510e30e1bd", "s8d50a361b096", "b6dad0cf157b", True),
    # pooled in Root Canal, in no test
    ("m59s11", "CTL", "CTL", "sd42a6992b76c", "se942a3f42a33", "6d30e61d8ef3", False),
    ("m6", "CTL", "CTL", "s9eb56573e0b4", "s08c93e795383", "7288d9478f30", False),
]
# Not Locked anywhere (local GUI_logs and Supabase, 2026-11-29)
MISSING = {
    "m1": "m1 s8 (2023-10-05): an Incisor DS set aligned in Braces (199 events); no Doppler run, no Confluence pool, no Lock",
    "m3": "m3 s7 (2023-09-22): an Incisor DS set through Checkup (96 events, not aligned) and an IED set (18); no pool, no Lock",
    "m7": "m7 s6 (2023-08-24): the session is registered but nothing has been run on it (no Incisor, Doppler or pool)",
}

sess = {s.get("gid"): s for s in shards.Book(os.path.join(LOGS, "sessions"), {"paths": shards.UNION}, None).all()}
book = shards.Book(os.path.join(LOGS, "event_bank"), {"events": shards.LWW, "added": shards.FIRST, "history": shards.BYID,
                                                       "versions": shards.BYID}, None)
bank = {r["id"]: r for r in book.all()}
out = []
for lab, grp, sub, bgid, cgid, entry, test in MICE:
    b, c, e = sess[bgid], sess[cgid], bank[entry]
    EB._fold_aligned(e)
    assert e.get("type") == "pooled" and e.get("aligned") and e.get("specified"), lab
    assert e.get("gid") == cgid, lab
    # netfiles path: the lab PC's D:\PTEN\<CTL|PTEN>\<mouse>\<session>\<stamp> is ProcessedPtenData/<mouse>/<session>/<stamp>
    dpath = [p for p in c.get("paths") or [] if p.upper().startswith("D:\\PTEN\\")]
    parts = dpath[0].split("\\")[3:] if dpath else []
    net = "ProcessedPtenData/" + "/".join(p for p in parts if p) if parts else None
    out.append({"lab": lab, "mouse": "m%d" % int(c.get("mouse")), "group": grp, "subgroup": sub, "test": test,
                "base_gid": bgid, "base_key": b.get("key"), "base_dur_s": b.get("duration_s"),
                "cno_gid": cgid, "cno_key": c.get("key"), "cno_label": c.get("label"), "cno_dur_s": c.get("duration_s"),
                "entry": entry, "entry_n": len(e.get("events") or []), "net": net, "paths": c.get("paths"),
                "bad_channels": c.get("bad_channels")})
    print("%-7s %-4s %-4s base %-30s cno %-30s %s n=%d net=%s" % (lab, grp, sub, b.get("key"), c.get("key"), entry,
                                                              len(e.get("events") or []), net))
json.dump({"about": __doc__.strip(), "mice": out, "missing": MISSING}, open(os.path.join(HERE, "cmice.json"), "w"),
          indent=1)
print("saved", len(out))
