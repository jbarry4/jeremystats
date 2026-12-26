"""One admission path for public development data. A failure precedes any signal access."""
import csv
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
V3 = HERE.parent / "v3"
sys.path.insert(0, str(V3))
from sexton import data as legacy

IBL = ("ibl", "ibl_agg")
ALLEN = ("allen_vc_raw", "allen_vbn", "openscope_dandi", "shield_001051")
AERY, SHUMAN = "aeryjones2021_000165", "shuman_000638"
SOURCES = IBL + ALLEN + (SHUMAN, AERY, "steinmetz")
MAIN = ("ibl",) + ALLEN
OPEN = {"000248", "000563", "001191", "001637", "001568", "000690"}
TEST_HASH = "5e0cc9303945acca4a59edc59b733518358a668c5bf8b0b8aaa88f09a2c79be4"
PIN = {"test_set.json": "4c09751fb3943b9a8754a3be57538ae2fe0fd1ed53d03eb2ff725d4d016ae3b3",
       "EXCLUDED_MUTANTS.csv": "6e1f6e7f7b10fe4d9c2f980e31303467ae408a935652fc6b2cdd5fe7dc5c1aec",
       "public_exclusions.csv": "00b280799b9cfe06269139911514f4ee811077b6499f22c33ad3e3e7f3469d1e"}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def mouse(subject):
    # The Allen portal and DANDI sometimes give the same subject distinct source prefixes.
    prefix, _, name = subject.partition("/")
    if prefix in ALLEN + ("allen_vc",):
        return "allen/" + name
    return subject


def frozen():
    for name, digest in PIN.items():
        if sha((V3 / name).read_bytes()) != digest:
            raise RuntimeError(f"Policy file changed. Review and repin {name} before any reads.")
    t = json.loads((V3 / "test_set.json").read_bytes())
    if sha(json.dumps(t["all_mice"]).encode()) != TEST_HASH or t["hash"] != TEST_HASH:
        raise RuntimeError("Frozen split mismatch")
    ban = set()
    for file in ("EXCLUDED_MUTANTS.csv", "public_exclusions.csv"):
        with (V3 / file).open(encoding="utf8", newline="") as f:
            ban.update((r["source"], r["unit"]) for r in csv.DictReader(f))
    return ({mouse(s) for s in t["all_mice"]},
            {u for units in t["units"].values() for u in units}, ban)


def reject(src, uid, m, rules):
    test, sealed_units, ban = rules
    if src not in SOURCES or uid in sealed_units or (src, uid) in ban:
        return "sealed_or_excluded"
    s = m["spec"]
    if (m["unit"], m["source"], s["unit"], s["source"]) != (uid, src, uid, src):
        raise ValueError("Inconsistent shard identity")
    sub = s.get("subject", "")
    if not sub or "/" not in sub or any(
            x.strip().lower() in {"", "nan", "none", "unknown", "null", "na"} for x in sub.split("/")):
        return "unknown_mouse"
    if mouse(sub) in test:
        return "test_mouse"
    expected = {AERY: "aeryjones2021", SHUMAN: "shuman", "allen_vc_raw": "allen_vc",
                "ibl_agg": "ibl"}.get(src, src)
    if sub.split("/")[0] != expected or (src in IBL and len(sub.split("/")) != 3):
        return "unexpected_identity"
    if s.get("include") is not True or s.get("flags") != [] or not s.get("state", "").startswith("awake "):
        return "unconfirmed"
    if s.get("species", "mouse").lower() not in ("mouse", "mus musculus"):
        return "species"
    if src == AERY and (s.get("pharmacology", "").strip().lower() != "vehicle" or s.get("dandiset") != "000165"):
        return "not_vehicle"
    if src == SHUMAN and (s.get("group") != "control" or s.get("dandiset") != "000638"):
        return "not_control"
    if src == "openscope_dandi" and s.get("dandiset") not in OPEN:
        return "unapproved_dandiset"
    if src == "shield_001051" and s.get("dandiset") != "001051":
        return "unapproved_dandiset"
    if s.get("tier") not in ("A", "B", "C") or not m.get("lfp", True) or m["n_windows"] < 12:
        return "insufficient"
    if m["fs"] != 1250 or m["win_n"] != 2560 or m["lfp_scale_v"] != 0.25e-6:
        raise ValueError("Unexpected sample rate, window length or units")
    legacy.check_allowed(src, uid, "train")
    return None


def catalog(root):
    from collections import Counter
    rules = frozen()
    refused, keep, seen = Counter(), [], set()
    for src in SOURCES:
        for path in sorted((root / "shards" / src).glob("*/meta.json")):
            folder = path.parent
            uid = folder.name
            if uid.endswith(".partial"):
                continue
            if folder.resolve() != folder or path.is_symlink():
                raise ValueError("Linked shard")
            raw = path.read_bytes()
            m = json.loads(raw)
            why = reject(src, uid, m, rules)
            if why:
                refused[src + "/" + why] += 1
                continue
            s = m["spec"]
            key = s.get("dedupe")
            if not key:
                raise ValueError(f"No dedupe key for {uid}")
            # Aery Jones reused a shank across different recording sessions.
            if src == AERY:
                key += "/" + s["session"]
            keys = {"record/" + key, "signal/" + m["digest_win_lfp"]}
            if keys & seen:
                refused[src + "/duplicate"] += 1
                continue
            seen.update(keys)
            keep.append(dict(source=src, unit=uid, subject=s["subject"], mouse=mouse(s["subject"]),
                             tier=s["tier"], fold=legacy.mouse_fold(s["subject"]),
                             meta=sha(raw), digest=m["digest_win_lfp"], n=m["n_rows"],
                             nwin=m["n_windows"], nyquist=m["nyquist_hz"]))
    # Keep all alternate spellings of one physical mouse in a single development fold.
    folds = {}
    for r in keep:
        r["fold"] = folds.setdefault(r["mouse"], r["fold"])
    return keep, dict(refused)
