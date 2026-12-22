"""Pre-registered robustness suite on the frozen rules.  usage: robustness.py PART   (random | plateau | capacity | survivor | delay | dsr)"""
import sys, os, json, numpy as np, pandas as pd, multiprocessing as mp, warnings; warnings.filterwarnings('ignore')
import lib, engine, frozen, strategies as S
from scipy.stats import norm
S0, E0 = '2021-01-01', '2026-12-21'; part = sys.argv[1]; N = list(frozen.SPEC['architectures']); U = frozen.SPEC['universe']; pd.set_option('display.width', 220, 'display.max_columns', 30)
C = ['net_day_geo', 'CAGR', 'maxDD', 'sharpe', 'trades', 'win', 'PF']; f3 = lambda v: f'{v:.3g}'
def save(R, k): R.to_csv(f'results/robust_{k}.csv', index=False); print(R.to_string(index=False, float_format=f3))
if part == 'random':
    # same entry dates, same holding periods, same slot size, same costs; only the stock is random (drawn from the names eligible the evening before)
    D = lib.load(design=False, **U); O, Cx, cost = D['o'], D['c'], D['cost']; ff = pd.DataFrame(Cx).ffill().values; rng = np.random.default_rng(1); rows = []
    for n in N:
        for w, a, b in (('design', '2015-01-01', '2020-12-31'), ('oos', S0, E0)):
            r = frozen.run(D, n, a, b); t = r.tr; ti, to, j = t.t_in.values.astype(int), t.t_out.values.astype(int), t.j.values.astype(int); act = (t.p_out / t.p_in - 1).values - 2 * cost[ti, j]; el = [np.where(D['elig'][i - 1] & np.isfinite(O[i]))[0] for i in ti]
            sims = np.empty((2000, len(ti)))
            for q in range(len(ti)): p = el[q][rng.integers(len(el[q]), size=2000)]; sims[:, q] = ff[to[q], p] / O[ti[q], p] - 1 - 2 * cost[ti[q], p]
            m = sims.mean(1); rows.append(dict(arch=n, window=w, trades=len(ti), mean_trade_actual=100 * act.mean(), mean_trade_random=100 * m.mean(), rand_p95=100 * np.percentile(m, 95), rand_max=100 * m.max(), p_value=(m >= act.mean()).mean(), median_actual=100 * np.median(act), median_random=100 * np.median(sims)))
    save(pd.DataFrame(rows), 'random')
if part == 'plateau':
    D = lib.load(design=False, **U); r = np.random.default_rng(7); ch = lambda *a: a[r.integers(len(a))]; J = []
    for i in range(48):
        p = dict(hold=ch(15, 20, 25, 30), gap=ch(.06, .08, .10), rv=ch(2.0, 3.0, 4.0)); q = dict(near_high=ch(.85, .875, .90), trail=ch(4, 5, 6), M=ch(10, 12, 15), lbs=ch(((126, 0), (63, 0)), ((126, 0),), ((126, 21), (63, 0)))); J.append(dict(sleeves=[('pivot', p, {'reg': 0}), ('momentum', q, {})], K=ch(4, 5, 6), reg=ch('spy200', 'b200')))
    for n in (126, 63): S.RK(D, n)
    S.RK(D, 126, 21); S.AV(D, 50); S.HH(D, 252); S.SMA(D, 50); S.SMA(D, 200); S.REG(D, 'spy200'); S.REG(D, 'b200')
    def job(kw): o = engine.Book(D).run(**{**S.multi(D, **kw), 'start': S0, 'end': E0}).stats(); return {**{k: o[k] for k in C}, 'cfg': json.dumps(kw)}
    with mp.get_context('fork').Pool(3) as p: R = pd.DataFrame(p.map(job, J, chunksize=2))
    R.to_csv('results/robust_plateau.csv', index=False); print(R[C].describe(percentiles=[.1, .25, .5, .75, .9]).round(3).to_string())
if part == 'capacity':
    D = lib.load(design=False, **U); rows = []
    for n in N:
        g = frozen.build(D, n)
        for c in (5e4, 1e5, 2.5e5, 5e5, 1e6, 5e6):
            r = frozen.run(D, n, S0, E0, g, cash0=c); t = r.tr; pc = (t.shares * t.p_in).values / D['adv'][t.t_in.values.astype(int) - 1, t.j.values.astype(int)]; o = r.stats(); rows.append(dict(arch=n, start=c, CAGR=o['CAGR'], maxDD=o['maxDD'], sharpe=o['sharpe'], pos_pct_ADV_med=100 * np.median(pc), pos_pct_ADV_p95=100 * np.percentile(pc, 95), at_1pct_cap=100 * (pc > .0099).mean()))
    save(pd.DataFrame(rows), 'capacity')
