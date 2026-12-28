"""One run of the frozen rules. `python3 exam.py design` rehearses on the design period; `HUNT_UNLOCK=1 python3 exam.py sealed` opens the sealed period once.
Sealed mode needs FROZEN.json, unchanged files and a clean git tree. Results: results/<mode>.json, results/<mode>_*.csv"""
import os, sys, json, hashlib, subprocess, datetime
H = os.path.dirname(os.path.abspath(__file__)); os.environ.setdefault('OMP_NUM_THREADS', '4')
FILES = ['PROTOCOL.md', 'INFO_RUN.md', 'exam.py', 'news/lib.py', 'news/candidates.py', 'saudi/lib.py', 'saudi/candidates_a.py', 'saudi/candidates_b.py', 'saudi/design_b/feat.py', 'saudi/design_b/model.py', 'saudi/universe.csv_', 'news/classification.csv']
DATA = ['data/saudi/_sealed/panel_full.npz', 'data/saudi/_sealed/ext.csv', 'data/saudi/_sealed/index.csv', 'data/saudi/universe.csv', 'data/saudi/panel_design.npz', 'data/news/_sealed/events.pkl', 'data/news/events.pkl']
sha = lambda p: hashlib.sha256(open(os.path.join(H, p), 'rb').read()).hexdigest()
FILES = [f for f in FILES if not f.endswith('_')]
mode = sys.argv[1] if len(sys.argv) > 1 else ''
if mode == 'freeze':
    json.dump({f: sha(f) for f in FILES + DATA}, open(H + '/FROZEN.json', 'w'), indent=1); print('frozen', len(FILES + DATA), 'files'); sys.exit()
assert mode in ('design', 'sealed')
SEALED = mode == 'sealed'
if SEALED:
    assert os.environ.get('HUNT_UNLOCK') == '1', 'locked'
    F = json.load(open(H + '/FROZEN.json')); bad = [f for f, h in F.items() if sha(f) != h]; assert not bad, bad
    assert not subprocess.run(['git', 'status', '--porcelain', '.'], cwd=H, capture_output=True, text=True).stdout.strip(), 'commit first'
    assert not os.path.exists(H + '/results/sealed.json'), 'already opened'
import numpy as np, pandas as pd
os.makedirs(H + '/results', exist_ok=True); OUT = {'mode': mode, 'started': datetime.datetime.now(datetime.UTC).isoformat()}

# ---------------------------------------------------------------- Saudi market
sys.path[:0] = [H + '/saudi', H + '/saudi/design_b', H]
import lib, candidates_a as ca, candidates_b as cb
P = lib.load_panel(sealed=SEALED); i0 = P.i1 if SEALED else P.i0; i1 = int(np.searchsorted(P.dates, np.datetime64('2026-12-25'))) if SEALED else len(P.dates)
U = lib.universe(P)

def figures(e, dates, cap):
    e = np.asarray(e, float); d = pd.DatetimeIndex(dates); r = np.r_[e[0] / cap - 1, e[1:] / e[:-1] - 1]; pk = np.maximum.accumulate(np.r_[cap, e])[1:]
    s = pd.Series(e, d); y = s.groupby(d.year).last(); p = y.shift().fillna(cap); n = s.groupby(d.year).size()
    return dict(per_day=100 * ((max(e[-1], 1e-9) / cap) ** (1 / len(e)) - 1), simple=100 * r.mean(), dd=100 * (e / pk - 1).min(), worst_day=100 * r.min(), multiple=e[-1] / cap, days=len(e),
                by_year={int(k): round(100 * (y[k] / p[k] - 1), 1) for k in y.index}, by_year_per_day={int(k): round(100 * ((max(y[k], 1e-9) / p[k]) ** (1 / n[k]) - 1), 4) for k in y.index}, days_up=100 * (r > 0).mean())

def saudi_trades(R):
    """closed trades plus the value of what is still held"""
    t = R['trades']; g = list((t.got - t.paid) / t.eq0) if 'eq0' in t else None; return t

def without_best(R, end, n=10):
    """compound rate after removing the log contribution of the ten best trades; each gain measured against the account at the entry decision; open positions valued at the last close"""
    e = R['equity']; d0 = R['row0']; t = R['trades']; g = [(b - a) / e[max(int(r) - 1 - d0, 0)] for a, b, r in zip(t.paid, t.got, t.entry_row)]
    g += R['open_gain']; g = np.sort(np.array(g))[::-1][:n]; return 100 * (np.exp((np.log(e[-1] / lib.CAPITAL) - np.log1p(g).sum()) / len(e)) - 1)

