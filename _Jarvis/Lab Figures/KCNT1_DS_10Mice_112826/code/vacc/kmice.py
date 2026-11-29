"""The KCNT1 mice of this run, read once from kmice.json (KMICE, or the file beside this one, or one folder up).

  import kmice
  kmice.LABS   ['m1619', 'm526', ...] in genotype order (WT, Het, Hom), as in kmice.json
  kmice.GENO   lab -> 'WT' / 'Het' / 'Hom';  kmice.DOSE  lab -> 0 / 1 / 2;  kmice.SEX  lab -> 'F' / 'M'
  kmice.GIDS   lab -> recording gid;  kmice.WT, kmice.HET, kmice.HOM  the labs of each genotype
"""
import json
import os

_here = os.path.dirname(os.path.abspath(__file__))
_cands = [os.environ.get("KMICE"), os.path.join(_here, "kmice.json"), os.path.join(_here, "..", "kmice.json")]
_path = next(p for p in _cands if p and os.path.isfile(p))
KM = json.load(open(_path, encoding="utf-8"))["mice"]
LABS = [m["lab"] for m in KM]
GENO = {m["lab"]: m["geno"] for m in KM}
DOSE = {m["lab"]: float(m["dose"]) for m in KM}
SEX = {m["lab"]: m["sex"] for m in KM}
GIDS = {m["lab"]: m["gid"] for m in KM}
ENTRY = {m["lab"]: m["entry"] for m in KM}
SESSION = {m["lab"]: m["session"] for m in KM}
DATE = {m["lab"]: m["date"] for m in KM}
WT = [l for l in LABS if GENO[l] == "WT"]
HET = [l for l in LABS if GENO[l] == "Het"]
HOM = [l for l in LABS if GENO[l] == "Hom"]
