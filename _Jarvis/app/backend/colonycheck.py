"""
colonycheck.py -- the weekly report's sanity check (the user, 2026-12-11).

"Mark any mismatches with VOS and the Lab Operations schedule": once a week,
alongside "Last 7 days' work", Jarvis lays the lab's four records of the
colony side by side and lists where they disagree:

  1. The schedule and VOS. A perfusion or euthanasia on the schedule whose
     mouse is still on an active VOS cage card; a mouse alive on the
     schedule that is on no card; a card's mouse with no row on the
     schedule; a mouse SoftMouse has ended that the schedule never did.
  2. Genotyping. The schedule's YH / PV / SST against SoftMouse (where the
     results come from); a tail snip with no YH result three weeks on; a
     card's strain line against the schedule's PV / SST; sex on the card or
     in SoftMouse against the schedule.
     Mouse and problem only, NEVER the genotype itself: the report goes to
     the lab and the PI, and the user does not want YH results in front of
     them (2026-12-11, "Mouse + problem only").
  3. Recordings. Every recording folder under netfiles' Jeremy3/KCNT1
     against the schedule's probe columns (date + sessions). On netfiles but
     not on the schedule; on the schedule but not on netfiles -- which
     means Room 010's daily upload did not run, or the recording did not
     happen and the schedule was not updated. Only a day that has passed
     can be missing: a probe date still ahead is a plan, not a gap.
  4. Mice over 40 weeks old that are still alive (the user, same day).

Read-only everywhere: the schedule by its public CSV link, VOS and SoftMouse
on their saved sessions (each falls back to its last saved census, and says
how old that is), netfiles by listing folders. Nothing is written to any of
them, and nothing VOS prints is kept: its cards carry phone numbers, so the
PDF goes to a temporary folder and is deleted.
"""
from __future__ import annotations

import contextlib
import csv
import glob
import io
import json
import os
import re
import shutil
import tempfile
import time
from datetime import date, datetime, timedelta

NETFILES_KCNT1 = r"\\netfiles03.uvm.edu\bigdata_jbarry\Jeremy3\KCNT1"
SKIP_FOLDERS = ("TEST-DEBUG",)

OLD_WEEKS = 40
SNIP_WAIT_DAYS = 21          # a tail snip's result is overdue after this
GRACE_DAYS = 2               # a perfusion reaches VOS, a recording netfiles
KNOWN = {"wt": "WT", "het": "Het", "hom": "Hom"}
PROBE_RE = re.compile(r"^(H\d+)\s+(probe|opto)\b", re.I)


# --- small readers ------------------------------------------------------------------------

def mouse_key(v):
    """'0531', 'M-531', 'm531', '531' -> '531'; None if there is no number."""
    m = re.search(r"(\d+)", str(v or ""))
    return str(int(m.group(1))) if m else None


def sheet_date(v, today):
    """The schedule's dates as it writes them: 9/29, 09/02/26, 8/18/2026.
    A date with no year is the latest one not far in the future."""
    t = str(v or "").strip()
    m = re.match(r"^(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?$", t)
    if not m:
        m2 = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", t)
        if not m2:
            return None
        try:
            return date(int(m2.group(1)), int(m2.group(2)), int(m2.group(3)))
        except ValueError:
            return None
    mo, d, y = int(m.group(1)), int(m.group(2)), m.group(3)
    try:
        if y:
            y = int(y)
            return date(y + 2000 if y < 100 else y, mo, d)
        got = date(today.year, mo, d)
        return got if got <= today + timedelta(days=60) else date(today.year - 1, mo, d)
    except ValueError:
        return None


def _day(d, year=True):
    if not d:
        return "?"
    return "%d/%d/%02d" % (d.month, d.day, d.year % 100) if year else "%d/%d" % (d.month, d.day)


def _geno(v):
    return KNOWN.get(str(v or "").strip().lower())


def _sex(v):
    t = str(v or "").strip().lower()
    return "F" if t.startswith("f") else "M" if t.startswith("m") else None


def sessions_of(text):
    """'s04, s03, s02' -> {2, 3, 4}; 'x' or '' -> set()."""
    return {int(n) for n in re.findall(r"\bs0*(\d+)\b", str(text or ""), re.I)}


