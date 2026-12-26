"""Label quality by the recording's own theta profile, for every atlas-labelled source.

Theta-band LFP power in the dorsal hippocampus peaks near the hippocampal fissure. For each probe this takes the
depth of the largest 5-11 Hz power inside the window (the network's own input column, relative power after the
common average, dumpx5.py; lightly smoothed over 60 um) and compares it with the fissure of the labels in the
frame being scored (frames5 refs, published frame, moved by relabel5's pre-registered offsets for the
physiological frame). For IBL the same comparison is also made with IBL's own published theta power
(ibl_theta_check.json from ibltheta5.py), which involves nothing of ours.

Sexton's scores per probe (pnsall_probes.json: pns, 10 seeds, physiological frame) are then grouped by whether
the labels pass (fissure within T um of the theta peak). Nothing here changes a label, a model or a call.
Local diagnostic; writes results/label_qc.json.

    python qc5.py [--probes pstall_probes.json --out label_qc_pstall.json] [--vcfix]

--vcfix takes Visual Coding raw's theta peaks from the right-order inputs (powers_allen_vc_raw_vcfix.json,
vcfix5.py) instead of the scrambled v4 rows; use it whenever arms are compared, so that every arm is grouped on
the same probes.
"""
import argparse
import json

import numpy as np

RES = r"c:\Users\Z390\Desktop\jeremystats\Tool development\Sexton BroadBand\v5\results"
POWERS = RES + r"\powers_ibl_allen_vbn_allen_vc_raw_openscope_dandi_shield_001051.json"
POWERS_VCFIX = RES + r"\powers_allen_vc_raw_vcfix.json"
OFFSETS = {"allen_vbn": -50., "allen_vc_raw": -150., "openscope_dandi": -40.}   # relabel5 physio, um
THRESHOLDS = (100., 150., 200.)


def theta_peak(rec):
    t = np.array(rec["power"][1], float)
    t[np.asarray(rec["bad"], bool)] = np.nan
    if not np.isfinite(t).any():
        return None
    t = np.nan_to_num(t, nan=np.nanmin(t))
    sm = np.convolve(np.pad(t, 1, mode="edge"), np.ones(3) / 3, mode="valid")
    d = np.asarray(rec["depth"], float)
    return float(d[int(np.argmax(sm))] - d[0])


def mean(xs):
    return round(100 * float(np.mean(xs)), 2) if xs else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probes", default="pnsall_probes.json")
    ap.add_argument("--out", default="label_qc.json")
    ap.add_argument("--vcfix", action="store_true")
    a = ap.parse_args()
    pw = json.load(open(POWERS))
    if a.vcfix:
        fix = json.load(open(POWERS_VCFIX))
        missing = [u for u in pw if pw[u]["source"] == "allen_vc_raw" and u not in fix]
        if missing:
            raise RuntimeError("no right-order powers for %d Visual Coding raw records" % len(missing))
        pw = {u: (fix[u] if pw[u]["source"] == "allen_vc_raw" else r) for u, r in pw.items()}
    frames = {x["unit"]: x for x in json.load(open(RES + r"\frames\frames5.json"))["probes"]}
    ibl_own = json.load(open(RES + r"\ibl_theta_check.json"))["probes"]
    probes = json.load(open(RES + "\\" + a.probes))
    by_key = {}
    for unit, rec in pw.items():
        fr = frames.get(unit)
        if fr is None:
            continue
        fis = fr["refs"].get("fissure")
        peak = theta_peak(rec)
        info = dict(unit=unit, source=rec["source"], fissure=None if fis is None else fis + OFFSETS.get(rec["source"], 0.),
                    peak=peak)
        if rec["source"] == "ibl" and unit in ibl_own:
            info["peak_ibl"] = ibl_own[unit]["theta_peak_ibl"]
        by_key[rec["key"]] = info
    out = dict(thresholds=THRESHOLDS, offsets=OFFSETS, protocols={})
    for proto, splits in (("known_lab", ("f0", "f1", "f2", "f3", "f4")), ("new_lab_ibl", ("ibl",)),
                          ("new_lab_allen", ("allen",))):
        recs = [dict(x, **by_key[x["key"]]) for s in splits for x in probes.get(s, []) if x["key"] in by_key]
        recs = [x for x in recs if x["source"] != "ibl" or proto != "new_lab_allen"]
        block = {}
        for half, hk in (("tune", lambda x: x["fold"] < 2), ("report", lambda x: x["fold"] >= 2), ("all", lambda x: True)):
            g = [x for x in recs if hk(x)]
            res = dict(every=dict(probes=len(g), within1=mean([x["within1"] for x in g]),
                                  within40=mean([x["within40"] for x in g])))
            lab = [x for x in g if x["fissure"] is not None and x["peak"] is not None]
            res["with a labelled fissure"] = dict(probes=len(lab), within1=mean([x["within1"] for x in lab]),
                                                 within40=mean([x["within40"] for x in lab]))
            for t in THRESHOLDS:
                ok = [x for x in lab if abs(x["peak"] - x["fissure"]) <= t]
                bad = [x for x in lab if abs(x["peak"] - x["fissure"]) > t]
                res[f"pass {int(t)} um"] = dict(probes=len(ok), within1=mean([x["within1"] for x in ok]),
                                                within40=mean([x["within40"] for x in ok]),
                                                by_source={s: dict(probes=len([x for x in ok if x["source"] == s]),
                                                                   within1=mean([x["within1"] for x in ok if x["source"] == s]),
                                                                   within40=mean([x["within40"] for x in ok if x["source"] == s]))
                                                           for s in sorted({x["source"] for x in lab})})
                res[f"fail {int(t)} um"] = dict(probes=len(bad), within1=mean([x["within1"] for x in bad]),
                                                within40=mean([x["within40"] for x in bad]))
                own = [x for x in lab if "peak_ibl" in x]
                if own:
                    ok2 = [x for x in own if abs(x["peak_ibl"] - x["fissure"]) <= t]
                    res[f"IBL only, pass {int(t)} um by IBL's own theta power"] = dict(
                        probes=len(ok2), of=len(own), within1=mean([x["within1"] for x in ok2]),
                        within40=mean([x["within40"] for x in ok2]))
            block[half] = res
        out["protocols"][proto] = block
        for half in ("tune", "report", "all"):
            r = block[half]
            print(proto, half, "every", r["every"], "| pass150", {k: r["pass 150 um"][k] for k in ("probes", "within1", "within40")},
                  "| fail150", r["fail 150 um"])
    out["probes_file"], out["vcfix_powers"] = a.probes, a.vcfix
    json.dump(out, open(RES + "\\" + a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
