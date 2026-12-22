import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, lib
from matplotlib.ticker import FixedLocator, NullLocator
ink, sec, grid = '#191919', '#666666', '#e6e6e6'; plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'text.color': ink, 'axes.labelcolor': sec, 'xtick.color': sec, 'ytick.color': sec})
f, (a, b) = plt.subplots(1, 2, figsize=(15, 5.8), gridspec_kw=dict(width_ratios=[1.6, 1], wspace=.52), facecolor='white')
E = {n: pd.read_csv(f'results/equity_{n}.csv', index_col=0, parse_dates=True).iloc[:, 0] for n in ('C_ENGINE', 'A_LEADERS', 'B_PIVOT')}; ix = E['C_ENGINE'].index
s = pd.read_parquet(f'{lib.ROOT}/yh/yahoo_px.parquet', filters=[('ticker', '==', 'SPUS')]).drop_duplicates('d').set_index('d').adj; s0 = s[:'2020-12-31'].iloc[-1]; E['SPUS'] = 5e4 * s.reindex(ix).ffill() / s0; tgt = pd.Series(5e4 * 1.003 ** np.arange(1, len(ix) + 1), ix)
S = [('SPUS', '#8a8a8a', 'SPUS halal index'), ('A_LEADERS', '#f47230', 'A  Leaders'), ('C_ENGINE', '#257de0', 'C  Two-sleeve engine'), ('B_PIVOT', '#00b894', 'B  Episodic pivot')]
a.plot(ix, tgt, color=sec, lw=1.5, ls=(0, (6, 4)), zorder=2)
for k, c, n in S: a.plot(ix, E[k], color=c, lw=2, solid_joinstyle='round', zorder=3)
a.set_yscale('log'); a.yaxis.set_major_locator(FixedLocator([2.5e4, 5e4, 1e5, 2.5e5, 5e5, 1e6, 2.5e6, 5e6])); a.yaxis.set_minor_locator(NullLocator()); a.set_yticklabels(['$25k', '$50k', '$100k', '$250k', '$500k', '$1M', '$2.5M', '$5M']); a.set_ylim(1.7e4, 6e6)
fm = lambda v: f'${v/1e6:.1f}M' if v > 1e6 else f'${v/1e3:.0f}k'; x1 = ix[-1] + pd.Timedelta('25D')
for v, n in [(tgt.iloc[-1], 'Target: 0.30% a day')] + [(E[k].iloc[-1], n) for k, _, n in S]: a.annotate(f'{fm(v)}  {n}', (x1, v), va='center', fontsize=9.5, color=ink, annotation_clip=False)
a.set_title('Out of sample, no design came near the target\n', loc='left', fontsize=12.5, fontweight='bold', color=ink); a.text(0, 1.025, '$50,000 invested Jan 2021 to Dec 2026, after costs, log scale', transform=a.transAxes, color=sec)
d = pd.read_csv('results/trials.csv'); d = d[d.tag.str.startswith('r_epmo')].CAGR.values; o = pd.read_csv('results/robust_plateau.csv').CAGR.values; rng = np.random.default_rng(0)
for i, v, c in ((0, d, '#257de0'), (1, o, '#f47230')): b.scatter(i + rng.uniform(-.13, .13, len(v)), v, s=46, color=c, edgecolor='white', lw=1.2, zorder=3); m = np.median(v); b.plot([i - .22, i + .22], [m, m], color=ink, lw=2, zorder=4); b.annotate(f'median {m:+.0f}%'.replace('-', '−'), (i + .25, m), va='center', fontsize=10, color=ink)
b.axhline(0, color='#bdbdbd', lw=1, zorder=1); b.axhline(112.7, color=sec, lw=1.5, ls=(0, (6, 4))); b.text(1.62, 109, 'Target: 113% a year', ha='right', va='top', color=ink, fontsize=9.5); b.set_xlim(-.4, 1.65); b.set_ylim(-28, 122); b.set_xticks([0, 1], ['Design\n2015–2020', 'Out of sample\n2021–2026']); b.set_yticks([-25, 0, 25, 50, 75, 100], ['−25%', '0%', '25%', '50%', '75%', '100%'])
b.set_title('The edge faded in all 48 variants\n', loc='left', fontsize=12.5, fontweight='bold', color=ink); b.text(0, 1.025, 'Engine C, net annual return, one dot per parameter set', transform=b.transAxes, color=sec)
for q in (a, b): q.grid(axis='y', color=grid, lw=1); q.set_axisbelow(True); [q.spines[k].set_visible(False) for k in ('top', 'right', 'left')]; q.spines['bottom'].set_color('#bdbdbd'); q.tick_params(length=0)
f.savefig('results/oos_overview.png', dpi=170, bbox_inches='tight', facecolor='white'); print({k: round(v.iloc[-1]) for k, v in E.items()}, round(tgt.iloc[-1]), len(ix))
