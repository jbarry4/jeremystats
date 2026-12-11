"""Figure 2: how to divide the H3 recordings by age, and the longitudinal landscape."""
import json, os, collections, numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

OUT = r"C:\Users\Z390\Desktop\jeremystats\KCNT1 Post Jarvis Analysis\Age Based EEG analysis\Recording Age Survey"
R = json.load(open('final2.json'))
G = ['WT', 'Het', 'Hom']
COL = {'WT': '#2a78d6', 'Het': '#eb6834', 'Hom': '#1baf7a'}
ink, muted, grid = '#1f1f1e', '#6b6a64', '#e4e2dc'
plt.rcParams.update({'font.family': 'Arial', 'font.size': 9, 'axes.edgecolor': muted, 'xtick.color': muted, 'ytick.color': muted})

H3 = [r for r in R if r['in_histogram'] and r['genotype'] in G]
for r in H3: r['wk'] = r['age_days'] / 7
ALL = [r for r in R if r['has_data'] and r['age_days'] is not None and r['genotype'] in G and r['probe_final']]
for r in ALL: r['wk'] = r['age_days'] / 7

SCHEMES = [
    ('2 bins: behavior split (18 wk)', [0, 18, 999], ['<18', '≥18']),
    ('3 bins', [0, 18, 40, 999], ['<18', '18–40', '≥40']),
    ('4 bins', [0, 18, 32, 48, 999], ['<18', '18–32', '32–48', '≥48']),
    ('6 bins (8 wk)', [0, 16, 24, 32, 40, 48, 999], ['<16', '16–24', '24–32', '32–40', '40–48', '≥48']),
]
def table(edges):
    mice = np.zeros((3, len(edges) - 1), int); sess = np.zeros_like(mice); seen = set()
    for r in H3:
        b = np.searchsorted(edges, r['wk'], side='right') - 1; g = G.index(r['genotype'])
        sess[g, b] += 1
        if (r['mouse'], b) not in seen: seen.add((r['mouse'], b)); mice[g, b] += 1
    return mice, sess

fig = plt.figure(figsize=(16, 15))
gs = fig.add_gridspec(3, 4, height_ratios=[1, 1, 2.6], hspace=0.55, wspace=0.3)
fig.suptitle('KCNT1 H3 recordings: ways to divide by age, and who was recorded more than once', x=0.06, ha='left', fontsize=15, fontweight='bold', color=ink, y=0.995)
fig.text(0.06, 0.972, 'Cells = mice (sessions in brackets). A mouse recorded in two bins counts in both. Gray cells have fewer than 3 mice: too thin to compare. '
         'Age from VOS DOB; recordings with no DOB or unknown mouse are left out.', fontsize=9, color=muted, ha='left')

rows_out = []
for i, (name, edges, labs) in enumerate(SCHEMES):
    mice, sess = table(edges)
    ax = fig.add_subplot(gs[0, i])
    for g in range(3):
        for b in range(len(labs)):
            thin = mice[g, b] < 3
            ax.add_patch(plt.Rectangle((b, 2 - g), 0.94, 0.9, color='#ebe9e4' if thin else COL[G[g]], alpha=1 if thin else 0.25 + 0.75 * min(mice[g, b], 12) / 12))
            ax.text(b + 0.47, 2 - g + 0.45, '%d\n(%d)' % (mice[g, b], sess[g, b]), ha='center', va='center', fontsize=9, color=muted if thin else ink)
            rows_out.append([name, G[g], labs[b], int(mice[g, b]), int(sess[g, b])])
    ax.set_xlim(0, len(labs)); ax.set_ylim(0, 3)
    ax.set_xticks(np.arange(len(labs)) + 0.47); ax.set_xticklabels(labs, fontsize=8)
    ax.set_yticks([2.45, 1.45, 0.45]); ax.set_yticklabels(G)
    for s in ax.spines.values(): s.set_visible(False)
    ax.tick_params(length=0)
    nthin = int((mice < 3).sum())
    ax.set_title('%s\n%d of %d cells under 3 mice' % (name, nthin, mice.size), loc='left', fontsize=10, color=ink, fontweight='bold')
    ax.set_xlabel('Age (weeks)', fontsize=8, color=muted)

# row 2: strip of every mouse-day by genotype, with split lines
ax = fig.add_subplot(gs[1, :])
md = {}
for r in H3: md[(r['mouse'], r['recorded_date'])] = r
rng = np.random.default_rng(1)
for g in G:
    xs = [r['wk'] for r in md.values() if r['genotype'] == g]
    ax.scatter(xs, np.full(len(xs), 2 - G.index(g)) + rng.uniform(-0.25, 0.25, len(xs)), s=28, color=COL[g], edgecolor='white', linewidth=0.8, zorder=3)
for x, lab in ((18, '18 wk (behavior split)'), (40, '40'), (32, '32'), (48, '48')):
    ax.axvline(x, color=ink if x == 18 else muted, lw=1.2 if x == 18 else 0.7, ls='-' if x == 18 else ':', zorder=1)
    ax.text(x + 0.5, 2.55, lab, fontsize=8, color=ink if x == 18 else muted)
