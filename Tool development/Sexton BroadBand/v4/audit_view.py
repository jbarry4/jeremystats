"""Publish a self-contained HTML and print-quality PDF from development aggregates."""
from html import escape
from io4 import HERE, read, atomic

CSS = """
*{box-sizing:border-box}html{background:#e6eceb;color:#132e40;font:15px/1.4 "Segoe UI",sans-serif}
body{margin:0;font-variant-numeric:tabular-nums}main{max-width:1200px;margin:auto}
section{background:white;box-shadow:0 12px 40px #1232;margin:25px 0;min-width:985px;padding:42px 46px 32px;break-after:page}
section:last-child{break-after:auto}header,footer,.flex{display:flex;align-items:center;justify-content:space-between;gap:20px}
header{margin-bottom:26px}header b{font-size:18px}header b span{color:#00816b}
label,th,footer,.tag{font-size:11px;text-transform:uppercase;font-weight:650;letter-spacing:1px;color:#4c6572}
h1{font-size:38px;letter-spacing:-1.4px;line-height:1.17;margin:6px 0 10px}
h2{font-size:21px;letter-spacing:-.6px;font-weight:650;margin:21px 0 6px}
p{margin:5px 0 12px;max-width:100ch}small,.muted{color:#536b76}
table{width:100%;border-collapse:collapse;margin:16px 0 13px;text-align:left;font-size:14px}
th{background:#edf3f1;white-space:nowrap;text-transform:none;font-size:12px;letter-spacing:.35px}td,th{padding:11px 9px;border-bottom:1px solid #d9e4e2}
td:nth-child(1){font-weight:600;white-space:nowrap}
td small{display:block;font-size:12px;font-weight:400}svg{display:block}td b{font-weight:650}
.wide{width:27%}.positive{color:#006859}.guard{color:#8c4c19}
.key{display:inline-block;width:10px;height:10px;border-radius:10px;margin-right:6px}
footer{border-top:1px solid #cddbd9;padding-top:12px;margin-top:22px;letter-spacing:.8px}
.cards{margin:22px 0;display:grid;grid-template-columns:repeat(3,1fr);gap:13px}
.card{padding:15px 18px;background:#f1f6f4;border-radius:8px}
.card:first-child{background:#153948;color:#fff}.card:first-child label{color:#90e4cf}
.card b{display:block;font-size:25px;margin:2px 0 5px;letter-spacing:-.55px}.card p{font-size:14px;margin:0}
.tight td{padding:3px 9px;font-size:13px}.tight th{padding-block:8px}
.note{margin-top:17px;padding:14px 19px;border-left:3px solid #de9b49;background:#fff8ed;font-size:14px}
.num{text-align:right}p.muted{font-size:14px;max-width:none}a{color:#03695f}
@page{size:1220px 1360px;margin:0}
@media print{section{box-shadow:none;margin:0;padding:40px 48px}main{max-width:none}html{background:white}}
"""
R = HERE/"results"
A = read(R/"audit_checked.json")
names = {"ibl":"IBL","allen_vc_raw":"Visual Coding","allen_vbn":"Visual Behavior",
         "openscope_dandi":"OpenScope","shield_001051":"SHIELD","aeryjones2021_000165":"Aery Jones",
         "ibl_agg":"IBL aggregate","shuman_000638":"Shuman","steinmetz":"Steinmetz",
         "buzsaki_dandi":"Buzsáki","singer_001371":"Singer","cp_002096":"DANDI 002096"}
todo = {
"ibl":"Check vertical origin and pitch by site. Compare the pooled correction with each laboratory’s trajectory.",
"allen_vc_raw":"Reproject the track and audit tip depth. Ripple and theta peaks both fall above their label anchors.",
"allen_vbn":"Keep the existing alignment. A small shift moved accuracy in the wrong direction.",
"openscope_dandi":"Check contact indexing in each release. The pooled effect is small and differs by study.",
"shield_001051":"Check blade identity and layer widths. The two physiological indicators point in opposite directions.",
"ibl_agg":"Retain only verified identities. The 116 records with missing mouse IDs cannot be split safely.",
"aeryjones2021_000165":"Keep ambiguous blade labels at DG level. Review CA3 versus hilus and match the same shank across sessions.",
"shuman_000638":"Verify contact pitch before interpreting small residuals. Keep lower blade labels coarse.",
"steinmetz":"Review registration one track at a time. Check that a local peak represents the intended landmark.",
"buzsaki_dandi":"Use the named CA1 or DG region as a shank-level claim. Keep verified hilus evidence separate.",
"singer_001371":"Retain the CA1 claim. Request contact geometry and a tract reconstruction before adding layers.",
"cp_002096":"Use eligible awake saline intervals for the CA1 claim. Verify pyramidal depth independently."}


