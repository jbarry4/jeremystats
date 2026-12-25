# -*- coding: utf-8 -*-
"""colonyreport.py -- the weekly colony report, its own email (asked 2026-12-14).

Until 2026-12-14 the colony rode inside "Last 7 days' work" (weekly.py).
Now it is separate, so it can go to the people who run the colony:

  * The colony now: mice alive and cages on the schedule.
  * Updates: Jarvis's own syncs this week (VOS -> the schedule, SoftMouse
    genotypes -> the schedule). Run once more first, as the printing did.
  * Requires action, in red: the syncs that wait for a person, then the
    sanity check (colonycheck.py), every item with what to do, NEW marked
    against the last colony report.

Mouse and problem only; genotypes are never printed (colonycheck.py).
Reports are kept on this computer only (%LOCALAPPDATA%\\Jarvis\\colony),
not in GUI_logs: they list mouse numbers and cage cards, and the repo is
public. Sent through Jarvis Mailer (weekly.post_mail) to mail.json's
"colony" list, or its "lab" list when there is none.

    python tools/colony_report.py --test      build it, email the test list
    powershell -File tools/colony_report.ps1 -Register     every week
"""
from __future__ import annotations

import glob
import json
import os
import time
import uuid
from collections import Counter
from datetime import date, datetime, timedelta
from html import escape as e

from . import weekly

HOME = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Jarvis", "colony")
REPORTS = os.path.join(HOME, "reports")
DAYS = weekly.DAYS

G, GOLD, INK, SOFT, FAINT, LINE, PAPER = ("#154734", "#FFB81C", "#0c1f17", "#465c52", "#78907f",
                                          "#dbe6df", "#f4f7f5")
RED = "#b3261e"
F = "font-family:'Segoe UI',Roboto,Helvetica,Arial,sans-serif;"


def _last():
    """The newest colony report kept here, or None (the check then compares
    with the last weekly printout that had one)."""
    best = None
    for p in glob.glob(os.path.join(REPORTS, "*.json")):
        try:
            with open(p, encoding="utf-8") as fh:
                r = json.load(fh)
        except (OSError, ValueError):
            continue
        if (r.get("checks") or {}).get("groups") and (best is None or r.get("at", "") > best.get("at", "")):
            best = r
    return best


def colony_now(sheet_text, today):
    """Mice alive on the schedule, their cages, and their roles."""
    from . import colonycheck
    sheet = colonycheck.read_sheet(sheet_text or "", today)
    live = [r for r in sheet.values() if r["alive"]]
    cages = {r["cage"] for r in live if r["cage"] and not r["cage"].upper().startswith("RETIRED")}
    roles = Counter(r["role"] or "unassigned" for r in live)
    return {"alive": len(live), "cages": len(cages), "roles": dict(roles.most_common())}


def build(say=None, who=None, machine=None):
    """The report, start to finish (it runs both syncs: a minute or two)."""
    say = say or (lambda t: None)
    until = datetime.now().astimezone()
    since = until - timedelta(days=DAYS)
    rep = {"id": time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4], "kind": "colony",
           "at": until.isoformat(timespec="seconds"), "since": since.isoformat(timespec="seconds"),
           "until": until.isoformat(timespec="seconds"), "who": who, "machine": machine}
    say("Jarvis's syncs: VOS and SoftMouse onto the schedule")
    rep["upkeep"] = weekly.upkeep(since)
    say("reading the Lab Operations schedule")
    text, why = weekly.read_sheet()
    rep["colony"] = colony_now(text, date.today()) if text is not None else None
    say("the sanity check: VOS, SoftMouse, netfiles and the schedule")
    rep["checks"] = weekly.gather_checks(text, why, last=_last(), say=lambda t: say("  " + t))
    rep["actions"] = weekly.action_groups(rep)
    rep["status"] = "built"
    save(rep)
    return rep


