import json,glob,collections,sys
by=collections.defaultdict(list)
for f in glob.glob(r'C:/Users/Z390/Desktop/jeremystats/_Jarvis/app/GUI_logs/sessions/*.json'):
    try: d=json.load(open(f,encoding='utf-8'))
    except Exception: continue
    if d.get('project')!='KCNT1': continue
    by[d['gid']].append(d)
rows=[]
for gid,ds in by.items():
    m={}
    for d in sorted(ds,key=lambda d:str(d.get('updated',{}).get('at',''))):
        m.update({k:v for k,v in d.items() if v not in (None,'')})
    paths=set()
    for d in ds: paths.update(d.get('paths',[]))
    rows.append(dict(gid=gid,mouse=m.get('mouse'),session=m.get('session'),start=m.get('start'),key=m.get('key'),retired=m.get('retired'),probe=m.get('probe'),probe_source=m.get('probe_source'),n_ch=m.get('n_channels'),dur=m.get('duration_s'),paths=sorted(paths),merged_in=m.get('merged_in'),label=m.get('label')))
json.dump(rows,open(sys.argv[1],'w'),indent=1,default=str)
c=collections.Counter((r['retired'],r['probe']) for r in rows); print(len(rows),c)
