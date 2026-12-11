"""Print every X6-041 + X0-145 cage card (active and retired) and parse it. Read-only; no sheet."""
import base64, contextlib, io, json, os, re, sys, urllib.parse
sys.path.insert(0, r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\app")
from backend import vos

OUT = os.path.dirname(os.path.abspath(__file__))
ids = []
for pid, st in (("415", "active"), ("415", "retired"), ("34", "retired")):
    for page in range(1, 5):
        q = urllib.parse.urlencode({"form[protocol_id]": pid, "form[status]": st,
                                    "per_page": "200", "page": str(page)})
        code, html, loc = vos._get("/cages?" + q)
        assert code == 200, (code, loc)
        got = [v for v in re.findall(r'name="cage_select"[^>]*value="(\d+)"', html)]
        if not got:
            got = [re.search(r'value="(\d+)"', t).group(1) for t in
                   re.findall(r'<input[^>]*name="cage_select"[^>]*>', html)]
        new = [g for g in got if g not in ids]
        ids += new
        print(pid, st, page, len(got), len(new))
        if len(got) < 200:
            break
print("cages", len(ids))
b = vos._Browser(headless=True)
try:
    b.load_cookies()
    url = vos.BASE + "/cage_cards/print?" + "&".join("cage_ids%5B%5D=" + i for i in ids)
    href = b.tab.go(url, settle=5, limit=300)
    print("href", href[:80])
    pdf = base64.b64decode(b.tab.call("Page.printToPDF", {
        "printBackground": False, "preferCSSPageSize": True,
        "paperWidth": 8.5, "paperHeight": 11}, timeout=400)["data"])
    b.save_cookies()
finally:
    b.close()
p = os.path.join(OUT, "vos_all.pdf")
open(p, "wb").write(pdf)
parser = vos._load_parser()
with contextlib.redirect_stdout(io.StringIO()):
    recs = parser.parse_pdf(p)
json.dump(recs, open(os.path.join(OUT, "vos_all.json"), "w"), indent=1, default=str)
print("records", len(recs))
