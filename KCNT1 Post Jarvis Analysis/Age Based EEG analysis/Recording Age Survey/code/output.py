"""Write Recording Age Survey: workbook + histogram."""
import json, os, re, datetime as dt, collections
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

OUT = r"C:\Users\Z390\Desktop\jeremystats\KCNT1 Post Jarvis Analysis\Age Based EEG analysis\Recording Age Survey"
os.makedirs(OUT, exist_ok=True)
STAMP = '121026'
R = json.load(open('final.json'))
S = json.load(open('sig_all.json'))

def tparse(s):
    s = s.strip().upper().replace('.', '')
    for f in ('%I:%M %p', '%I %p', '%H:%M:%S', '%H:%M'):
        try: return dt.datetime.strptime(s, f).time()
        except ValueError: pass
    return None

def time_check(r):
    t = r['sheet_block_time']
    if not t or not r['recorded_at'] or r['date_check'] != 'same day': return None
    parts = [p for p in re.split(r'\s*-\s*', t) if p.strip()]
    if len(parts) == 2:
        a, b = parts
        if not re.search(r'AM|PM', a, re.I) and re.search(r'AM|PM', b, re.I):
            a = a + ' ' + re.search(r'AM|PM', b, re.I).group(0)
        ta, tb = tparse(a), tparse(b)
        if not ta or not tb: return None
        rt = dt.datetime.fromisoformat(r['recorded_at']).time()
        lo = dt.datetime.combine(dt.date.today(), ta) - dt.timedelta(minutes=60)
        hi = dt.datetime.combine(dt.date.today(), tb) + dt.timedelta(minutes=60)
        x = dt.datetime.combine(dt.date.today(), rt)
        return 'inside sheet window' if lo <= x <= hi else 'outside sheet window (±1 h)'
    return None

for r in R:
    s = S.get(r['path'], {})
    r['signal_lags_1to4'] = ', '.join('%.2f' % v for v in s['lags']) if s.get('lags') else None
    r['signal_kind'] = s.get('kind') or (('error: ' + s['error']) if s.get('error') else None)
    sig = 'H3' if s.get('kind', '').startswith('linear') else 'H10' if s.get('kind', '').startswith('H10') else None
    r['probe_from_signal'] = sig
    votes = [v for v in (sig, r['probe_from_recording'], r['probe_from_sheet']) if v]
    if sig:
        final, basis = sig, 'signal'
    elif r['probe_from_recording']:
        final, basis = r['probe_from_recording'], 'recording config / channel map'
    elif r['probe_from_sheet']:
        final, basis = r['probe_from_sheet'], 'sheet only'
    else:
        final, basis = None, None
    r['probe_final'] = final
    r['probe_final_basis'] = basis
    r['evidence_agrees'] = ('all agree' if len(set(votes)) == 1 and len(votes) >= 2 else
                            'single source' if len(votes) == 1 else 'none' if not votes else
                            'disagree: ' + ', '.join('%s=%s' % (n, v) for n, v in (('signal', sig), ('recording', r['probe_from_recording']), ('sheet', r['probe_from_sheet'])) if v))
    r['time_check'] = time_check(r)
    r['in_histogram'] = bool(final == 'H3' and r['has_data'] and r['age_days'] is not None)
    if final == 'H3' and r['has_data'] and r['age_days'] is None:
        r['excluded_why'] = 'no DOB for this mouse' if r['mouse'] else 'mouse unknown from folder name'
    elif final == 'H3' and not r['has_data']:
        r['excluded_why'] = 'header-only folder (no samples)'
    else:
        r['excluded_why'] = None if r['in_histogram'] else ('not H3' if final else 'probe unknown')

H3 = [r for r in R if r['in_histogram']]
json.dump(R, open('final2.json', 'w'), indent=1, default=str)

# ---- histogram -------------------------------------------------------------------
COL = {'WT': '#2a78d6', 'Het': '#eb6834', 'Hom': '#1baf7a'}
ORDER = ['WT', 'Het', 'Hom']
ink, muted, grid = '#1f1f1e', '#6b6a64', '#e4e2dc'
plt.rcParams.update({'font.family': 'Arial', 'font.size': 10, 'axes.edgecolor': muted, 'axes.labelcolor': ink,
                     'xtick.color': muted, 'ytick.color': muted})
bins = np.arange(0, 88, 4)
fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), gridspec_kw=dict(wspace=0.18))