def save(rep):
    os.makedirs(REPORTS, exist_ok=True)
    p = os.path.join(REPORTS, rep["id"] + ".json")
    with open(p + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(rep, fh, indent=1, ensure_ascii=False, default=str)
    os.replace(p + ".tmp", p)


def load(rid):
    with open(os.path.join(REPORTS, os.path.basename(rid) + ".json"), encoding="utf-8") as fh:
        return json.load(fh)


def _counts(rep):
    acts = rep.get("actions") or []
    return (sum(len(g["items"]) for g in acts), sum(1 for g in acts for i in g["items"] if i.get("new")))


def email_subject(rep):
    n, new = _counts(rep)
    return "Barry Lab colony report (%s): %d to do, %d new" % (weekly._span(rep) or "this week", n, new)


def _heading(title):
    return ('<table role="presentation" cellpadding="0" cellspacing="0" style="margin:0 0 10px">'
            '<tr><td style="width:4px;background:%s;border-radius:2px"></td>'
            '<td style="padding:2px 0 2px 10px;%sfont-size:12px;font-weight:700;letter-spacing:.12em;'
            'text-transform:uppercase;color:%s">%s</td></tr></table>' % (GOLD, F, G, e(title)))


def email_html(rep):
    out = []

    def row(inner, pad="24px 32px 0"):
        out.append('<tr><td style="padding:%s;%s">%s</td></tr>' % (pad, F, inner))

    n, new = _counts(rep)
    col = rep.get("colony") or {}
    out.append('<tr><td style="display:none;max-height:0;overflow:hidden;font-size:1px;line-height:1px;'
               'color:#ffffff">%s</td></tr>' % e("%d things to do in the colony, %d new" % (n, new)))
    out.append('<tr><td style="background:%s;padding:26px 32px 24px;%s">'
               '<div style="font-size:11px;font-weight:700;letter-spacing:.18em;text-transform:uppercase;'
               'color:%s">Barry Lab &middot; Jarvis</div>'
               '<div style="font-size:26px;font-weight:700;color:#ffffff;margin-top:6px">Colony report</div>'
               '<div style="font-size:14px;color:#cfe3d8;margin-top:4px">%s</div></td></tr>'
               % (G, F, GOLD, e(weekly._span(rep, long=True))))

    def tile(v, words, color=G):
        return ('<td width="33%%" valign="top" style="padding:6px">'
                '<table role="presentation" width="100%%" cellpadding="0" cellspacing="0" '
                'style="background:%s;border:1px solid %s;border-radius:8px"><tr><td style="padding:14px 16px;%s">'
                '<div style="font-size:26px;font-weight:700;color:%s;line-height:1.1">%s</div>'
                '<div style="font-size:13px;color:%s;margin-top:4px">%s</div></td></tr></table></td>'
                % (PAPER, LINE, F, color, e(str(v)), SOFT, e(words)))
    row('<table role="presentation" width="100%%" cellpadding="0" cellspacing="0"><tr>%s%s%s</tr></table>'
        % (tile(col.get("alive", "?"), "mice alive on the schedule"),
           tile(col.get("cages", "?"), "cages in use"),
           tile(n, "to do (%d new)" % new, "#8a5a00" if n else G)), "20px 26px 0")
    if col.get("roles"):
        row('<div style="font-size:13px;color:%s">By role: %s</div>'
            % (SOFT, e(", ".join("%s %d" % kv for kv in col["roles"].items()))), "8px 32px 0")
    for inner in weekly.colony_html(rep, _heading):
        row(inner)
    out.append('<tr><td style="padding:26px 32px 28px;%s"><div style="border-top:1px solid %s;'
               'padding-top:14px;font-size:12px;line-height:1.6;color:%s">Built by Jarvis on %s from VOS, '
               'SoftMouse, netfiles and the Lab Operations schedule. Mouse and problem only: genotypes are '
               'never printed. &ldquo;Last 7 days&rsquo; work&rdquo; is sent separately. '
               '<a href="%s" style="color:%s">Open the Lab Operations sheet</a>.</div></td></tr>'
               % (F, LINE, FAINT, e(rep.get("machine") or "a lab computer"), e(weekly.SHEET_URL), G))
    return weekly.email_frame(out)


def as_text(rep):
    n, new = _counts(rep)
    col = rep.get("colony") or {}
    rule = "-" * 60
    L = ["BARRY LAB  |  COLONY REPORT", weekly._span(rep, long=True), rule, "",
         "%s mice alive on the schedule in %s cages; %d to do (%d new)"
         % (col.get("alive", "?"), col.get("cages", "?"), n, new)]
    if col.get("roles"):
        L.append("By role: " + ", ".join("%s %d" % kv for kv in col["roles"].items()))
    L.append("")
    L += weekly.colony_text(rep)
    L += [rule, "Built by Jarvis on %s from VOS, SoftMouse, netfiles and the Lab Operations schedule."
          % (rep.get("machine") or "a lab computer"),
          "Mouse and problem only: genotypes are never printed.",
          "Lab Operations sheet: " + weekly.SHEET_URL]
    return "\n".join(L)


def send(rep, who="colony"):
    """Email it: `who` is a list in mail.json ("colony", falling back to
    "lab"; or "test"). Notes the send on the kept report."""
    got, to = weekly.post_mail(who, email_subject(rep), as_text(rep), email_html(rep),
                               fallback="lab" if who == "colony" else None)
    rep.setdefault("emailed", []).append({"at": weekly._now_iso(), "list": who, "n": len(to),
                                          "ok": bool(got.get("ok")), "error": got.get("error")})
    try:
        save(rep)
    except OSError:
        pass
    if not got.get("ok"):
        raise RuntimeError("the mailer refused: %s" % got.get("error"))
    return got, to