ax.set_yticks([2, 1, 0]); ax.set_yticklabels(G); ax.set_ylim(-0.5, 2.75); ax.set_xlim(0, 88)
ax.set_xlabel('Age at recording (weeks)')
ax.set_title('Every H3 recording day (one dot per mouse per day, %d mouse-days from %d mice)' % (len(md), len({r["mouse"] for r in H3})), loc='left', fontsize=11, fontweight='bold', color=ink)
ax.grid(axis='x', color=grid, zorder=0)
for s in ('top', 'right', 'left'): ax.spines[s].set_visible(False)

# row 3: longitudinal landscape, all probes
ax = fig.add_subplot(gs[2, :])
bym = collections.defaultdict(list)
for r in ALL: bym[r['mouse']].append(r)
mice = sorted(bym, key=lambda m: (G.index(bym[m][0]['genotype']), min(r['wk'] for r in bym[m])))
mice = [m for m in mice if any(r['probe_final'] == 'H3' for r in bym[m])]
lrows = []
for y, m in enumerate(mice):
    rs = bym[m]; g = rs[0]['genotype']
    days = collections.defaultdict(set)
    for r in rs: days[r['recorded_date']].add(r['probe_final'])
    wks = {d: [r['wk'] for r in rs if r['recorded_date'] == d][0] for d in days}
    span = (min(wks.values()), max(wks.values()))
    ax.plot(span, [y, y], color=COL[g], lw=1.5, alpha=0.6, zorder=2)
    for d, ps in days.items():
        if 'H3' in ps:
            ax.scatter(wks[d], y, s=40, color=COL[g], edgecolor='white', linewidth=0.8, zorder=6)
        if 'H10' in ps:
            ax.scatter(wks[d], y, s=70, facecolor='white', edgecolor=COL[g], linewidth=1.4, zorder=5, marker='s')
    h3d = sorted(d for d, ps in days.items() if 'H3' in ps)
    h3w = sorted(wks[d] for d in h3d)
    ax.text(89, y, '%s  %d H3 day%s%s' % (m, len(h3d), '' if len(h3d) == 1 else 's',
            (', %.0f wk apart' % (h3w[-1] - h3w[0]) if h3w[-1] - h3w[0] >= 1 else ', same week') if len(h3d) > 1 else ''), va='center', fontsize=7.5, color=ink)
    lrows.append([m, g, len(rs), len(days), len(h3d), sum(1 for ps in days.values() if 'H10' in ps), round(h3w[0], 1), round(h3w[-1], 1),
                  round(h3w[-1] - h3w[0], 1), round(span[1] - span[0], 1), ', '.join(h3d), ', '.join(sorted(d for d, ps in days.items() if 'H10' in ps))])
ax.axvline(18, color=ink, lw=1.2, zorder=1)
ax.set_yticks([]); ax.set_ylim(-1, len(mice)); ax.invert_yaxis(); ax.set_xlim(0, 88)
ax.set_xlabel('Age at recording (weeks)')
ax.grid(axis='x', color=grid, zorder=0)
for s in ('top', 'right', 'left'): ax.spines[s].set_visible(False)
nlong = sum(1 for l in lrows if l[4] > 1); nlong4 = sum(1 for l in lrows if l[8] >= 4)
ax.set_title('Longitudinal landscape: each mouse with an H3 recording (n = %d). ● H3 day   □ H10 day   line = first to last recording.  '
             '%d mice have H3 on 2+ days; %d of them span 4+ weeks.' % (len(mice), nlong, nlong4), loc='left', fontsize=11, fontweight='bold', color=ink)
for g in G:
    ys = [i for i, m in enumerate(mice) if bym[m][0]['genotype'] == g]
    ax.text(-1, np.mean(ys), g, ha='right', va='center', fontsize=11, fontweight='bold', color=COL[g])
fig.savefig(os.path.join(OUT, 'H3_age_splits_and_longitudinal_121026.png'), dpi=180, bbox_inches='tight')
fig.savefig(os.path.join(OUT, 'H3_age_splits_and_longitudinal_121026.pdf'), bbox_inches='tight')

wb = Workbook(); ws = wb.active; ws.title = 'Age splits'
ws.append(['Scheme', 'Genotype', 'Age bin (wk)', 'Mice', 'H3 sessions'])
for r in rows_out: ws.append(r)
ws2 = wb.create_sheet('Longitudinal')
ws2.append(['Mouse', 'Genotype', 'Recordings (all probes)', 'Recording days', 'H3 days', 'H10 days', 'First H3 age (wk)', 'Last H3 age (wk)', 'H3 span (wk)', 'All-probe span (wk)', 'H3 dates', 'H10 dates'])
for r in lrows: ws2.append(r)
for w in (ws, ws2):
    for c in w[1]: c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='3A3A38')
wb.save(os.path.join(OUT, 'Recording_Age_Splits_121026.xlsx'))
for r in rows_out[:6]: print(r)
for l in lrows:
    if l[4] > 1 or l[5]: print(l[:10])