def stacked(ax, data, ylabel, title):
    bottom = np.zeros(len(bins) - 1)
    for g in ORDER:
        vals = [w for w, gg in data if gg == g]
        h, _ = np.histogram(vals, bins)
        ax.bar(bins[:-1] + 2, h, width=3.6, bottom=bottom, color=COL[g], edgecolor='white', linewidth=1.5,
               label='%s (n = %d)' % (g, len(vals)), zorder=3)
        bottom += h
    ax.set_xlim(0, 86)
    ax.set_xticks(np.arange(0, 88, 8))
    ax.set_xlabel('Age at recording (weeks)')
    ax.set_ylabel(ylabel)
    ax.set_title(title, loc='left', fontsize=12, color=ink, fontweight='bold')
    ax.grid(axis='y', color=grid, zorder=0)
    for s in ('top', 'right'): ax.spines[s].set_visible(False)
    ax.legend(frameon=False, loc='upper right')
    ax.yaxis.get_major_locator().set_params(integer=True)

sess = [(r['age_days'] / 7, r['genotype']) for r in H3]
stacked(axes[0], sess, 'H3 recording sessions', 'Every H3 recording session (n = %d)' % len(sess))
first = {}
for r in H3:
    if r['mouse'] not in first or r['age_days'] < first[r['mouse']]['age_days']:
        first[r['mouse']] = r
mice = [(r['age_days'] / 7, r['genotype']) for r in first.values()]
stacked(axes[1], mice, 'Mice', 'Each mouse at its first H3 recording (n = %d)' % len(mice))
ages = np.array([a for a, _ in sess])
fig.suptitle('KCNT1 H3 recordings: how old were the mice?', x=0.06, ha='left', fontsize=14, fontweight='bold', color=ink, y=1.07)
fig.text(0.06, 0.985, 'Age = recording date (Cheetah folder timestamp) − date of birth (VOS cage card; Lab Ops sheet where VOS has none). '
         'Sessions: median %.1f wk, range %.1f–%.1f wk. 4-week bins.' % (np.median(ages), ages.min(), ages.max()),
         fontsize=9, color=muted, ha='left')
fig.savefig(os.path.join(OUT, 'H3_age_at_recording_histogram_%s.png' % STAMP), dpi=200, bbox_inches='tight')
fig.savefig(os.path.join(OUT, 'H3_age_at_recording_histogram_%s.pdf' % STAMP), bbox_inches='tight')

# ---- workbook --------------------------------------------------------------------
wb = Workbook()
HEAD = Font(bold=True, color='FFFFFF'); FILL = PatternFill('solid', fgColor='3A3A38')
def sheet(name, cols, rows, widths=None):
    ws = wb.create_sheet(name)
    ws.append([c[0] for c in cols])
    for c in ws[1]:
        c.font = HEAD; c.fill = FILL; c.alignment = Alignment(wrap_text=True, vertical='top')
    for r in rows:
        ws.append([r.get(c[1]) if isinstance(r, dict) else r[i] for i, c in enumerate(cols)])
    for i, c in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = c[2] if len(c) > 2 else 14
    ws.freeze_panes = 'C2'
    ws.auto_filter.ref = ws.dimensions
    return ws

COLS = [('Mouse', 'mouse', 8), ('Session', 'session', 8), ('Genotype (YH)', 'genotype', 10),
        ('Sex (VOS)', 'sex_vos', 9), ('Sex (sheet)', 'sex_sheet', 9),
        ('DOB', 'dob', 11), ('DOB source', 'dob_source', 14), ('DOB VOS', 'dob_vos', 11), ('DOB sheet', 'dob_sheet', 11), ('DOB check', 'dob_check', 18),
        ('Recorded date', 'recorded_date', 11), ('Recorded time', 'recorded_time', 9), ('Age (days)', 'age_days', 9), ('Age (weeks)', 'age_weeks', 9),
        ('Probe (final)', 'probe_final', 9), ('Final basis', 'probe_final_basis', 16), ('Evidence', 'evidence_agrees', 26),
        ('Signal check', 'signal_kind', 20), ('Corr. lag 1-4', 'signal_lags_1to4', 18),
        ('Probe from recording', 'probe_from_recording', 10), ('Recording basis', 'recording_basis', 20), ('Cheetah config at start', 'cheetah_config', 34),
        ('Probe from sheet', 'probe_from_sheet', 10), ('Sheet basis', 'sheet_basis', 30),
        ('Sheet block', 'sheet_block', 14), ('Sheet date', 'sheet_block_date', 11), ('Sheet time', 'sheet_block_time', 18),
        ('Date vs sheet', 'date_check', 12), ('Time vs sheet', 'time_check', 18),
        ('Cage (VOS)', 'cage_vos', 12), ('Strain (VOS)', 'strain_vos', 20),
        ('CSC files', 'n_csc', 7), ('Data (GB)', 'ncs_gb', 8), ('Has samples', 'has_data', 8),
        ('In histogram', 'in_histogram', 9), ('Why not', 'excluded_why', 22),
        ('Jarvis gid', 'jarvis_gid', 14), ('Copies on netfiles', 'n_copies', 8), ('Recording folder', 'recording_folder', 20),
        ('Path', 'path', 90), ('Other copies', 'other_copies', 60)]
