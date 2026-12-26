"""Independent pass over the same awake intervals and the weakly labeled mouse sets."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import multiprocessing
import signal

import numpy as np

from features import block_features, SAMPLES, GROUP, BLOCKS
from physiology import evidence
from policy import catalog, reject, frozen, legacy, sha, PIN
from io4 import digest, code, read, write, atomic, quota
from prepare import ROOT, OUT, token_id

WEAK = {"buzsaki_dandi": {"000003": 3, "000552": 0}, "singer_001371": {"001371": 0},
        "cp_002096": {"002096": 0}}
STOP = False


def optional(src, uid, m, rules):
    test, sealed, ban = rules
    if src not in WEAK or uid in sealed or (src,uid) in ban:
        return None
    s = m["spec"]
    did = s.get("dandiset")
    subject = s.get("subject", "")
    prefix = "buzsaki" if src == "buzsaki_dandi" else src
    if ((m["source"], m["unit"], s["source"], s["unit"]) != (src,uid,src,uid)
            or s.get("tier") != "D" or did not in WEAK[src] or s.get("include") is not True
            or s.get("flags") != [] or not s.get("awake") or not subject.startswith(prefix+"/")
            or subject in test or subject.split("/")[-1].lower() in ("", "nan", "none", "unknown")
            or s.get("species", "mouse").lower() not in ("mouse", "mus musculus")
            or s.get("state") != {"cp_002096":"states:WAKE", "singer_001371":"all",
                                  "buzsaki_dandi":"awake epochs from the lab scoring"}[src]
            or (m["fs"], m["win_n"], m.get("lfp_scale_v")) != (1250, 2560, .25e-6)):
        return None
    if did == "000552" and s["path"].split("/")[0] in ("sub-e14-2m3", "sub-e16-3m1"):
        return None
    claim = WEAK[src][did]
    if s.get("region") != ("dentate gyrus" if claim == 3 else "CA1"):
        return None
    legacy.check_allowed(src, uid, "train")
    return claim


def candidates():
    rules = frozen()
    base = read(OUT/"inventory.json")
    if base["policy"] != PIN or catalog(ROOT)[0] != base["rows"]:
        raise RuntimeError("Policy or inventory changed")
    ledger = read(OUT/"ledger.json")
    if not ledger["complete"] or ledger["inventory"] != digest(OUT/"inventory.json"):
        raise RuntimeError("Inconsistent inventory")
    result = []
    seen = {r["digest"] for r in base["rows"]}
    for r in base["rows"]:
        k = token_id(r, ledger["version"])
        if ledger["states"][k]["state"] == "done":
            result.append(dict(r, key=k, claim=-1))
    for src in WEAK:
        for file in sorted((ROOT/"shards"/src).glob("*/meta.json")):
            if file.resolve() != file or file.parent.name.endswith(".partial"):
                continue
            m = read(file)
            uid = file.parent.name
            claim = optional(src, uid, m, rules)
            if claim is None or m["digest_win_lfp"] in seen:
                continue
            seen.add(m["digest_win_lfp"])
            raw = digest(file)
            subject = m["spec"]["subject"]
            result.append(dict(source=src, unit=uid, subject=subject, mouse=subject, claim=claim,
                               tier="D", fold=legacy.mouse_fold(subject), key=sha(raw.encode()), meta=raw,
                               digest=m["digest_win_lfp"], n=m["n_rows"], nyquist=m["nyquist_hz"]))
    return result


def init():
    global rules
    rules = frozen()


def extract(r):
    src, uid = r["source"], r["unit"]
    folder = ROOT/"shards"/src/uid
    try:
        m = read(folder/"meta.json")
        if digest(folder/"meta.json") != r["meta"] or any((folder/f).is_symlink()
                for f in ("rows.npz", "windows.npz", "win_lfp.npy")):
            raise ValueError("Changed identity or linked files")
        weak = r["claim"] >= 0
        if (optional(src,uid,m,rules) != r["claim"] if weak else reject(src,uid,m,rules)):
            raise ValueError("Recording no longer permitted")
        with np.load(folder/"rows.npz") as z:
            d, bad = z["depth_um"].astype("f"), z["bad"].astype(bool)
            y, sub = z["layer"].astype("i"), z["subfield"].astype("i")
        if len(d)<6 or (~bad).sum()<4 or d[-1]-d[0]>4120:
            return dict(state="skipped", reason="geometry")
        if weak and any(v not in (-1,9) for v in y):
            raise ValueError("Weak set carried unexpected layer labels")
        if weak:
            with np.load(folder/"windows.npz") as w:
                starts = w["start_pack"]
            ids, last = [], -SAMPLES
            for i in np.argsort(starts):
                if starts[i] >= last+SAMPLES:
                    ids.append(i)
                    last = int(starts[i])
            ids = ids[:min(BLOCKS,len(ids)//GROUP)*GROUP]
        else:
            with np.load(OUT/"tokens"/(r["key"]+".npz")) as z:
                ids = z["indices"]
        if len(ids)<GROUP:
            return dict(state="skipped", reason="short")
        raw = np.load(folder/"win_lfp.npy", mmap_mode="r", allow_pickle=False)
        if raw.dtype != np.int16 or raw.shape != (m["n_windows"], len(d), SAMPLES):
            raise ValueError("Window mismatch")
        extra, base, counts = [], [], []
        for start in range(0, len(ids), GROUP):
            block = raw[ids[start:start+GROUP]].astype("f")*.25
            aux, count = evidence(block, d, bad, r["nyquist"])
            extra.append(aux)
            counts.append(count)
            if weak:
                base.append(block_features(block, d, bad, r["nyquist"]))
        arr = np.stack(extra)
        file = OUT/"aux"/(r["key"]+".npz")
        with atomic(file) as stream:
            np.savez_compressed(stream, aux=arr.astype("e"), counts=counts, indices=ids,
                                x=np.asarray(base, "e"), y=y, sub=sub, depth=d, bad=bad)
        return dict(state="done", bytes=file.stat().st_size, sha256=digest(file), events=sum(counts),
                    ica=int(arr[:,:,5].any()), ds=int(arr[:,:,10].any()), hilus=int(9 in y))
    except Exception as exc:
        return dict(state="error", error=repr(exc))


def stop(*_):
    global STOP
    STOP = True


if __name__ == "__main__":
    signal.signal(signal.SIGUSR1, stop)
    signal.signal(signal.SIGTERM, stop)
    print("Quota", quota())
    rows = candidates()
    print("Inventory", Counter(r["source"] for r in rows))
    file = OUT/"aux.json"
    manifest = dict(code=code(), config=dict(group=GROUP, blocks=BLOCKS), policy=PIN, rows=rows,
                    ledger=digest(OUT/"ledger.json"), states={}, complete=False)
    old = read(file) if file.exists() else None
    if old:
        if old["rows"] != rows or any(old["code"][k]!=manifest["code"][k] for k in
                                     ("v4/augment.py", "v4/physiology.py", "v4/features.py", "v4/policy.py")):
            raise RuntimeError("Changed inputs")
        if old["complete"]:
            print("Complete")
            raise SystemExit()
        manifest["states"] = old["states"]
    states = manifest["states"]
    todo = [r for r in rows if states.get(r["key"],{}).get("state") not in ("done","skipped")]
    with ProcessPoolExecutor(12, mp_context=multiprocessing.get_context("fork"), initializer=init) as pool:
        for i in range(0,len(todo),60):
            if STOP:
                raise SystemExit(75)
            quota()
            batch = todo[i:i+60]
            for r, rec in zip(batch,pool.map(extract,batch)):
                k = r["key"]
                states[k] = dict(rec, attempts=1+states.get(k,{}).get("attempts",0))
                if rec["state"]=="error":
                    print(k, rec["error"])
            write(file,manifest)
            print(i+len(batch), Counter(v["state"] for v in states.values()))
    if any(s["state"]=="error" for s in states.values()):
        raise SystemExit(1)
    manifest["complete"]=True
    write(file,manifest)
    for src in sorted({r["source"] for r in rows}):
        entries = [states[r["key"]] for r in rows if r["source"]==src and states[r["key"]]["state"]=="done"]
        print(src, len(entries), {k:sum(e[k] for e in entries) for k in ("ica","ds","hilus","bytes")})
