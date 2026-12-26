# -*- coding: utf-8 -*-
"""Prospector v2, step 5d (VACC): what each cluster job needs to read.

For every recording in extract_raw.py (labeled and unlabeled), write one
task: the recording's session and channels with paths as the cluster sees
them, its probe settings, every event time (in step 1-4 order for labeled
recordings), and the stretches to read: +-5.5 s around every event, joined
where they overlap. Also the size those stretches will take at 1 kHz.

    python prep_vacc.py   -> out/vacc/tasks.json
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "out", "vacc")
os.makedirs(OUT, exist_ok=True)
HALF_S = 5.5
ROOTS = [("\\\\netfiles03.uvm.edu\\bigdata_jbarry\\", "/netfiles/bigdata_jbarry/"),
         ("Y:\\", "/netfiles/bigdata_jbarry/")]


def cluster_path(p):
    if not isinstance(p, str):
        return p
    if p.startswith("/"):
        return p
    for win, nix in ROOTS:
        if p.lower().startswith(win.lower()):
            return nix + p[len(win):].replace("\\", "/")
    return None                     # only on this computer


def spans(times, half=HALF_S):
    out = []
    for t in sorted(times):
        a, b = t - half, t + half
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def main():
    import extract_raw as XR
    os.chdir(XR.APP)
    import extract_v2 as E
    from backend import app as A
    from backend import aibeta, continuity, dspca, retime
    from backend import curation as C
    from backend import toothfairy as tf
    tasks = []

    def netfiles_copy(sess):
        """The same recording on netfiles, from the registry's known paths:
        same leaf folder, ProcessedPtenData first."""
        local = sess.get("path") or ""
        leaf = local.replace("\\", "/").rstrip("/").split("/")[-1]
        r = A.REG.by_gid(sess.get("gid")) or {}
        cands = [cluster_path(p) for p in (r.get("paths") or [])
                 if isinstance(p, str) and cluster_path(p)
                 and cluster_path(p).startswith("/netfiles/")
                 and cluster_path(p).rstrip("/").split("/")[-1] == leaf]
        cands.sort(key=lambda p: (0 if "/ProcessedPtenData/" in p else 1, p))
        return cands[0] if cands else None

    def add(kind, label, rec, times, key):
        sess = dict(rec["session"])
        if sess.get("source") == "vacc" and sess.get("remote"):
            sess["path"] = sess["remote"]
            sess["source"] = "ncs"
        folder = cluster_path(sess.get("path"))
        if folder is None:
            folder = netfiles_copy(sess)
            if folder is not None:      # channel files: same names, that folder
                def move(c):
                    f = (c.get("file") or "").replace("\\", "/").split("/")[-1]
                    return dict(c, file=folder.rstrip("/") + "/" + f)
                rec = dict(rec, channels=[move(c) for c in rec["channels"]])
                sess["channels"] = [move(c) for c in (sess.get("channels") or [])]
        else:
            rec = dict(rec, channels=[dict(c, file=cluster_path(c.get("file")))
                                      for c in rec["channels"]])
            sess["channels"] = [dict(c, file=cluster_path(c.get("file")))
                                for c in (sess.get("channels") or [])]
        sess["path"] = folder
        chans = rec["channels"]
        p = dspca.Params(probe=rec["probe"], spacing=rec.get("spacing"), invert=True,
                         bad=sorted(int(b) for b in (rec["bad"] or [])))
        if p.spacing is None:
            p.spacing = dspca.spacing_for(p.probe)
        ok_paths = sess["path"] is not None and all(c["file"] for c in chans)
        sp = spans([t for t in times if t is not None])
        secs = sum(b - a for a, b in sp)
        tasks.append({"kind": kind, "label": label, "key": key, "session": sess,
                      "channels": chans, "bad": [int(b) for b in (rec["bad"] or [])],
                      "spec": p.spec(), "lfp_fs": p.lfp_fs, "times": times,
                      "spans": sp, "seconds": secs, "on_cluster": ok_paths,
                      "gb": secs * 1000 * len(chans) * 2 / 1e9})

    with open(os.path.join(XR.OUT, "kcnt1_dataset.json"), encoding="utf-8") as fh:
        K = json.load(fh)
    test = {s["gid"] for s in K}
    for s in K:
        rec = aibeta.subset_channels(A._tf_open(s["gid"]), "even")
        add("K", s["label"], rec, [r["t"] for r in s["rows"]], "K_" + E.safe(s["label"]))
    with open(os.path.join(A.LOGS_DIR, ".cache", "prospector", "dataset.json"),
              encoding="utf-8") as fh:
        pds = json.load(fh)
    continuity.configure(A.LOGS_DIR)
    for e in pds["entries"]:
        rec = aibeta.subset_channels(A._aibeta_open(e), "even")
        try:
            report = continuity.check(rec["session"].get("path"))
        except Exception:                                # noqa: BLE001
            report = None
        add("P", e["label"], rec, aibeta.true_times(e, report), "P_" + E.safe(e["label"]))
    bank = {r.get("gid"): r for r in A.BANK.all() if r.get("type") == "pooled"}
    seen = set()
    for s in A.CURATE.all():
        gid = s.get("gid")
        if C.kind_of(s.get("kind")) != "pooled" or gid in test or gid in seen:
            continue
        b = bank.get(gid) or {}
        if str(b.get("mouse")) in XR.EXCLUDE_MICE and \
                str(b.get("project") or "").startswith("KCNT1"):
            continue
        cur = A.CURATE.get(gid, s["kind"])
        ev = cur.get("events") or []
        if not ev:
            continue
        try:
            basis, _f = tf.set_basis(cur, A.BANK, gid, s["kind"])
            if basis == retime.CONCAT:
                continue
            rec = aibeta.subset_channels(A._tf_open(gid), "even")
        except Exception:                                # noqa: BLE001
            continue
        seen.add(gid)
        label = str(cur.get("session_label") or cur.get("name"))
        add("U", label, rec, sorted(float(e["start"]) for e in ev),
            "U_" + E.safe(label) + "_" + str(gid)[:8])
    with open(os.path.join(OUT, "tasks.json"), "w", encoding="utf-8") as fh:
        json.dump(tasks, fh)
    for kind in "KPU":
        tt = [t for t in tasks if t["kind"] == kind]
        print("%s: %d recordings, %d events, %.0f s to read (%.1f h), %.1f GB at 1 kHz, "
              "%d not reachable from the cluster"
              % (kind, len(tt), sum(len(t["times"]) for t in tt),
                 sum(t["seconds"] for t in tt), sum(t["seconds"] for t in tt) / 3600,
                 sum(t["gb"] for t in tt), sum(1 for t in tt if not t["on_cluster"])))
    for t in tasks:
        if not t["on_cluster"]:
            print("  not on the cluster:", t["label"], t["session"].get("path"))
    roots = sorted({(t["session"]["path"] or "None")[:30] for t in tasks})
    print("path roots:", roots)


if __name__ == "__main__":
    main()