def pct(v):
    return f"{v*100:.1f}%" if v is not None else "—"


def num(v):
    return f"{v:+.0f}".replace("-","−") if v else "0"


def head(i,title,text):
    return f"""<section><header><b>Sexton <span>v4</span></b><label>Mouse electrophysiology &nbsp; / &nbsp; Development archive &nbsp; &nbsp; 0{i}</label></header>
    <h1>{title}</h1><p>{text}</p>"""


def foot(text):
    return f'<footer><span>{text}</span><span>Awake controls · Test mice sealed</span></footer></section>'


def axis(r):
    # The horizontal axis spans minus to plus 300 micrometres.
    def x(v):
        return 130+min(300,max(-300,v))*.42
    s='<svg width="260" height="29" aria-hidden="true">'
    for v in (-200,-100,0,100,200):
        s+=f'<path d="M{x(v)} 0 v29" stroke="{"#738999" if v==0 else "#e2eae8"}"/>'
    for key,color,y in (("ca1","#007964",8),("fissure","#b86420",21)):
        item=r.get(key)
        if not item:
            continue
        lo,hi=item["quartile"]
        s+=f'<path stroke="{color}" stroke-width="2.3" opacity=".55" d="M{x(lo)} {y} H{x(hi)}"/>'
        s+=f'<circle cx="{x(item["median"])}" cy="{y}" r="4.2" fill="{color}"/>'
    return s+"</svg>"


def marker(r,k):
    v=r.get(k)
    return (f'{num(v["median"])} <small>{v["mice"]} mice</small>' if v else '—')


def action(r):
    if not r["tested"]:
        return "Insufficient split"
    if r["suggest"]:
        return '<b class="positive">Review shift</b>'
    if not r["shift"]:
        return "Keep origin"
    if min(r["tune"],r["report"])<8:
        return "Small groups"
    return "Hold alignment"


def change(r):
    if not r["tested"]:
        return "—"
    a,b = r["ci"]
    p = "1" if r["p_raw"]==1 else f'{r["p_raw"]:.3g}'
    return (f'<b class="{"positive" if r["suggest"] else "guard"}">{100*r["change"]:+.1f} pp</b>'
            f'<small>{a*100:+.1f} to {b*100:+.1f}</small><small>P = {p}</small>')


def chart_title():
    return """<p class="muted"><span class="key" style="background:#007964"></span>Ripple peak relative to CA1 pyramidale &nbsp; &nbsp;
    <span class="key" style="background:#b86420"></span>Theta peak relative to the SLM–molecular border &nbsp; &nbsp;
    Dots show medians. Lines show the middle half of mice.</p>"""


