"""Curation status (DS Data sheet, KCNT1 Recording Sessions) x 4 age bins, and a balanced priority order."""
import json, os, collections, re, numpy as np, openpyxl
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

OUT = r"C:\Users\Z390\Desktop\jeremystats\KCNT1 Post Jarvis Analysis\Age Based EEG analysis\Recording Age Survey"
R = json.load(open('final2.json'))
G = ['WT', 'Het', 'Hom']
COL = {'WT': '#2a78d6', 'Het': '#eb6834', 'Hom': '#1baf7a'}
EDGES = [0, 18, 32, 48, 999]; BINS = ['<18 wk', '18–32 wk', '32–48 wk', '≥48 wk']
ink, muted, grid = '#1f1f1e', '#6b6a64', '#e4e2dc'
plt.rcParams.update({'font.family': 'Arial', 'font.size': 9})
def binof(w): return int(np.searchsorted(EDGES, w, side='right') - 1)

# ---- curation sheet --------------------------------------------------------------
wb = openpyxl.load_workbook('ds.xlsx', read_only=True, data_only=True)
cur = {}
for r in list(wb['KCNT1 Recording Sessions'].iter_rows(values_only=True))[1:]:
    if r[0] is None or r[1] is None: continue
    m, s = str(int(r[0])), 's%d' % int(r[1])
    pan, lock, und = str(r[2] or ''), str(r[3] or ''), r[5]
    if '☑' in lock: st, rank = 'Locked', 0
    elif '☑' in pan: st, rank = 'Panning done', 1
    elif 'Review' in pan: st, rank = 'RY Review', 2
    elif und not in (None, '', 'None'): st, rank = 'Curating (%s undecided)' % und, 3
    else: st, rank = 'Listed, not started', 4
    cur[(m, s)] = dict(status=st, rank=rank, curator=r[4], undecided=und)
STC = {0: '#2e7d32', 1: '#7cb342', 2: '#f9a825', 3: '#fb8c00', 4: '#bdbdbd', 5: '#ffffff'}
STN = {0: 'Locked', 1: 'Panning done', 2: 'RY Review', 3: 'Curating', 4: 'On sheet, not started', 5: 'Not on sheet'}

# ---- candidate sessions: one H3 session per mouse per bin ------------------------
H3 = [r for r in R if r['in_histogram'] and r['genotype'] in G]
cand = collections.defaultdict(list)
for r in H3:
    c = cur.get((r['mouse'], r['session']))
    r['cur_rank'] = c['rank'] if c else 5
    r['cur_status'] = c['status'] if c else 'Not on sheet'
    r['bin'] = binof(r['age_days'] / 7)
    cand[(r['mouse'], r['bin'])].append(r)
pick = {}
for k, rs in cand.items():
    rs.sort(key=lambda r: (r['cur_rank'], -(r['ncs_gb'] or 0)))
    pick[k] = rs[0]
# a mouse counts once: its "home" bin is the bin of its best-curated pick
home = {}
for (m, b), r in pick.items():
    if m not in home or (r['cur_rank'], r['age_days']) < (home[m]['cur_rank'], home[m]['age_days']):
        home[m] = r
extra = [r for (m, b), r in pick.items() if home[m] is not r]   # second age bin of a longitudinal mouse

# ---- priority: fill the emptiest cell, rotating genotype, cheapest session first --
locked = collections.Counter((r['genotype'], r['bin']) for r in home.values() if r['cur_rank'] == 0)
todo = [r for r in home.values() if r['cur_rank'] > 0]
order, n, last_g = [], dict(locked), None
avail = lambda g, b: [r for r in todo if r['genotype'] == g and r['bin'] == b and r not in order]
while True:
    cells = [(g, b) for g in G for b in range(4) if avail(g, b)]
    if not cells: break
    gi = (G.index(last_g) + 1) % 3 if last_g else 0
    rot = {g: (G.index(g) - gi) % 3 for g in G}
    g, b = min(cells, key=lambda c: (min(n.get(c, 0), 3), rot[c[0]], n.get(c, 0)))
    r = min(avail(g, b), key=lambda r: (r['cur_rank'], -(r['ncs_gb'] or 0)))
    order.append(r); n[(g, b)] = n.get((g, b), 0) + 1; last_g = g
    r['after'] = {k: v for k, v in n.items()}

