"""Market level: return of the equal-weight halal universe from the open of t+1 to later opens, given what is known before the open of t+1."""
from common import *
P = load_panel(); U = universe(P); S = Study(P, U); r = cc(P); T, C = r.shape; I = load_index(dates=P.dates).close.values
M = {h: np.nanmean(np.where(U, S.F[h], np.nan), 1) for h in HS}
def rowm(m, name, hs=HS):
    o = [f'{name:38s}']
    for i0, i1 in S.per:
        x = np.zeros(T, bool); x[i0:i1] = m[i0:i1]; o.append(f'n={x.sum():4d}')
        for h in hs:
            y = M[h][x]; y = y[np.isfinite(y)]
            o.append(f'{100 * y.mean():6.2f}({y.mean() / y.std() * np.sqrt(len(y) / max(1, min(h, 1e9)) if False else len(y)) / np.sqrt(max(1, min(h, len(y) and h * x.mean() * T / max(1, x[i0:i1].size) + 1))):4.1f})' if len(y) > 4 else '    -     ')
        o.append(' | ')
    print(' '.join(o), flush=True)
mr = np.nanmean(np.where(U, r, np.nan), 1); ti = np.r_[np.nan, I[1:] / I[:-1] - 1]; br = np.nanmean(np.where(U, r > 0, np.nan), 1)
print('corr EW close-close day t with EW open(t+1)->open(t+2):', [round(np.corrcoef(mr[a:b - 3], M[1][a:b - 3])[0, 1], 3) for a, b in S.per])
print(' ' * 38, ' '.join(f'   h={h:<3d}  ' for h in HS))
rowm(np.ones(T, bool), 'all days')
for a, b in ((-.2, -.05), (-.05, -.03), (-.03, -.02), (-.02, -.01), (-.01, 0), (0, .01), (.01, .02), (.02, .04), (.04, .2)): rowm((mr >= a) & (mr < b), f'EW day {a:+.2f} to {b:+.2f}')
for n in (3, 5, 10, 20):
    x = roll(mr[:, None], n, 'sum')[:, 0]; 
    for q in (-.15, -.10, -.07): rowm(x < q, f'EW {n}d sum < {q}')
    for q in (.05, .10): rowm(x > q, f'EW {n}d sum > {q}')
ldn = (P.ld_close & U).sum(1) / U.sum(1)
for q in (.05, .15, .3): rowm(ldn > q, f'share of limit-downs > {q}'); rowm((np.r_[0, ldn[:-1]] > q) & (mr > 0), f'  day after, market up')
for n in (20, 50, 100, 200):
    ma = roll(I[:, None], n)[:, 0]; rowm(I > ma, f'TASI > {n}d avg'); rowm(I <= ma, f'TASI <= {n}d avg')
print('--- outside markets, known before the open')
for nm in ('wti', 'brent', 'spx', 'eem', 'vix'):
    x = ext(nm, P.dates); g = np.r_[np.nan, x[1:] / x[:-1] - 1]
    op = np.nanmean(np.where(S.U & S.can, lag(P.open, -1) if False else np.nan, np.nan), 1) if False else None
    gap = np.full(T, np.nan); gap[:-1] = np.nanmean(np.where(U[:-1], P.open[1:] / P.close_ff[:-1] - 1, np.nan), 1)
    intr = np.full(T, np.nan); intr[:-1] = np.nanmean(np.where(U[:-1], P.close[1:] / P.open[1:] - 1, np.nan), 1)
    for a, b in S.per:
        k = np.isfinite(g[a:b]) & np.isfinite(gap[a:b]) & np.isfinite(intr[a:b]) & np.isfinite(M[1][a:b]); f = lambda y: round(np.corrcoef(g[a:b][k], y[a:b][k])[0, 1], 3); print(nm, 'corr with next gap', f(gap), 'with open->close', f(intr), 'open->next open', f(M[1]), end='  ;  ')
    print()
    s = (.02, .04) if nm in ('wti', 'brent') else (.01, .02) if nm != 'vix' else (.07, .15)
    rowm(g > s[1], f'{nm} > +{s[1]}'); rowm((g > s[0]) & (g <= s[1]), f'{nm} +{s[0]} to +{s[1]}'); rowm((g < -s[0]) & (g >= -s[1]), f'{nm} -{s[0]} to -{s[1]}'); rowm(g < -s[1], f'{nm} < -{s[1]}')
    for n in (20, 60): ma = roll(x[:, None], n)[:, 0]; rowm(x > ma, f'{nm} > its {n}d avg'); rowm(x <= ma, f'{nm} <= its {n}d avg')