def book(sig, cost=.002, fill='open', capital=None, start=None, end=None, slots=None):
    a, b = (i0 if start is None else start), (i1 if end is None else end); R = lib.simulate_slots(P, sig[0], sig[1], slots=sig[2], cost=cost, fill=fill, capital=capital or lib.CAPITAL, start=a, end=b); R['row0'] = a
    held = np.flatnonzero(np.asarray(R['shares']) > 0); t = R['trades']; val = np.asarray(R['shares'])[held] * P.close_ff[b - 1, held]
    # cost basis of open positions = money that left the account and did not come back in closed trades
    basis = lib.CAPITAL + (t.got - t.paid).sum() - R['cash']; tot = val.sum() - basis; R['open_gain'] = [float(tot * v / val.sum() / R['equity'][-1]) for v in val] if len(held) else []; R['open_value_share'] = float(val.sum() / R['equity'][-1]) if len(held) else 0.; return R

print('training', flush=True); G = cb.forecast(P); S = {'b2_ml_buffer_market': cb.rules(P, G, timing=True), 'a1_wide_range': (*ca.signals(P, 'a1_wide_range'), ca.SLOTS), 'b1_ml_buffer (same model, no market state)': cb.rules(P, G)}
eqs = {}; OUT['saudi'] = {}
for k, sig in S.items():
    R = book(sig); o = figures(R['equity'], R['dates'], lib.CAPITAL); eqs[k] = R['equity']; o['trades'] = len(R['trades']); o['held_at_end'] = R['open_value_share']; o['mean_trade'] = 100 * float(R['trades'].ret.mean()); o['median_trade'] = 100 * float(R['trades'].ret.median()); o['win'] = 100 * float((R['trades'].ret > 0).mean()); o['invested'] = float(R['npos'].mean() / sig[2])
    o['without_best_10'] = without_best(R, i1)
    for nm, kw in (('zero_cost', dict(cost=0.)), ('cost_030', dict(cost=.003)), ('double_cost', dict(cost=.004)), ('worst_fill', dict(fill='worst')), ('capital_20k_usd', dict(capital=75000.)), ('capital_500k_usd', dict(capital=1875000.))):
        q = book(sig, **kw); o[nm] = figures(q['equity'], q['dates'], kw.get('capital', lib.CAPITAL))['per_day']
    late = (np.vstack([np.full((1, P.close.shape[1]), np.nan), sig[0][:-1]]), np.vstack([np.zeros((1, P.close.shape[1]), bool), sig[1][:-1]]), sig[2]); q = book(late); o['one_session_late'] = figures(q['equity'], q['dates'], lib.CAPITAL)['per_day']
    R['trades'].to_csv(f"{H}/results/{mode}_trades_{k.split()[0]}.csv", index=False); OUT['saudi'][k] = o; print(k, json.dumps(o), flush=True)

# baskets
mon = pd.DatetimeIndex(P.dates).to_period('M'); last = np.r_[mon[1:] != mon[:-1], False]; W = np.full(P.close.shape, np.nan)
for t in np.flatnonzero(last | (np.arange(len(P.dates)) == i0)):
    m = U[t]; W[t] = np.where(m, 1. / max(m.sum(), 1), 0.)
R = lib.simulate_weights(P, W, start=i0, end=i1); eqs['equal-weight halal basket'] = R['equity']; OUT['saudi']['equal-weight halal basket, monthly'] = figures(R['equity'], R['dates'], lib.CAPITAL)
on = ca.phase(P, U); on = np.asarray(on[0] if isinstance(on, tuple) else on).astype(bool); W2 = np.full(P.close.shape, np.nan)
for t in range(i0, i1):
    if t == i0 or on[t] != on[t - 1] or (last[t] and on[t]): m = U[t]; W2[t] = np.where(m, 1. / max(m.sum(), 1), 0.) if on[t] else 0.
R = lib.simulate_weights(P, W2, start=i0, end=i1); eqs['basket in rising phase only'] = R['equity']; OUT['saudi']['same basket, only while the market phase of a1 is on'] = figures(R['equity'], R['dates'], lib.CAPITAL)
x = lib.load_index(SEALED, dates=P.dates).close.values[i0 - 1:i1]; OUT['saudi']['TASI, no dividends'] = figures(x[1:], P.dates[i0:i1], x[0])

# placebo: every share gets another share's scores
rng = np.random.default_rng(0); pl = {k: [] for k in ('b2_ml_buffer_market', 'a1_wide_range')}; C = P.close.shape[1]; hal = np.flatnonzero(P.halal & ~P.fund)
for z in range(40):
    m = np.arange(C); m[hal] = rng.permutation(hal); s2 = np.where(np.isfinite(G.score[:, m]), G.score[:, m], np.nan); s2 = np.where(U & ~np.isfinite(s2), 0., np.where(U, s2, np.nan)); g2 = type(G)(score=s2, state=G.state)
    R = book(cb.rules(P, g2, timing=True)); pl['b2_ml_buffer_market'].append(figures(R['equity'], R['dates'], lib.CAPITAL)['per_day'])
    s, x_ = S['a1_wide_range'][:2]; noise = np.where(np.isfinite(s), rng.random((1, C)) + .05 * rng.standard_normal(s.shape).cumsum(0) / 20, np.nan); k_ = np.nan_to_num(pd.DataFrame(np.where(U, noise, np.nan)).rank(axis=1, pct=True).values, nan=1.) < 1 - ca.KEEP
    R = book((noise, (k_ & U) | ~np.broadcast_to(on[:, None], s.shape), ca.SLOTS)); pl['a1_wide_range'].append(figures(R['equity'], R['dates'], lib.CAPITAL)['per_day'])