def first():
    s=head(1,"Where the labels and signals disagree",
           "The largest repeatable discrepancies go in opposite directions. These are candidates for a registration check. A model error, tissue distortion or a different layer convention could produce the same pattern.")
    s+='<div class="cards">'
    for k in ("allen_vc_raw","ibl","openscope_dandi"):
        r=A["sources"][k]
        direction="deeper" if r["shift"]>0 else "shallower"
        s+=f'<div class="card"><label>{names[k]}</label><b>{abs(r["shift"])} µm {direction}</b><p>Moving the prediction improved agreement by {100*r["change"]:.1f} points across {r["report"]} check mice.</p></div>'
    s+='</div><h2>Test a shift of the model output against unchanged labels</h2><table><tr><th>Source</th><th>Fit / check mice</th><th>Shift</th><th>Before → after</th><th>Gain · 95% CI</th><th class="wide">Recommended check</th></tr>'
    for k in ("allen_vc_raw","ibl","openscope_dandi","allen_vbn","shield_001051"):
        r=A["sources"][k]
        s+=f'<tr><td>{names[k]}<small>{r["probes"]} records</small></td><td>{r["tune"]} / {r["report"]}</td><td>{num(r["shift"])} µm</td><td>{pct(r["before"])} → {pct(r["after"])}</td><td>{change(r)}</td><td>{todo[k]}</td></tr>'
    s+='</table><div class="note"><b>Positive shifts move the prediction deeper along the shank.</b> A label correction would move in the opposite direction if an independent reference confirmed the discrepancy. These numbers are never applied to a new recording or to the original files.</div>'
    s+='<h2>How the check works</h2><p class="muted">The network never trained on the source family under review. Folds 0 and 1 select one shift between −200 and +200 µm in 20 µm steps. Folds 2 through 4 test it. Scores give each mouse equal weight and use the same interior contacts at every shift. End margins of 200 µm, interiors with fewer than ten labeled rows and interiors with only one class are excluded. The measure is agreement within one contact. Shifts snap to the nearest observed row.</p>'
    s+='<p class="muted">Intervals resample check mice 3,000 times. Raw P values use two-sided paired sign flips by mouse, exact up to 15 mice and 100,000 draws above that. Each highlighted result has at least eight mice per split, a positive lower bound and a nonzero optimum inside the search range. These are exploratory source-specific checks.</p>'
    return s+foot("01 / 04 &nbsp; Registration · pp = percentage points")


def detail():
    s=head(2,"The laboratory breakdown","A vertical zero line marks the supplied landmark. Peaks to its left lie shallower. A gap between teal and orange suggests checking layer thickness and peak identity before moving a whole track.")
    s+=chart_title()+'<table class="tight"><tr><th>Site or release</th><th>Records</th><th><svg width="260" height="17" text-anchor="middle" fill="#4c6572"><text x="46" y="13">−200</text><text x="130" y="13">0</text><text x="214" y="13">+200 µm</text></svg></th><th>Ripple</th><th>Theta</th><th>Fit / check</th><th>Shift</th><th>Δ pp · 95% CI</th><th>Decision</th></tr>'
    for label,r in sorted(A["details"].items()):
        shift=num(r["shift"]) if r["tested"] else "—"
        s+=f'<tr><td>{escape(label)}</td><td>{r["probes"]}</td><td>{axis(r)}</td><td>{marker(r,"ca1")}</td><td>{marker(r,"fissure")}</td><td>{r["tune"]} / {r["report"]}</td><td>{shift}</td><td>{change(r)}</td><td>{action(r)}</td></tr>'
    s+='</table><p class="muted">Offsets are in µm. Each site needs at least four mice per split to attempt a shift. Small groups show why the pooled result cannot be assigned to every lab. OpenScope identifiers denote DANDI releases. A dash means insufficient evidence.</p>'
    return s+foot("02 / 04 &nbsp; Laboratory detail · candidate shifts only")


def source():
    s=head(3,"What each source can teach","These diagnostics use the supplied landmarks to search for peaks. They inform label review only. The blind localizer never gets a reference layer or a lab name.")
    s+=chart_title()+'<table><tr><th>Collection</th><th>Records / mice</th><th>Peak offset · µm</th><th>Ripple</th><th>Theta</th><th>Action</th></tr>'
    for k,r in sorted(A["sources"].items(),key=lambda x:x[1].get("weak",False)):
        marks='<td colspan="3">Region-level evidence only</td>' if r.get("weak") else f'<td>{axis(r)}</td><td>{marker(r,"ca1")}</td><td>{marker(r,"fissure")}</td>'
        s+=f'<tr><td>{names[k]}</td><td>{r["probes"]} / {r["mice"]}</td>{marks}<td>{todo[k]}</td></tr>'
    s+='</table><p class="muted">We looked within ±300 µm of the labeled CA1 pyramidal center or a unique CA1 lacunosum-moleculare to DG molecular border, with six or more usable rows. Per-block peak locations had to deviate from their median by 100 µm or less on average. Dots summarize per-mouse medians of recording medians. Insufficient bandwidth or a missing anchor leaves a blank. Mouse counts can overlap across collections.</p>'
    s+='<p class="muted">Ripple-band power uses 125–230 Hz and theta uses 5–11 Hz after shank referencing. Local power peaks can reflect movement, spikes or volume conduction. These are proxies, with no event-type or histological confirmation. The audit pools different probes and states within awake periods.</p>'
    return s+foot("03 / 04 &nbsp; Physiological evidence · source conventions")