def _runs(nums):
    """[1, 2, 3, 7] -> 's1-s3, s7'."""
    nums, out = sorted(set(nums)), []
    i = 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append("s%d" % nums[i] if i == j else "s%d\u2013s%d" % (nums[i], nums[j]))
        i = j + 1
    return ", ".join(out)


# --- the schedule -------------------------------------------------------------------------

def read_sheet(text, today):
    """{mouse: row} from the schedule's CSV. Each row keeps what the checks
    need, with its probe columns as (name, date, sessions)."""
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return {}
    head = [h.strip() for h in rows[0]]
    first = {}
    for i, h in enumerate(head):
        first.setdefault(h, i)
    probes = []
    for i, h in enumerate(head):
        if PROBE_RE.match(h) and head[i + 1:i + 4] == ["Time", "Lead", "Sessions"]:
            probes.append((h, i, i + 3))
    # Every procedure column (a name followed by Time and Lead) but the tail
    # snips: a mouse with none of them filled in is "untouched".
    work = [i for i, h in enumerate(head)
            if h and h not in ("Time", "Lead", "Sessions") and head[i + 1:i + 3] == ["Time", "Lead"]
            and not h.lower().startswith("tail snip")]
    out = {}
    for r in rows[1:]:
        if not r or not r[0].strip():
            continue
        get = lambda name: (r[first[name]].strip()          # noqa: E731
                            if name in first and first[name] < len(r) else "")
        key = mouse_key(r[0])
        if not key:
            continue
        rec = {
            "id": r[0].strip(), "cage": get("Cage ID"), "sex": get("Sex"),
            "yh": get("YH"), "pv": get("PV"), "sst": get("SST"), "role": get("Role"),
            "alive": get("Alive").lower() in ("yes", "y", "true"),
            "dob": sheet_date(get("DOB"), today), "weeks": get("Age (weeks)"),
            "snip1": sheet_date(get("Tail Snip #1"), today),
            "perfuse": sheet_date(get("Perfuse"), today),
            "euthanize": sheet_date(get("Euthanize"), today),
            "probes": [],
            "touched": any(i < len(r) and r[i].strip() for i in work),
        }
        for name, di, si in probes:
            d = sheet_date(r[di] if di < len(r) else "", today)
            s = sessions_of(r[si] if si < len(r) else "")
            if d or s:
                rec["probes"].append({"what": name, "day": d, "sessions": s})
        out.setdefault(key, rec)        # a duplicate row is the importer's to report
    return out


# --- VOS ----------------------------------------------------------------------------------

def _vos_saved():
    """The newest census a VOS sync kept: [[id, cage, dob, sex, strain]]."""
    from . import vos
    paths = sorted(glob.glob(os.path.join(vos.HISTORY, "*.json")))
    for p in reversed(paths):
        try:
            with open(p, encoding="utf-8") as fh:
                d = json.load(fh)
        except (OSError, ValueError):
            continue
        if d.get("census"):
            return d["census"], (d.get("date") or os.path.basename(p)[:10])
    return None, None