sheet('H3 recordings', COLS, H3)

# per mouse
by = collections.defaultdict(list)
for r in H3: by[r['mouse']].append(r)
pm = []
for m, rs in by.items():
    rs.sort(key=lambda r: r['recorded_at'])
    days = sorted(set(r['recorded_date'] for r in rs))
    pm.append(dict(mouse=m, genotype=rs[0]['genotype'], sex_vos=rs[0]['sex_vos'], sex_sheet=rs[0]['sex_sheet'], dob=rs[0]['dob'],
                   dob_source=rs[0]['dob_source'], dob_check=rs[0]['dob_check'], n=len(rs), ndays=len(days),
                   first=rs[0]['recorded_date'], last=rs[-1]['recorded_date'], a0=rs[0]['age_days'], w0=rs[0]['age_weeks'],
                   a1=rs[-1]['age_days'], w1=rs[-1]['age_weeks'], days=', '.join(days)))
pm.sort(key=lambda r: r['w0'])
sheet('Per mouse', [('Mouse', 'mouse', 8), ('Genotype (YH)', 'genotype', 10), ('Sex (VOS)', 'sex_vos', 9), ('Sex (sheet)', 'sex_sheet', 9),
                    ('DOB', 'dob', 11), ('DOB source', 'dob_source', 14), ('DOB check', 'dob_check', 18),
                    ('H3 sessions', 'n', 9), ('Recording days', 'ndays', 9), ('First H3', 'first', 11), ('Last H3', 'last', 11),
                    ('Age at first (days)', 'a0', 10), ('Age at first (weeks)', 'w0', 10), ('Age at last (days)', 'a1', 10), ('Age at last (weeks)', 'w1', 10),
                    ('All H3 days', 'days', 40)], pm)

# all
allrows = sorted(R, key=lambda r: (int(r['mouse']) if r['mouse'] and r['mouse'].isdigit() else 99999, r['recorded_at'] or ''))
sheet('All recording folders', COLS, allrows)

# DOB check per mouse
M = json.load(open('meta.json'))
mids = sorted({r['mouse'] for r in R if r['mouse']}, key=lambda m: int(m) if m.isdigit() else 0)
dr = []
for m in mids:
    v = (M['vos'].get(m) or [{}])
    sh = M['sheet'].get(m, {}); ar = M['arch'].get(m, {})
    dr.append(dict(mouse=m, vdob=', '.join(sorted(set(str(x.get('dob')) for x in v if x.get('dob')))) or None,
                   vsex=', '.join(sorted(set(str(x.get('sex')) for x in v if x.get('sex')))) or None,
                   vcage=', '.join(x.get('cage') for x in v if x.get('cage')) or None,
                   sdob=str(sh.get('dob_raw'))[:10] if sh.get('dob_raw') is not None else None, ssex=sh.get('sex'),
                   adob=str(ar.get('dob'))[:10] if ar.get('dob') else None, asex=ar.get('sex'), geno=sh.get('yh') or ar.get('yh'),
                   nrec=sum(1 for r in R if r['mouse'] == m and r['has_data']), nh3=sum(1 for r in H3 if r['mouse'] == m)))
sheet('Mouse DOB check', [('Mouse', 'mouse', 8), ('Genotype (YH)', 'geno', 10), ('DOB VOS', 'vdob', 12), ('Sex VOS', 'vsex', 9), ('Cage card VOS', 'vcage', 14),
                          ('DOB Lab Ops', 'sdob', 12), ('Sex Lab Ops', 'ssex', 9), ('DOB Archive tab', 'adob', 12), ('Sex Archive tab', 'asex', 9),
                          ('Recordings with data', 'nrec', 9), ('H3 recordings in histogram', 'nh3', 9)], dr)

