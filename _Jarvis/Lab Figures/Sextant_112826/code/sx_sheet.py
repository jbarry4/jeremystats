import csv, json, re, sys
r = list(csv.reader(open(sys.argv[1], encoding='utf-8')))
h = r[0]
out = {}
for row in r[1:]:
    mouse = row[0].strip()
    d = {"geno": row[3].strip(), "probes": []}
    for i, n in enumerate(h):
        if n.startswith(('H3 probe', 'H10 probe', 'H10 opto')):
            date, sess = row[i].strip(), row[i + 3].strip()
            if date or sess:
                ss = re.findall(r's0*(\d+)([a-z]?)', sess.lower())
                d["probes"].append({"col": n, "date": date, "sess": sess, "nums": [int(a) for a, b in ss if not b]})
    if d["probes"]:
        out[mouse] = d
json.dump(out, open(sys.argv[2], 'w'), indent=1)
for m, d in out.items():
    print(m, d["geno"], " | ".join("%s[%s]=%s" % (p["col"], p["date"], p["nums"]) for p in d["probes"]))