def read_vos():
    """{"mice": {id: {cage, sex, strain}}, "fresh", "as_of", "why", "issues"}.

    Fresh is the same read a VOS sync makes (the active X6-041 cages, their
    cards printed in a headless Chrome on the saved cookies, the lab's
    parser), into a temporary folder that is deleted after."""
    from . import vos
    why = None
    census, issues = None, []
    if vos.RUN.get("running"):
        why = "a VOS sync was running"
    else:
        tmp = tempfile.mkdtemp(prefix="jarvis-vos-check-")
        try:
            ok = vos.check_session()
            if not ok:
                raise RuntimeError("VOS's sign-in has lapsed")
            ids, _expected = vos._list_cages()
            if not ids:
                raise RuntimeError("VOS listed no active cages")
            b = vos._Browser(headless=True)
            try:
                b.load_cookies()
                url = vos.BASE + "/cage_cards/print?" + "&".join(
                    "cage_ids%5B%5D=" + i for i in ids)
                href = b.tab.go(url, settle=3, limit=120)
                if not vos._signed_in_url(href):
                    raise RuntimeError("VOS signed Jarvis out")
                import base64
                pdf = base64.b64decode(b.tab.call("Page.printToPDF", {
                    "printBackground": False, "preferCSSPageSize": True,
                    "paperWidth": 8.5, "paperHeight": 11}, timeout=180)["data"])
                b.save_cookies()
            finally:
                b.close()
            path = os.path.join(tmp, "cards.pdf")
            with open(path, "wb") as fh:
                fh.write(pdf)
            parser = vos._load_parser()
            with contextlib.redirect_stdout(io.StringIO()):
                records = parser.parse_pdf(path)
            kept, issues, _skipped = vos.sort_cards(records)
            census = [[str(r["Extracted Sorting ID"]), r["Cage Card"], "", r["Sex"],
                       r.get("Strain", "")] for r in kept]
        except Exception as e:                           # noqa: BLE001
            why = str(e)[:200]
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    if census is not None:
        as_of, fresh = datetime.now().astimezone().isoformat(timespec="minutes"), True
    else:
        census, as_of = _vos_saved()
        fresh = False
        if census is None:
            return {"mice": None, "fresh": False, "as_of": None,
                    "why": why or "no VOS census is kept", "issues": []}
    mice = {}
    for row in census:
        k = mouse_key(row[0])
        if k:
            m = mice.setdefault(k, {"cages": [], "sex": row[3], "strain": row[4] if len(row) > 4 else ""})
            if row[1] not in m["cages"]:
                m["cages"].append(row[1])
    return {"mice": mice, "fresh": fresh, "as_of": as_of, "why": why,
            "issues": [i["text"] for i in issues]}


# --- SoftMouse ----------------------------------------------------------------------------

def _sm_saved():
    from . import softmouse
    paths = sorted(glob.glob(os.path.join(softmouse.HISTORY, "*.json")))
    for p in reversed(paths):
        try:
            with open(p, encoding="utf-8") as fh:
                d = json.load(fh)
        except (OSError, ValueError):
            continue
        if d.get("list"):
            live = [{"tag": r[0], "genotype": r[2] if len(r) > 2 else "", "sex": ""}
                    for r in d["list"] if r and r[0]]
            ended = [{"tag": r[0], "enddate": r[1], "endtype": r[2]}
                     for r in d.get("ended_list") or [] if r and r[0]]
            return live, ended, (d.get("date") or os.path.basename(p)[:10])
    return None, None, None


def read_softmouse():
    """{"live": [{tag, genotype, sex}], "ended": [{tag, enddate, endtype}],
    "fresh", "as_of", "why"}: the Mouse List on the saved session, or the
    last list a sync kept."""
    from . import softmouse as sm
    why = None
    try:
        sm._ensure_session()
        first = sm._list_page(1)
        mice, pages = list(first["list"]), int(first.get("total") or 1)
        for p in range(2, pages + 1):
            mice += sm._list_page(p)["list"]
        if len({m.get("id") for m in mice}) != int(first.get("records") or 0):
            raise RuntimeError("SoftMouse's list came back short")
        live = [{"tag": sm._text(m, "physicaltag"), "genotype": sm._text(m, "genotype"),
                 "sex": sm._text(m, "sex")} for m in mice if sm._live(m)]
        ended = [{"tag": sm._text(m, "physicaltag"), "enddate": sm._text(m, "enddate"),
                  "endtype": sm._text(m, "endtype")} for m in mice if not sm._live(m)]
        return {"live": live, "ended": ended, "fresh": True,
                "as_of": datetime.now().astimezone().isoformat(timespec="minutes"), "why": None}
    except Exception as e:                               # noqa: BLE001
        why = str(e)[:200] or e.__class__.__name__
    live, ended, as_of = _sm_saved()
    return {"live": live, "ended": ended or [], "fresh": False, "as_of": as_of, "why": why}