notes = [
    ['Recording Age Survey — KCNT1 H3 recordings', ''],
    ['Built', '2026-12-10 by Claude in Jarvis (scratch scripts; nothing in the app or the sheets was changed)'],
    ['', ''],
    ['WHAT IS COUNTED', ''],
    ['Unit', 'One row = one Cheetah recording folder (YYYY-MM-DD_HH-MM-SS). Copies of the same folder elsewhere on netfiles are merged (same mouse + same timestamp).'],
    ['Where the folders came from', r'Every folder under \\netfiles03\bigdata_jbarry\Jeremy3\KCNT1 that holds .ncs files (Summer 24 → Summer 26, plus EarlyRecs_2023). The KCNT1 urethane sets (Jeremy2, D:\KCNT1\urethane) are not included.'],
    ['Header-only folders', 'Folders whose CSC files hold only the 16 KB header are listed in "All recording folders" but never counted.'],
    ['', ''],
    ['RECORDING DATE AND TIME', ''],
    ['Recorded date / time', 'From the folder name Cheetah writes (start of recording). Cross-checked against the Lab Ops "KCNT1 Active 2.0" probe-block date and Time window: "Date vs sheet" and "Time vs sheet" columns.'],
    ['', ''],
    ['DATE OF BIRTH (ground truth)', ''],
    ['DOB', 'VOS cage card DOB, read live on 2026-12-10 from every X6-041 cage (active + retired) and every retired X0-145 cage (220 cages, 309 card rows). Where VOS has no card for the mouse, the Lab Ops sheet DOB is used and "DOB source" says so.'],
    ['Age', 'Recording date − DOB, in days and weeks (days / 7).'],
    ['', ''],
    ['WHICH PROBE (H3 vs H10)', 'Three independent sources, in this order of trust:'],
    ['1. Signal', 'First 4 s after 2 min of each recording, 300–3000 Hz, common average removed, mean correlation between CSCs 1–4 apart. A single line of contacts (H3) falls off steadily; the H10-D (three interleaved columns) has lag 3 ≥ lag 2. Validated on m531 (s1 H3, s2–s7 H10) and m306 s5 (H10).'],
    ['2. Recording', 'The Cheetah config loaded before the recording started (CheetahLogFile.txt). If its name says H3 or H10 that is used; otherwise the CSC→AD channel map in the .ncs headers is matched to the known H3 or H10 layouts.'],
    ['3. Sheet', 'Lab Notebook / Recording Binder imports (per session), else the Lab Ops "Sessions" list, else the probe-block date.'],
    ['Final probe', 'The signal when it is clear; otherwise the recording; otherwise the sheet. "Evidence" shows whether the sources agree.'],
    ['', ''],
    ['HISTOGRAM', 'H3_age_at_recording_histogram_%s.png / .pdf. Left: every H3 session. Right: each mouse once, at its first H3 recording. Stacked by YH genotype from the Lab Ops sheet.' % STAMP],
]
ws = wb.create_sheet('Read me', 0)
for row in notes: ws.append(row)
ws.column_dimensions['A'].width = 30; ws.column_dimensions['B'].width = 140
for row in ws.iter_rows():
    for c in row: c.alignment = Alignment(wrap_text=True, vertical='top')
    if row[0].value and row[0].value.isupper(): row[0].font = Font(bold=True)
ws['A1'].font = Font(bold=True, size=14)
del wb['Sheet']
wb.save(os.path.join(OUT, 'Recording_Age_Survey_%s.xlsx' % STAMP))

c = collections.Counter(r['evidence_agrees'].split(':')[0] for r in H3)
print('H3 sessions', len(H3), 'mice', len(first), c)
print('excluded H3', collections.Counter(r['excluded_why'] for r in R if r['probe_final'] == 'H3' and not r['in_histogram']))
for r in R:
    if r['has_data'] and r['evidence_agrees'].startswith('disagree'):
        print(r['mouse'], r['session'], r['recorded_at'], r['probe_final'], r['evidence_agrees'], r['signal_lags_1to4'])
print('unknown with data:', [(r['mouse'], r['session'], r['recorded_date'], r['signal_kind']) for r in R if r['has_data'] and not r['probe_final']])
print('unclear signal H3 count', sum(1 for r in H3 if r['probe_final_basis'] != 'signal'))