OUT['saudi_placebo'] = {k: dict(median=float(np.median(v)), p95=float(np.quantile(v, .95)), best=float(max(v)), beaten=float(np.mean(np.array(v) < OUT['saudi'][k]['per_day']))) for k, v in pl.items()}; print('placebo', OUT['saudi_placebo'], flush=True)

# does the ranking still work: rank correlation with the open-to-open return of the next 5 sessions
o = P.open; ic = {}; T = len(P.dates)
for t in range(i0, i1 - 7):
    f = np.log(P.close_ff[t + 5] / P.close_ff[t + 1]); m = U[t] & np.isfinite(G.score[t]) & np.isfinite(f)
    if m.sum() > 20: ic.setdefault(int(str(P.dates[t])[:4]), []).append(pd.Series(G.score[t][m]).corr(pd.Series(f[m]), method='spearman'))
OUT['saudi_rank_correlation'] = {k: round(float(np.nanmean(v)), 4) for k, v in ic.items()}; print('rank correlation', OUT['saudi_rank_correlation'], flush=True)
r = np.diff(np.log(np.r_[lib.CAPITAL, eqs['b2_ml_buffer_market']])); L = 20; B = [np.concatenate([r[a:a + L] for a in rng.integers(0, len(r) - L, len(r) // L + 1)])[:len(r)].mean() for _ in range(5000)]; OUT['saudi']['b2_ml_buffer_market']['range95'] = [100 * float(np.expm1(q)) for q in np.quantile(B, [.025, .975])]; OUT['saudi']['b2_ml_buffer_market']['resamples_reaching_030'] = float(np.mean(np.expm1(B) >= .003))
pd.DataFrame({k: v for k, v in eqs.items()}, index=pd.DatetimeIndex(P.dates[i0:i1])).to_csv(f'{H}/results/{mode}_saudi_daily.csv')

# ---------------------------------------------------------------- listing news
from news.candidates import CANDIDATES, run
from news.lib import load_events
span = dict(start='2025-01-01', end='2026-12-26') if SEALED else dict(start='2018-01-01', end='2024-12-31'); OUT['news'] = {}; ne = {}
for k in ('N2_listing_plus_strong_reaction', 'N1_binance_listing'):
    R = run(k, sealed=SEALED, fill_minutes=1, **span); e = R['equity']; o = figures(e.values, e.index, 50000.); ne[k] = e; t = R['trades']; ok = t[t.status == 'ok'] if len(t) else t
    o.update(orders=len(t), trades=len(ok), mean_trade=100 * float(ok.ret.mean()) if len(ok) else None, median_trade=100 * float(ok.ret.median()) if len(ok) else None, win=100 * float((ok.ret > 0).mean()) if len(ok) else None, filled=float(ok.filled.mean()) if len(ok) else None)
    if len(ok): a = [float(e.asof(x - pd.Timedelta('1D')) if x - pd.Timedelta('1D') >= e.index[0] else 50000.) for x in ok.entry]; g = np.sort(ok.pnl.values / np.array(a))[::-1][:10]; o['without_best_10'] = 100 * (np.exp((np.log(e.iloc[-1] / 50000) - np.log1p(g).sum()) / len(e)) - 1)
    for nm, kw in (('five_minute_fill', dict(fill_minutes=5)), ('double_cost', dict(fill_minutes=1, cost=.004)), ('no_volume_cap_cannot_be_traded', dict(fill_minutes=1, part=1e9))): o[nm] = run(k, sealed=SEALED, **kw, **span)['stats']['per_day_pct']
    t.to_csv(f'{H}/results/{mode}_trades_{k[:2]}.csv', index=False); OUT['news'][k] = o; print(k, json.dumps(o, default=str), flush=True)
pd.DataFrame(ne).to_csv(f'{H}/results/{mode}_news_daily.csv')
E_ = load_events(sealed=SEALED); OUT['news_events'] = E_.groupby(['exchange', 'kind']).size().unstack(fill_value=0).to_dict('index')
OUT['finished'] = datetime.datetime.now(datetime.UTC).isoformat(); json.dump(OUT, open(f'{H}/results/{mode}.json', 'w'), indent=1, default=str); print('done')