def sm_genes(geno):
    """'YH(het), PV-Cre(WT)' -> {'yh': 'Het', 'pv': 'WT', 'sst': None}."""
    g = str(geno or "")

    def pick(rx):
        m = re.search(rx, g, re.I)
        return _geno(m.group(1)) if m else None
    return {"yh": pick(r"YH\s*\(([^)]+)\)"), "pv": pick(r"PV-Cre\s*\(([^)]+)\)"),
            "sst": pick(r"SST-Cre\s*\(([^)]+)\)")}


# --- netfiles -----------------------------------------------------------------------------

MONTHS = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun",
                                             "jul", "aug", "sep", "oct", "nov", "dec"))}
SESSION_RE = re.compile(r"(?:^|[^a-z])s0*(\d{1,2})(?=[^\d]|$)", re.I)


def _term_year(term):
    """"Summer'24" -> 2024, "EarlyRecs_2023" -> 2023, else None."""
    m = re.search(r"'(\d{2})\b", term) or re.search(r"(20\d{2})", term)
    if not m:
        return None
    y = int(m.group(1))
    return y + 2000 if y < 100 else y


def _folder_day(name, year=None):
    """A recording folder's day, from any of the ways the rigs and people
    have named one: 2026-06-29_13-38-08, ..._s1_062926, ..._s1apr11,
    ...s9sept12 (the year then comes from the term folder)."""
    n = name.strip()
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", n)
    try:
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        m = re.search(r"s\d{1,2}_?(\d{2})(\d{2})(\d{2})(?:\D|$)", n, re.I)
        if m:
            return date(2000 + int(m.group(3)), int(m.group(1)), int(m.group(2)))
        m = re.search(r"s\d{1,2}_?([a-z]{3})[a-z]?_?(\d{1,2})(?:\D|$)", n, re.I)
        if m and year and m.group(1).lower() in MONTHS:
            return date(year, MONTHS[m.group(1).lower()], int(m.group(2)))
    except ValueError:
        return None
    return None


def _folder_mouse(name):
    """The mouse a folder under a term is for: KCNT1_m0520, Kcnt1_416,
    Knct1_414, kcnt1_834_optp, KCNT1_m522 _pilot_opto, and the ones with a
    genotype written into the name. None for a folder that names no mouse
    (HF1_..., "WTunknown")."""
    n = name.strip()
    if re.match(r"^hf\d", n, re.I) or re.match(r"^\d{4}-\d{2}-\d{2}", n):
        return None
    rest = re.sub(r"^k[a-z]{2,4}1", "", n, flags=re.I)
    if rest == n:
        return None
    m = re.search(r"(?:^|[_\s]|m|wt|hom|het)0*(\d{2,4})(?=$|[_\s])", rest, re.I)
    return str(int(m.group(1))) if m else None


def read_netfiles(root=NETFILES_KCNT1):
    """{"mice": {mouse: [{"s": n|None, "day": date|None, "where": rel}]},
    "loose": [rel, ...], "unnamed": n, "why": None|str}. Folder names
    only: nothing is opened."""
    out, loose, unnamed = {}, [], 0
    try:
        terms = sorted(os.listdir(root))
    except OSError as e:
        return {"mice": None, "loose": [], "unnamed": 0,
                "why": "netfiles could not be read here (%s)" % e}
    for term in terms:
        tp = os.path.join(root, term)
        if term in SKIP_FOLDERS or not os.path.isdir(tp):
            continue
        year = _term_year(term)
        try:
            names = os.listdir(tp)
        except OSError:
            continue
        for name in names:
            p = os.path.join(tp, name)
            if not os.path.isdir(p):
                continue
            key = _folder_mouse(name)
            if not key:
                if re.match(r"^\d{4}-\d{2}-\d{2}", name):
                    loose.append(term + "/" + name)
                else:
                    unnamed += 1
                continue
            try:
                subs = os.listdir(p)
            except OSError:
                continue
            for sub in subs:
                if not os.path.isdir(os.path.join(p, sub)):
                    continue
                sn = SESSION_RE.search(re.sub(r"^k[a-z]{2,4}1", "", sub, flags=re.I))
                day = _folder_day(sub, year)
                if not sn and not day:
                    continue
                # A day written as "apr11" took its year from the term folder,
                # and the 2023 recordings were copied into Summer'24 -- so its
                # year is a guess, matched by month and day alone.
                md = bool(day) and not re.search(r"\d{4}-\d{2}-\d{2}|s\d{1,2}_?\d{6}", sub, re.I)
                out.setdefault(key, []).append({"s": int(sn.group(1)) if sn else None, "day": day,
                                                "md": md, "where": term + "/" + name + "/" + sub})
    return {"mice": out, "loose": sorted(loose), "unnamed": unnamed, "why": None}


