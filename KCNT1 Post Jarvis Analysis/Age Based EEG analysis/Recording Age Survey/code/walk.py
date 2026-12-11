"""Walk the KCNT1 netfiles tree, find every Cheetah recording folder, read its config."""
import os, re, json, sys
ROOT = r"\\netfiles03.uvm.edu\bigdata_jbarry\Jeremy3\KCNT1"
TS = re.compile(r"^(\d{4}-\d{2}-\d{2})_(\d{2}-\d{2}-\d{2})")
out = []
def scan(d, depth=0):
    try:
        ents = list(os.scandir(d))
    except Exception as e:
        print("ERR", d, e, flush=True); return
    names = [e.name for e in ents]
    ncs = [e for e in ents if e.is_file() and e.name.lower().endswith('.ncs')]
    if ncs or 'CheetahLogFile.txt' in names:
        rec = dict(path=d, folder=os.path.basename(d), n_ncs=len(ncs),
                   ncs_bytes=sum(e.stat().st_size for e in ncs),
                   n_part=sum(1 for e in ncs if re.search(r'_\d{4}\.ncs$', e.name, re.I)),
                   cfgs=[], log_first=None, video=any(n.lower().endswith(('.mp4', '.avi', '.smi', '.nvt')) for n in names))
        if 'CheetahLogFile.txt' in names:
            try:
                with open(os.path.join(d, 'CheetahLogFile.txt'), 'r', errors='replace') as f:
                    txt = f.read(400000)
                rec['cfgs'] = sorted(set(re.findall(r'([^\\/\s"\']+\.cfg)', txt)))
                m = re.search(r'(\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2})', txt)
                rec['log_first'] = m.group(1) if m else None
                m = re.search(r'Time Opened.*?(\d{4}/\d{1,2}/\d{1,2}).*?(\d{1,2}:\d{2}:\d{2})', txt)
                rec['log_opened'] = ' '.join(m.groups()) if m else None
            except Exception as e:
                rec['log_err'] = str(e)
        # header of first ncs: Time Opened
        if ncs:
            try:
                with open(ncs[0].path, 'rb') as f:
                    h = f.read(16384).decode('latin-1', 'replace')
                m = re.search(r'-TimeCreated\s+(\S+\s+\S+)', h) or re.search(r'Time Opened.*?:\s*(.+?)\r?\n', h)
                rec['hdr_time'] = m.group(1).strip() if m else None
            except Exception as e:
                rec['hdr_err'] = str(e)
        out.append(rec)
        print(len(out), d, rec['cfgs'], flush=True)
        return
    for e in ents:
        if e.is_dir():
            scan(e.path, depth + 1)
scan(ROOT)
json.dump(out, open(sys.argv[1], 'w'), indent=1)
print("DONE", len(out))