if part == 'survivor':
    rows = []
    for tag, uni in (('halal PIT (frozen)', 'halal'), ('survivors only: still listed Dec 2026', 'halal'), ('no Sharia screen', 'all')):
        D = lib.load(design=False, min_adv=U['min_adv'], min_px=U['min_px'], universe=uni)
        if tag.startswith('surv'): D['elig'] = D['elig'] & (D['meta'].in_yahoo.values & (D['meta']['last'] >= '2026-12-01').values)[None, :]
        for n in N:
            for w, a, b in (('design', '2015-01-01', '2020-12-31'), ('oos', S0, E0)): o = frozen.run(D, n, a, b).stats(); rows.append(dict(universe=tag, arch=n, window=w, **{k: o[k] for k in C}))
    save(pd.DataFrame(rows), 'survivor')
if part == 'delay':
    D = lib.load(design=False, **U); rows = []
    for n in N:
        g = frozen.build(D, n)
        for d in (0, 1, 2):
            h = dict(g); h['score'] = lib.lag(g['score'], d) if d else g['score']; h['typ'] = np.vstack([np.zeros((d, g['typ'].shape[1]), 'int8'), g['typ'][:-d]]) if d and g.get('typ') is not None else g.get('typ'); h['stop0'] = lib.lag(g['stop0'], d) if d and g.get('stop0') is not None else g.get('stop0'); o = frozen.run(D, n, S0, E0, h).stats(); rows.append(dict(arch=n, extra_delay_days=d, **{k: o[k] for k in C}))
        for q in ('p0935', 'p1000'): o = frozen.run(D, n, S0, '2026-03-31', {**g, 'fill': q}).stats(); rows.append(dict(arch=n, extra_delay_days=f'entry at {q[1:]} (to Mar-2026)', **{k: o[k] for k in C}))
        o = frozen.run(D, n, S0, '2026-03-31', g).stats(); rows.append(dict(arch=n, extra_delay_days='entry at open (to Mar-2026)', **{k: o[k] for k in C}))
    save(pd.DataFrame(rows), 'delay')
if part == 'dsr':
    # deflated Sharpe (Bailey & Lopez de Prado): is the best design-window Sharpe more than luck after this many trials? plus bootstrap of the OOS daily mean
    T = pd.concat([pd.read_csv('results/trials_pass1.csv'), pd.read_csv('results/trials.csv')]); n = len(T) + 30; v = (T.sharpe / 252 ** .5).var(); e = .5772156649; sr0 = v ** .5 * ((1 - e) * norm.ppf(1 - 1 / n) + e * norm.ppf(1 - 1 / (n * np.e))); rng = np.random.default_rng(3); rows = []; D = lib.load(design=True, **U)
    for a in N:
        x = frozen.run(D, a, '2015-01-01', '2020-12-31').r.values; s = x.mean() / x.std(); z = (x - x.mean()) / x.std(); dsr = norm.cdf((s - sr0) * (len(x) - 1) ** .5 / (1 - (z ** 3).mean() * s + ((z ** 4).mean() - 1) / 4 * s * s) ** .5)
        q = pd.read_csv(f'results/equity_{a}.csv', index_col=0).iloc[:, 0]; y = np.log(np.r_[q.iloc[0] / 5e4, (q / q.shift()).dropna().values]); L = len(y); st = rng.integers(0, L - 21, (5000, L // 21 + 1)); bs = 100 * np.expm1(np.array([np.concatenate([y[i:i + 21] for i in w])[:L].mean() for w in st])); rows.append(dict(arch=a, trials=n, design_SR=s * 252 ** .5, SR_expected_from_luck=sr0 * 252 ** .5, deflated_SR_prob=dsr, oos_day_pct=100 * np.expm1(y.mean()), ci5=np.percentile(bs, 5), ci95=np.percentile(bs, 95), P_ge_0_30=(bs >= .30).mean(), P_le_0=(bs <= 0).mean()))
    save(pd.DataFrame(rows), 'dsr')