def milestone(cnt, k):
    return all(cnt.get((g, b), 0) >= min(k, sum(1 for rr in home.values() if rr['genotype'] == g and rr['bin'] == b)) for g in G for b in range(4))
# where each milestone is reached
marks = {}
for k in (1, 2, 3):
    if milestone(locked, k): marks[k] = 0
    else:
        for i, r in enumerate(order):
            if milestone(r['after'], k): marks[k] = i + 1; break

# ---- PDF ---------------------------------------------------------------------------
pdf = PdfPages(os.path.join(OUT, 'KCNT1_H3_Curation_Priority_121026.pdf'))
def page():
    f = plt.figure(figsize=(11, 8.5)); return f
# page 1: grid
f = page()
f.text(0.05, 0.95, 'KCNT1 H3 recordings: what is Locked, by genotype and age', fontsize=16, fontweight='bold', color=ink)
f.text(0.05, 0.895, 'Curation status from the "PTEN/KCNT1 Dentate Spike Data" sheet, tab KCNT1 Recording Sessions (Drive copy of 2026-12-09).\n'
       'Each mouse is shown once, in its age bin; age from VOS DOB.', fontsize=9, color=muted)
ax = f.add_axes([0.1, 0.18, 0.85, 0.68]); ax.set_xlim(0, 4); ax.set_ylim(0, 3); ax.axis('off')
for gi_, g in enumerate(G):
    y0 = 2 - gi_
    ax.text(-0.05, y0 + 0.5, g, ha='right', va='center', fontsize=14, fontweight='bold', color=COL[g])
    for b in range(4):
        ax.add_patch(plt.Rectangle((b + 0.02, y0 + 0.03), 0.96, 0.94, fc='#faf9f6', ec=grid))
        ms = sorted([r for r in home.values() if r['genotype'] == g and r['bin'] == b], key=lambda r: (r['cur_rank'], r['age_days']))
        nl = sum(1 for r in ms if r['cur_rank'] == 0)
        ax.text(b + 0.06, y0 + 0.88, 'Locked %d of %d' % (nl, len(ms)), fontsize=9.5, fontweight='bold', color=ink if nl >= 3 else '#b3261e')
        for j, r in enumerate(ms):
            cx, cy = b + 0.08 + (j % 3) * 0.31, y0 + 0.68 - (j // 3) * 0.2
            ax.add_patch(plt.Rectangle((cx, cy), 0.28, 0.15, fc=STC[r['cur_rank']], ec='#9e9e9e', lw=0.6))
            ax.text(cx + 0.14, cy + 0.075, '%s %s\n%.0f wk' % (r['mouse'], r['session'], r['age_days'] / 7), ha='center', va='center', fontsize=7,
                    color='white' if r['cur_rank'] in (0, 1) else ink)
for b in range(4): ax.text(b + 0.5, 3.03, BINS[b], ha='center', fontsize=12, fontweight='bold', color=ink)
lx = 0.1
for k in range(6):
    f.patches.append(plt.Rectangle((lx, 0.1), 0.018, 0.022, fc=STC[k], ec='#9e9e9e', lw=0.6, transform=f.transFigure, figure=f))
    f.text(lx + 0.024, 0.104, STN[k], fontsize=8.5, color=ink); lx += 0.145
nl = sum(locked.values())
f.text(0.05, 0.05, 'Locked now: %d mice (WT %d, Het %d, Hom %d). Every genotype already has 3+ Locked mice, so a genotype-only preliminary test can run today; '
       'the 4-age-bin x genotype test cannot yet.' % (nl, *[sum(v for (g, b), v in locked.items() if g == G_) for G_ in G]), fontsize=9, color=ink)
pdf.savefig(f); plt.close(f)

# page 2+: priority list
rows = []
for i, r in enumerate(order, 1):
    tag = [k for k, v in marks.items() if v == i]
    rows.append((i, r, tag))
per = 24
for p0 in range(0, len(rows), per):
    f = page()
    f.text(0.05, 0.95, 'Curation priority order' + (' (continued)' if p0 else ''), fontsize=16, fontweight='bold', color=ink)
    if not p0:
        f.text(0.05, 0.905, 'Rule: always work on the emptiest age bin (counted per genotype), rotating WT → Het → Hom so no genotype runs ahead; inside an age bin take the session closest to Lock\n'
               '(RY Review before Curating before not started), then the longest recording. Stop at any milestone line and the statistics can run.', fontsize=9, color=muted)
    ax = f.add_axes([0.04, 0.05, 0.78, 0.82]); ax.axis('off'); ax.set_xlim(0, 1); ax.set_ylim(per + 1, -1)
    hdr = ['#', 'Mouse', 'Session', 'Genotype', 'Age bin', 'Age (wk)', 'Recorded', 'Current status', 'Age bin after (Locked mice)']
    xs = [0, 0.04, 0.11, 0.18, 0.26, 0.35, 0.42, 0.53, 0.78]
    for x, h in zip(xs, hdr): ax.text(x, -0.3, h, fontsize=9, fontweight='bold', color=ink)
    ax.axhline(0.1, color=muted, lw=0.8)
    for j, (i, r, tag) in enumerate(rows[p0:p0 + per]):
        y = j + 0.8
        vals = [str(i), r['mouse'], r['session'] or '—', r['genotype'], BINS[r['bin']], '%.1f' % (r['age_days'] / 7), r['recorded_date'], r['cur_status'],
                '%d → %d' % (r['after'][(r['genotype'], r['bin'])] - 1, r['after'][(r['genotype'], r['bin'])])]
        for x, v in zip(xs, vals): ax.text(x, y, v, fontsize=8.5, va='center', color=COL[r['genotype']] if x == 0.18 else ink)
        ax.add_patch(plt.Rectangle((0.515, y - 0.25), 0.01, 0.5, fc=STC[r['cur_rank']], ec='#9e9e9e', lw=0.5))
        for k in tag:
            ax.plot([0, 1.0], [y + 0.5] * 2, color='#b3261e', lw=1.4, clip_on=False)
            ax.text(1.01, y + 0.5, {1: 'Milestone 1: every age bin\nhas 1 mouse', 2: 'Milestone 2: every age bin has 2\n(first age x genotype look)',
                                    3: 'Milestone 3: 3 per age bin, or all\nthat exist (preliminary stats)'}[k], fontsize=8, color='#b3261e', ha='left', va='center', fontweight='bold')
    pdf.savefig(f); plt.close(f)

# last page: cumulative counts and notes
f = page()
f.text(0.05, 0.95, 'How the age bins fill', fontsize=16, fontweight='bold', color=ink)
f.text(0.05, 0.92, 'Locked mice in each age bin, now and after each milestone. Dark = 3 or more (enough for preliminary stats); '
       'the last column is every mouse we have.', fontsize=9, color=muted)
stages = [('Now', 0)] + [('Milestone %d\n(step %d)' % (k, v), v) for k, v in sorted(marks.items())] + [('All %d steps' % len(order), len(order))]
def at(g, b, s): return locked.get((g, b), 0) if s == 0 else order[s - 1]['after'].get((g, b), 0)
ax = f.add_axes([0.2, 0.42, 0.72, 0.46]); ax.set_xlim(0, len(stages) + 1.2); ax.set_ylim(12.6, -0.2); ax.axis('off')
for j, (lab, s) in enumerate(stages):
    ax.text(j + 0.5, -0.1, lab, ha='center', va='bottom', fontsize=9, fontweight='bold', color='#b3261e' if 'Milestone' in lab else ink)
ax.text(len(stages) + 0.6, -0.1, 'Mice\nthat exist', ha='center', va='bottom', fontsize=9, fontweight='bold', color=ink)
row = 0
for g in G:
    for b in range(4):
        y = row + (G.index(g) * 0.2)
        ax.text(-0.15, y + 0.45, '%s  %s' % (g, BINS[b]), ha='right', va='center', fontsize=9.5, color=COL[g], fontweight='bold' if b == 0 else 'normal')
        have = sum(1 for r in home.values() if r['genotype'] == g and r['bin'] == b)
        for j, (lab, s) in enumerate(stages):
            v = at(g, b, s)
            full = v >= min(3, have)
            ax.add_patch(plt.Rectangle((j + 0.04, y + 0.05), 0.92, 0.8, fc=COL[g] if v >= 3 else '#f1efea', alpha=1 if v >= 3 else 1, ec='white'))
            ax.text(j + 0.5, y + 0.45, str(v), ha='center', va='center', fontsize=10, color='white' if v >= 3 else (ink if full else '#b3261e'), fontweight='bold')
        ax.text(len(stages) + 0.6, y + 0.45, str(have), ha='center', va='center', fontsize=10, color=ink if have >= 3 else '#b3261e')
        row += 1
f.text(0.2, 0.39, 'Red number = still short of 3 and more mice exist to curate. A light box with a black number has every mouse that exists but fewer than 3.', fontsize=8.5, color=muted)
thin = ['%s %s (%d mice exist)' % (g, BINS[b], sum(1 for r in home.values() if r['genotype'] == g and r['bin'] == b))
        for g in G for b in range(4) if sum(1 for r in home.values() if r['genotype'] == g and r['bin'] == b) < 3]
notes = [
    'Milestones reached after: ' + ', '.join('Milestone %d at step %d' % (k, v) for k, v in sorted(marks.items())) + '. Steps beyond the last milestone only add n.',
    'Age bins that can never reach 3 mice with the recordings we have: ' + ('; '.join(thin) if thin else 'none') + '. These need new recordings or a merged bin.',
    'Second age bins of the same mouse (longitudinal sessions) are left out of the order so each mouse counts once: ' +
    ', '.join('%s %s (%.0f wk)' % (r['mouse'], r['session'], r['age_days'] / 7) for r in extra) + '. Curate them after Milestone 3 for the within-mouse Hom story.',
    'Mice on the curation sheet whose session was not matched to an H3 recording are not in this order; sessions not on the sheet yet (2024–25 mice) must be uploaded first.',
]
y = 0.32
for t in notes:
    f.text(0.06, y, '• ' + t, fontsize=9, color=ink, wrap=True); y -= 0.065
pdf.savefig(f); plt.close(f)
pdf.close()

# workbook
from openpyxl import Workbook
w = Workbook(); ws = w.active; ws.title = 'Priority order'
ws.append(['#', 'Mouse', 'Session', 'Genotype', 'Age bin', 'Age (wk)', 'Recorded', 'Current status', 'Locked in age bin after', 'Milestone', 'Path'])
for i, r, tag in rows:
    ws.append([i, r['mouse'], r['session'], r['genotype'], BINS[r['bin']], round(r['age_days'] / 7, 1), r['recorded_date'], r['cur_status'],
               r['after'][(r['genotype'], r['bin'])], ', '.join('Milestone %d' % k for k in tag), r['path']])
ws2 = w.create_sheet('Locked now')
ws2.append(['Mouse', 'Session', 'Genotype', 'Age bin', 'Age (wk)', 'Recorded'])
for r in sorted(home.values(), key=lambda r: (G.index(r['genotype']), r['bin'])):
    if r['cur_rank'] == 0: ws2.append([r['mouse'], r['session'], r['genotype'], BINS[r['bin']], round(r['age_days'] / 7, 1), r['recorded_date']])
w.save(os.path.join(OUT, 'KCNT1_H3_Curation_Priority_121026.xlsx'))

print('locked', dict(locked)); print('marks', marks); print('thin', thin)
print('sheet rows not matched:', [k for k in cur if not any(r['mouse'] == k[0] and r['session'] == k[1] for r in H3)])
for i, r, tag in rows: print(i, r['mouse'], r['session'], r['genotype'], BINS[r['bin']], r['cur_status'], tag)