def coverage():
    s=head(4,"Above and below the hippocampus","The original benchmark emphasized probes with CA1 pyramidal and dentate granule labels. This check includes partial tracks and records missing either or both labels. A missing label alone cannot prove an anatomical miss.")
    s+='<h2>Exact agreement by region, including partial tracks</h2><table><tr><th>Source held out</th><th>Records</th><th>Region</th><th>True rows</th><th>Precision</th><th>Recall</th><th>Edge error</th><th>False presence</th></tr>'
    for name in ("ibl","allen"):
        t=A["families"][name]["all"]
        for k,v in t["regions"].items():
            show={"cortex":"Cortex","white":"White matter incl. alveus","hip":"Hippocampus + subiculum","thalamus":"Thalamus"}[k]
            s+=f'<tr><td>{name.upper() if name=="ibl" else "Allen"}</td><td>{t["probes"]:,}</td><td>{show}</td><td>{v["actual"]:,}</td><td>{pct(v["precision"])}</td><td>{pct(v["recall"])}</td><td>{v["edge_um"]:.0f} µm</td><td>{v["false_presence"]} / {t["probes"]-v["present"]}</td></tr>'
    s+='</table><p class="muted">Precision counts the fraction of called contacts that match a labeled region. Recall counts the fraction of its labeled contacts found. Edge error is the median absolute difference at the last cortical contact or the first contact of the other regions, only where both profiles contain the region. False presence counts any call on a labeled contact when no reference row carries that region.</p>'
    s+='<h2>Which cell layers did the supplied labels include?</h2><table><tr><th>Source</th><th>Both layers</th><th>CA1 only</th><th>Granule only</th><th>Neither</th><th>Cell call with neither label</th></tr>'
    for name in ("ibl","allen"):
        t=A["families"][name]
        s+=f'<tr><td>{name.upper() if name=="ibl" else "Allen"}</td>'
        for k in ("both","sp_only","gc_only","neither"):
            s+=f'<td>{t[k]["probes"]} · {pct(t[k]["within1"])}</td>' if t[k] else '<td>0</td>'
        s+=f'<td>{t["neither"]["predicted_cell_when_absent"]} / {t["neither"]["probes"]}</td></tr>'
    s+='</table><p class="muted">Each cell shows the record count and mean layer agreement within one contact. Each record receives equal weight. Coverage uses existing development spans and the standard decision rule. The separate continuous full-span study is in the research report.</p>'
    s+='<div class="note"><b>Placement caution.</b> A cortical or thalamic call describes sampled tissue. It does not establish the physical tip location, the direction of a necessary move or the distance to a target. Review continuity, probe orientation and independent anatomical evidence first.</div>'
    return s+foot("04 / 04 &nbsp; Coverage · held-out source families")


def main():
    from playwright.sync_api import sync_playwright
    html=HERE/"Label audit.html"
    doc=('<!doctype html><html lang="en"><meta charset="utf-8"><title>Sexton v4 · Label audit</title>'
         '<meta name="viewport" content="width=device-width, initial-scale=1"><style>'+CSS+'</style><main>'+
         first()+detail()+source()+coverage()+'</main></html>')
    with atomic(html) as f:
        f.write(doc.encode("utf8"))
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(viewport=dict(width=1220,height=1360))
        page.goto(html.as_uri())
        page.emulate_media(media="print")
        sizes=page.locator("section").evaluate_all("els=>els.map(e=>[e.offsetHeight,e.scrollWidth])")
        print("Sheets",sizes)
        if any(h>1360 or w>1220 for h,w in sizes):
            raise ValueError("Diagram overflows a sheet")
        with atomic(html.with_suffix(".pdf")) as f:
            f.write(page.pdf(print_background=True,prefer_css_page_size=True))
        browser.close()


if __name__=="__main__":
    main()