# --- the checks ---------------------------------------------------------------------------

def _item(mouse, text):
    return {"mouse": mouse, "text": text}


def check_vos(sheet, vosr, smr, today):
    """A perfusion or euthanasia the schedule has that VOS has not caught up
    with. The lab does not keep dead/alive in SoftMouse, so it is not asked.
    Rows for new VOS mice and RETIRED for mice off the cards are Jarvis's
    own job (weekly.upkeep), reported there, not here."""
    items = []
    vm = vosr.get("mice")
    if vm is None:
        return items
    for k, r in sorted(sheet.items(), key=lambda kv: int(kv[0])):
        done = [(w, d) for w, d in (("perfused", r["perfuse"]), ("euthanized", r["euthanize"])) if d]
        past = [(w, d) for w, d in done if d <= today - timedelta(days=GRACE_DAYS)]
        if past and k in vm:
            w, d = past[0]
            items.append(_item(r["id"], "%s %s on the schedule; still on %s in VOS"
                               % (w, _day(d), " and ".join(vm[k]["cages"]))))
    return items


def check_genotypes(sheet, vosr, smr, today):
    """Mouse and problem only -- never a genotype's value (see the top)."""
    items = []
    vm = vosr.get("mice") or {}
    # Every SoftMouse mouse: the lab does not end mice there.
    sm_live = {}
    for m in (smr.get("live") or []) + (smr.get("ended") or []):
        k = mouse_key(m["tag"])
        if k:
            sm_live.setdefault(k, []).append(m)
    for k, r in sorted(sheet.items(), key=lambda kv: int(kv[0])):
        if not r["alive"] and k not in sm_live and k not in vm:
            continue
        probs = []
        sm = sm_live.get(k, [])[:1]
        sm_yh = sm and sm_genes(sm[0].get("genotype") or "")["yh"]
        # Not snipped, or snipped under three weeks ago: no result is due yet
        # (a new litter is not a problem; the snip check above takes over).
        due = bool(r["snip1"]) and r["snip1"] <= today - timedelta(days=SNIP_WAIT_DAYS)
        if r["alive"] and r["snip1"] and r["snip1"] <= today - timedelta(days=SNIP_WAIT_DAYS) \
                and not _geno(r["yh"]) and not sm_yh:
            probs.append("tail snipped %s, still no YH result in SoftMouse (%d weeks)"
                         % (_day(r["snip1"]), (today - r["snip1"]).days // 7))
        # Copying SoftMouse's genotypes onto the schedule is Jarvis's job
        # (weekly.upkeep); a result the schedule already had that SoftMouse
        # contradicts is held for a person and reported there.
        for m in sm:
            if r["alive"] and due and not str(m.get("genotype") or "").strip():
                probs.append("no genotype in SoftMouse")
            s_sm, s_us = _sex(m.get("sex")), _sex(r["sex"])
            if s_sm and s_us and s_sm != s_us:
                probs.append("sex is %s on the schedule, %s in SoftMouse" % (s_us, s_sm))
        if len(sm_live.get(k, [])) > 1:
            probs.append("tag on %d mice in SoftMouse" % len(sm_live[k]))
        v = vm.get(k)
        if v:
            strain = str(v.get("strain") or "").lower()
            for gene, label, mark in (("pv", "PV", "pv-cre"), ("sst", "SST", "sst-cre")):
                ours = _geno(r[gene])
                if mark in strain and not ours and due:
                    probs.append("card strain carries %s-Cre, the schedule has no %s result"
                                 % (label, label))
                elif strain and mark not in strain and ours in ("Het", "Hom"):
                    probs.append("schedule has a %s result, the card strain has no %s-Cre"
                                 % (label, label))
            s_v, s_us = _sex(v.get("sex")), _sex(r["sex"])
            if s_v and s_us and s_v != s_us:
                probs.append("sex is %s on the schedule, %s on the VOS card" % (s_us, s_v))
        if probs:
            items.append(_item(r["id"], "; ".join(dict.fromkeys(probs))))
    return items


def check_recordings(sheet, net, today):
    """(items, not_yet): the two directions, and how many probe days are
    still ahead (a plan, never a gap)."""
    items, not_yet = [], 0
    nm = net.get("mice") or {}
    cutoff = today - timedelta(days=GRACE_DAYS - 1)
    for k in sorted(set(nm) | {k for k, r in sheet.items() if r["probes"]}, key=int):
        r = sheet.get(k)
        recs = nm.get(k, [])
        if r is None:
            days = sorted({x["day"] for x in recs if x["day"] and not x["md"]})
            span = ("" if not days else " (%s)" % _day(days[0]) if len(days) == 1
                    else " (%s to %s)" % (_day(days[0]), _day(days[-1])))
            items.append(_item(k, "%d recording folder%s on netfiles%s, but no row on the schedule"
                               % (len(recs), "" if len(recs) == 1 else "s", span)))
            continue

        def near(a, b, slack=1, loose=False):
            """Within `slack` days; `loose` also forgives the year (a folder
            whose year was guessed, or typed a year off: 1609's "071625")."""
            if a is None or b is None:
                return False
            if abs((a - b).days) <= slack:
                return True
            if loose:
                for y in (b.year - 1, b.year, b.year + 1):
                    try:
                        if abs((a.replace(year=y) - b).days) <= slack:
                            return True
                    except ValueError:
                        pass
            return False
        # Schedule -> netfiles.
        missing = []
        for p in r["probes"]:
            if p["day"] and p["day"] > today - timedelta(days=1):
                not_yet += 1
                continue
            if p["sessions"]:
                for s in sorted(p["sessions"]):
                    hit = [x for x in recs if x["s"] == s]
                    if p["day"]:
                        hit = [x for x in hit if x["day"] is None
                               or near(x["day"], p["day"], 3, loose=True)]
                    if not hit and (p["day"] is None or p["day"] <= cutoff):
                        missing.append((p["what"], p["day"], s))
            elif p["day"] and p["day"] <= cutoff and \
                    not any(near(x["day"], p["day"], loose=x["md"]) for x in recs):
                missing.append((p["what"], p["day"], None))
        if missing:
            parts = []
            for what in dict.fromkeys(m[0] for m in missing):
                ss = [m[2] for m in missing if m[0] == what and m[2] is not None]
                d = next(m[1] for m in missing if m[0] == what)
                parts.append("%s%s%s" % (what, " " + _day(d) if d else "",
                                         (" " + _runs(ss)) if ss else ""))
            items.append(_item(r["id"], "on the schedule, not on netfiles: %s" % "; ".join(parts)))
        # Netfiles -> schedule.
        extra = []
        for x in recs:
            ok = False
            for p in r["probes"]:
                if x["s"] is not None and x["s"] in p["sessions"] and \
                        (p["day"] is None or x["day"] is None
                         or near(x["day"], p["day"], 3, loose=True)):
                    ok = True
                elif not p["sessions"] and near(x["day"], p["day"], loose=x["md"]):
                    ok = True
                elif x["s"] is None and near(x["day"], p["day"], loose=x["md"]):
                    ok = True
            if not ok:
                extra.append(x)
        if extra:
            ss = [x["s"] for x in extra if x["s"] is not None]
            days = sorted({x["day"] for x in extra if x["day"]})
            _d = lambda d: _day(d, year=not any(x["md"] and x["day"] == d for x in extra))  # noqa: E731
            what = (_runs(ss) if ss else "%d folder%s" % (len(extra), "" if len(extra) == 1 else "s"))
            shown = list(dict.fromkeys(_d(d) for d in days))
            items.append(_item(r["id"], "on netfiles, not on the schedule: %s%s" % (
                what, " (%s)" % (shown[0] if len(shown) == 1 else
                                 "%s to %s" % (shown[0], shown[-1])) if shown else "")))
    return items, not_yet


def check_old(sheet, today):
    items = []
    for k, r in sorted(sheet.items(), key=lambda kv: int(kv[0])):
        if not r["alive"]:
            continue
        weeks = None
        if r["dob"]:
            weeks = (today - r["dob"]).days / 7.0
        else:
            try:
                weeks = float(r["weeks"])
            except (TypeError, ValueError):
                weeks = None
        if weeks is not None and weeks > OLD_WEEKS:
            items.append(_item(r["id"], "%d weeks old%s%s%s" % (
                int(weeks), ", " + r["role"] if r["role"] else "",
                ", " + r["cage"] if r["cage"] else "",
                ", untouched (nothing on the schedule)" if not r.get("touched") else "")))
    return items


def old_cages(sheet, today):
    """Cages whose every live mouse is over OLD_WEEKS and untouched: the ones
    that can go whole (the lab is charged per cage). [(cage, [ids])], the
    smallest first."""
    cages = {}
    for r in sheet.values():
        if r["alive"] and r["cage"] and not r["cage"].upper().startswith("RETIRED"):
            cages.setdefault(r["cage"], []).append(r)
    out = []
    for cage, rs in cages.items():
        def weeks(r):
            if r["dob"]:
                return (today - r["dob"]).days / 7.0
            try:
                return float(r["weeks"])
            except (TypeError, ValueError):
                return None
        if all((weeks(r) or 0) > OLD_WEEKS and not r.get("touched") for r in rs):
            out.append((cage, sorted((r["id"] for r in rs), key=lambda x: int(mouse_key(x) or 0))))
    out.sort(key=lambda c: (len(c[1]), c[0]))
    return out


# --- the whole check ----------------------------------------------------------------------

# What a person should do about each kind of item (asked 2026-12-11): the
# report's "Requires action" gives every item a recommendation.
ACTIONS = (
    ("vos", "still on", "Check whether the perfusion happened. If it did, retire the cage "
                        "card in VOS (it was probably forgotten); if not, fix the date on the "
                        "schedule."),
    ("cards", "", "Fix the cage card in VOS."),
    ("genotype", "tail snipped", "Check whether the snip went out for genotyping; when the "
                                 "result is back, enter it in SoftMouse."),
    ("genotype", "no genotype in SoftMouse", "Enter the genotype in SoftMouse, or send a tail "
                                             "snip if it was never genotyped."),
    ("genotype", "card strain", "Compare the card's strain in VOS with the genotyping and "
                                "correct whichever is wrong."),
    ("genotype", "sex is", "Check the mouse's sex and correct the record that is wrong."),
    ("genotype", "tag on", "Find the duplicated tag in SoftMouse and fix it."),
    ("recordings", "on the schedule, not on netfiles",
     "Check whether the recording actually happened. If it did, check that Room 010's daily "
     "upload ran and re-run it; if it did not, update the schedule."),
    ("recordings", "on netfiles, not on the schedule",
     "Check the session numbers and dates, then add them to the mouse's probe columns on "
     "the schedule."),
    ("recordings", "no row on the schedule", "Find which mouse these recordings belong to "
                                             "and give it a row on the schedule."),
    ("recordings", "outside any mouse folder", "Move these folders into their mouse's folder "
                                               "on netfiles."),
    ("recordings", "no mouse number", "Rename these folders with their mouse number."),
    ("old", "untouched", "Nothing has been done with this mouse: plan its use, or retire it "
                         "(a whole old cage retires for one charge)."),
    ("old", "", "Decide whether this mouse is still needed: plan its use, or retire it."),
)


def action_for(key, text):
    """The recommendation for one item; one per problem when an item has several."""
    got = []
    for part in (text or "").split("; "):
        for k, cue, act in ACTIONS:
            if k == key and cue in part and act not in got:
                got.append(act)
                break
    return " ".join(got) or None


def run(sheet_text, today=None, say=None, netfiles_root=NETFILES_KCNT1):
    """The sanity check as the report keeps it:
    {"groups": [{"key", "title", "items": [{"mouse", "text"}], "note"}],
     "sources": {...}, "count": n}."""
    say = say or (lambda _t: None)
    today = today or date.today()
    t0 = time.time()
    sheet = read_sheet(sheet_text or "", today)
    say("reading VOS")
    vosr = read_vos()
    say("reading SoftMouse")
    smr = read_softmouse()
    say("listing the recordings on netfiles")
    net = read_netfiles(netfiles_root)

    def src(r, name):
        if r.get("fresh"):
            return "%s read fresh" % name
        if r.get("as_of"):
            return "%s: the last saved list, from %s (%s)" % (name, r["as_of"], r.get("why") or "not read fresh")
        return "%s could not be read (%s)" % (name, r.get("why") or "unknown")

    groups = []
    g1 = check_vos(sheet, vosr, smr, today)
    groups.append({"key": "vos", "title": "Perfused on the schedule, still in VOS", "items": g1,
                   "note": None if vosr.get("mice") is not None else "VOS could not be read."})
    if vosr.get("issues"):
        groups.append({"key": "cards", "title": "VOS cage card problems",
                       "items": [_item(None, t) for t in vosr["issues"]], "note": None})
    g2 = check_genotypes(sheet, vosr, smr, today)
    groups.append({"key": "genotype", "title": "Genotyping", "items": g2,
                   "note": "Mouse and problem only; genotypes are not printed. The schedule keeps "
                           "one result per mouse, so a second tail snip cannot be checked against "
                           "the first."})
    if net.get("mice") is not None:
        g3, not_yet = check_recordings(sheet, net, today)
        if net.get("loose"):
            g3.append(_item(None, "%d recording folder%s on netfiles sit%s outside any mouse folder: %s"
                            % (len(net["loose"]), "" if len(net["loose"]) == 1 else "s",
                               "s" if len(net["loose"]) == 1 else "", ", ".join(net["loose"]))))
        if net.get("unnamed"):
            # Counted, never listed: some of those names spell a genotype.
            g3.append(_item(None, "%d folder%s under KCNT1 on netfiles name%s no mouse number, "
                                  "so %s cannot be matched to the schedule"
                            % (net["unnamed"], "" if net["unnamed"] == 1 else "s",
                               "s" if net["unnamed"] == 1 else "",
                               "it" if net["unnamed"] == 1 else "they")))
        note = ("On the schedule but not on netfiles means Room 010's daily upload did not "
                "run, or the recording did not happen and the schedule was not updated. "
                "Only days that have passed are checked")
        note += (": %d probe day%s still ahead %s left alone." % (
            not_yet, "" if not_yet == 1 else "s", "is" if not_yet == 1 else "are")
            if not_yet else ".")
    else:
        g3, note = [], net.get("why")
    groups.append({"key": "recordings", "title": "Recordings: netfiles and the schedule",
                   "items": g3, "note": note})
    whole = old_cages(sheet, today)
    groups.append({"key": "old", "title": "Mice over %d weeks" % OLD_WEEKS,
                   "items": check_old(sheet, today),
                   "note": ("Whole cages that are old and untouched (one charge each): %s."
                            % "; ".join("%s (%d: %s)" % (c, len(ids), ", ".join(ids)) for c, ids in whole))
                   if whole else None})
    for g in groups:
        for i in g["items"]:
            i["action"] = action_for(g["key"], i["text"])
    return {"groups": groups, "count": sum(len(g["items"]) for g in groups),
            "sources": {"vos": src(vosr, "VOS"), "softmouse": src(smr, "SoftMouse"),
                        "netfiles": "netfiles listed" if net.get("why") is None else net["why"],
                        "schedule": "%d mice on the schedule" % len(sheet)},
            "took_s": round(time.time() - t0, 1)}


if __name__ == "__main__":                              # python -m backend.colonycheck
    import sys
    import urllib.request
    from .weekly import SHEET_CSV
    with urllib.request.urlopen(urllib.request.Request(SHEET_CSV, headers={"User-Agent": "Jarvis"}),
                                timeout=30) as r:
        text = r.read().decode("utf-8", "replace")
    got = run(text, say=lambda t: print("..", t, file=sys.stderr))
    print(json.dumps(got, indent=1, default=str))
