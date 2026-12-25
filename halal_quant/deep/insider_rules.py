"""Insider-purchase family (design only, <= 2020-12-31). events(D) -> one row per (stock j, row t) on which at least one genuine open-market purchase became public.
usage: insider_rules.py events (event table) | study (forward returns) | rf (walk-forward model) | final (the reported rules) | null (placebo grid)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, kit as K
W = f'{K.S}/work/deep_insider{K.SFX}'; os.makedirs(W, exist_ok=True)
CXO = r'chief exec|\bceo\b|chief financ|\bcfo\b|principal exec|principal financ'; CEO = r'chief exec|\bceo\b|principal exec'; CFO = r'chief financ|\bcfo\b|principal financ'
def clean(D):
    """genuine open-market purchases: acquired, price inside the day's traded range (3% tolerance) on the transaction date, filed 0-10 days after the trade, joint filings of the same trade counted once"""
    i = K.insider(); p = i[(i.code == 'P') & (i.ad == 'A') & (i.t_known > 0) & (i.price > 0) & (i.shares > 0)].copy(); d = D['dates']; p['lag'] = (p.filed - p.tx_date).dt.days; n0 = len(p); p = p[(p.lag >= 0) & (p.lag <= 10)]
    tx = np.clip(d.searchsorted(p.tx_date.values, side='right') - 1, 0, None); j = p.j.values; f = D['raw_c'][tx, j] / D['c'][tx, j]; lo, hi = D['l'][tx, j] * f, D['h'][tx, j] * f; p['om'] = (p.price.values >= lo * .97) & (p.price.values <= hi * 1.03); p['tx_t'] = tx; p['padj'] = p.price.values / f
    p['val'] = p.price * p.shares; p = p[p.om]; p = p.drop_duplicates(['j', 'tx_date', 'shares', 'price']); p['et'] = p.accepted_at.dt.tz_convert('America/New_York').dt.hour * 60 + p.accepted_at.dt.tz_convert('America/New_York').dt.minute
    t = p.title.fillna('').str.lower(); p['cxo'] = t.str.contains(CXO) & p.is_officer; p['ceo'] = t.str.contains(CEO) & p.is_officer; p['cfo'] = t.str.contains(CFO) & p.is_officer; p['od'] = p.is_officer | p.is_director; p.attrs['n0'] = n0; return p
def events(D):
    p = clean(D); d = D['dates']
    g = p.groupby(['j', 't_known', 'insider_cik']); a = g.agg(val=('val', 'sum'), sh=('shares', 'sum'), own=('own_after', 'max'), cxo=('cxo', 'max'), ceo=('ceo', 'max'), cfo=('cfo', 'max'), off=('is_officer', 'max'), dr=('is_director', 'max'), ten=('ten', 'max'), od=('od', 'max'), padj=('padj', 'mean'), lag=('lag', 'min'), et=('et', 'max'), filed=('filed', 'max'), acc=('acc', 'first')).reset_index().sort_values('t_known')
    a['inc'] = a.sh / np.maximum(a.own - a.sh, 1)
    s = a.sort_values(['j', 'insider_cik', 't_known']); s['prev'] = s.groupby(['j', 'insider_cik']).filed.shift(); a['ins_first'] = ~((a.filed - s.prev.reindex(a.index)).dt.days <= 365); a['pk'] = a.filed.dt.year * 12 + a.filed.dt.month
    h = a.groupby(['j', 'insider_cik']).pk.apply(set).to_dict(); a['routine'] = [(k - 12 in h[(x, y)]) and (k - 24 in h[(x, y)]) for k, x, y in zip(a.pk, a.j, a.insider_cik)]
    a.to_parquet(f'{W}/ins_day.parquet'); R = []
    for j, q in a.groupby('j'):
        T_, F, I, V, X, O = q.t_known.values, q.filed.values.astype('datetime64[D]').astype(int), q.insider_cik.values, q.val.values, q.cxo.values, q.od.values
        for t in np.unique(T_):
            m = T_ == t; f = F[m].max(); big = V >= 1e4; z = lambda n: (F > f - n) & (F <= f) & (T_ <= t); w10, w30 = z(10) & big & O, z(30) & big & O; y = q[m]; k = z(365) & ~m
            R.append((j, t, V[m].sum(), V[m & O].sum(), V[m].max(), m.sum(), len(set(I[w10])), len(set(I[w30])), V[w30].sum(), X[m].any(), y.ceo.any(), y.cfo.any(), y.off.any(), y.dr.any(), (y.ten & ~y.off & ~y.dr).all(), k.any(), y.ins_first.any(), y.routine.all(), np.average(y.padj, weights=y.val), y.lag.min(), y.et.max(), y.inc.max(), V[m & X].sum(), I[m][0], y.acc.iloc[0]))
    e = pd.DataFrame(R, columns='j t val val_od val_max n n10 n30 val30 cxo ceo cfo off dr ten firm_prev ins_first routine padj lag et inc val_cxo who acc'.split()); t, j = e.t.values, e.j.values; g = lambda k: D[k][t, j]; c = pd.DataFrame(D['c']).ffill(limit=5).values
    for k in 'adv mc raw_c elig atr'.split(): e[k] = g(k)
    for n in (1, 5, 20, 60, 120, 250): e[f'r{n}'] = np.where(t >= n, c[t, j] / c[np.maximum(t - n, 0), j] - 1, np.nan)
    hi, lo = pd.DataFrame(D['h']).rolling(250, min_periods=60).max().values, pd.DataFrame(D['l']).rolling(250, min_periods=60).min().values; e['dhi'] = c[t, j] / hi[t, j] - 1; e['dlo'] = c[t, j] / lo[t, j] - 1; e['pvb'] = c[t, j] / e.padj - 1; e['vadv'] = e.val / e.adv; e['vmc'] = e.val / e.mc; e['volx'] = g('dv') / np.maximum(g('adv'), 1)
    e['ticker'] = D['meta'].ticker.values[j]; e['date'] = D['dates'][t]; e['yr'] = e.date.dt.year; e = e.sort_values(['t', 'j']).reset_index(drop=True); e.to_parquet(f'{W}/ev.parquet'); return e
def fwd(D, e, j, h, po='o', px=None):
    """gross return buying at row e (open, or price px) and selling at the open of row e+h (next available open; a stock that stopped trading exits at its last close less the haircut); nan if past the panel end"""
    T = len(D['dates']); o, c, L, H = D['o'], D['c'], D['lastidx'], D['haircut']; r = np.full(len(e), np.nan)
    if '_no' not in D: D['_no'] = pd.DataFrame(np.array(D['o'])).bfill(limit=10).values; D['_fc'] = pd.DataFrame(np.array(D['c'])).ffill().values
    ok = e < T; p = np.where(ok, o[np.minimum(e, T - 1), j], np.nan) if px is None else px; x = e + h; dead = x > L[j]; i = (x < T) & ~dead; r[i] = D['_no'][x[i], j[i]] / p[i] - 1; i = dead & (L[j] < T); r[i] = D['_fc'][np.minimum(L[j[i]], T - 1), j[i]] * (1 - H[j[i]]) / p[i] - 1; return r
BK = [1e6, 3e6, 10e6, 20e6, 1e11]
def bench(D, h):
    """equal-weighted mean of the same forward return over all eligible stocks of the same liquidity bucket (signal row t, entry open t+1)"""
    k = ('_bench', h)
    if k in D: return D[k]
    T, N = D['c'].shape; b = np.full((T, 4), np.nan)
    for t in range(T - 1):
        j = np.where(D['elig'][t])[0]; r = fwd(D, np.full(len(j), t + 1), j, h); q = np.digitize(D['adv'][t, j], BK) - 1; r = np.clip(r, -1, 3)
        for z in range(4): s = r[(q == z) & np.isfinite(r)]; b[t, z] = s.mean() if len(s) else np.nan
    D[k] = b; return b
def tstat(x, day):
    m = pd.Series(np.asarray(x)).groupby(np.asarray(day)).agg(['sum', 'size']); n = m['size'].sum(); mu = m['sum'].sum() / n; return mu / (np.sqrt(((m['sum'] - mu * m['size']) ** 2).sum()) / n)
# ------------------------------------------------ portfolios
CSV = '/home/user/My-owns/halal_quant/results/deep/insider.csv'
def load_ev(D):
    e = pd.read_parquet(f'{W}/ev_f.parquet'); return e[(e.t >= D['dates'].searchsorted(pd.Timestamp('2014-12-31')) - 60)].reset_index(drop=True)
def sales(D, minval=5e4):
    i = K.insider(); s = i[(i.code == 'S') & (i.t_known > 0) & (i.val >= minval) & (i.val < 1e10) & (i.is_officer | i.is_director)]; return {j: np.unique(g.t_known.values) for j, g in s.groupby('j')}
def trades(D, e, h, K_, level='base', entry='open', xout='open', refresh=False, sale=None, score='vmc', cap=None, tz=0):
    """e = event rows (columns t, j, score). entry: open = open of t+1 | close1 = closing print of t+1 | p1000 = 10:00 of t+1 | same = 15:50 price of the filing day itself for filings accepted before 15:45 ET, otherwise the next open. Exit: open (or closing print) h sessions after entry; refresh: every new qualifying event restarts the clock; sale: dict of sale-filing rows -> exit at the next open"""
    T = len(D['dates']); m = K.cost_mats(D, level, 5e4 / K_); L = D['lastidx']; e = e.sort_values(['j', 't']); t, j = e.t.values, e.j.values; pi = np.zeros(len(e), int)
    en = t + 1; ph = np.zeros(len(e), int)
    if entry == 'same': s = (e['et'].values < 945) & (e['filed_ok'].values if 'filed_ok' in e else True); en = np.where(s, t, t + 1); ph = np.where(s, 1, 0)
    if entry == 'close1': ph[:] = 1
    ok = (en < T) & (en > 0); e, t, j, en, ph = e[ok], t[ok], j[ok], en[ok], ph[ok]; P = dict(open=D['o'], close1=D['c'], p1000=D['p1000']); pin = (P[entry][en, j] if entry != 'same' else np.where(ph == 1, D['p1550'][en, j], D['o'][en, j])).astype(float); cin = np.where(ph == 1, m['close'][en, j], m['open'][en, j]) if entry != 'p1000' else m['close'][en, j] + .5 * (m['open'][en, j] - m['close'][en, j])
    x = en + h
    if refresh:
        for q in range(len(x) - 2, -1, -1):
            if j[q + 1] == j[q] and en[q + 1] < x[q]: x[q] = x[q + 1]
    if sale is not None:
        for q in range(len(x)):
            s = sale.get(j[q])
            if s is not None: k = s[(s >= t[q] + 1) & (s + 1 < x[q]) & (s + 1 > en[q])]; x[q] = min(x[q], k[0] + 1) if len(k) else x[q]
    if '_no' not in D: fwd(D, np.array([1]), np.array([0]), 1)
    fo, fc, oo = D['_no'], D['_fc'], D['o']; px = np.full(len(x), np.nan); tx = x.copy(); po = np.zeros(len(x), int); co = np.zeros(len(x))
    for q in range(len(x)):
        a, b = j[q], x[q]
        if xout == 'open':
            while b < T and b <= L[a] and not np.isfinite(oo[b, a]): b += 1
        if b > L[a]: tx[q] = min(L[a] + 1, T - 1); px[q] = fc[min(L[a], T - 1), a] * (1 - D['haircut'][a]); co[q] = m['open'][tx[q], a]
        elif b >= T: tx[q] = T - 1; po[q] = 1; px[q] = fc[T - 1, a]; co[q] = m['close'][T - 1, a]
        elif xout == 'open': tx[q] = b; px[q] = oo[b, a]; co[q] = m['open'][b, a]
        else: tx[q] = b; po[q] = 1; px[q] = fc[b, a]; co[q] = m['close'][b, a]
    r = pd.DataFrame(dict(t_in=en, j=j, t_out=tx, px_in=pin, px_out=px, c_in=cin, c_out=co, score=e[score].values if isinstance(score, str) else score, ph_in=ph, ph_out=po, t_sig=t)); r = r[np.isfinite(r.px_in) & np.isfinite(r.px_out) & np.isfinite(r.score) & ((r.t_out > r.t_in) | ((r.t_out == r.t_in) & (r.ph_out >= r.ph_in)))]; return r.reset_index(drop=True)
LOG = []
def cell(D, name, e, h, K_, level='base', mult=1., log=True, w=None, start='2015-01-01', end='2020-12-31', **kw):
    tr = trades(D, e, h, K_, level, **kw)
    if w: tr['w'] = w
    z = K.port(D, tr, K=K_, mult=mult, start=start, end=end); s = z['s']
    if log: LOG.append(dict(name=name, hold=h, K=K_, level=level, mult=mult, **{k: v for k, v in kw.items() if k != 'sale'}, sale=kw.get('sale') is not None, **{k: v for k, v in s.items()}))
    return z
def flush():
    os.makedirs(os.path.dirname(CSV), exist_ok=True); n = pd.DataFrame(LOG); n = pd.concat([pd.read_csv(CSV), n]) if os.path.exists(CSV) else n; n.to_csv(CSV, index=False); LOG.clear(); return len(n)
# ------------------------------------------------ states: "insiders bought recently" + a price trigger today
def state(D, minval=1e5, n=60, who='od', nmin=1):
    """bool [day, stock]: known at the close of row t, purchases by >= nmin insiders worth >= minval in total were filed in the last n sessions; and their value-weighted price (split-adjusted)"""
    a = pd.read_parquet(f'{W}/ins_day.parquet'); a = a[a.od] if who == 'od' else a[a.cxo] if who == 'cxo' else a; T, N = D['c'].shape; V, P, C_ = (np.zeros((T, N), 'float32') for _ in range(3)); t, j = a.t_known.values, a.j.values
    np.add.at(V, (t, j), a.val.values); np.add.at(P, (t, j), a.val.values * a.padj.values); np.add.at(C_, (t, j), 1.)
    r = lambda x: pd.DataFrame(x).rolling(n, min_periods=1).sum().values
    v, p, k = r(V.astype(float)), r(P.astype(float)), r(C_.astype(float)); on = (v >= minval) & (k >= nmin); return on, np.where(on, p / np.maximum(v, 1), np.nan)
def triggers(D, sig, gap=10):
    """first trigger only: a signal within `gap` sessions of the previous one in the same stock is dropped"""
    s = sig & D['elig']; t, j = np.where(s); o = np.lexsort((t, j)); t, j = t[o], j[o]; keep = np.ones(len(t), bool); lt, lj = -99, -1
    for i in range(len(t)):
        if j[i] == lj and t[i] - lt < gap: keep[i] = False
        else: lt, lj = t[i], j[i]
    return pd.DataFrame(dict(t=t[keep], j=j[keep]))
# ------------------------------------------------ event study columns, walk-forward model, final rules
def study(D):
    e = pd.read_parquet(f'{W}/ev.parquet'); e = e[e.elig].reset_index(drop=True); t, j = e.t.values, e.j.values; T = len(D['dates']); n = np.minimum(t + 1, T - 1); o1 = np.where(t + 1 < T, D['o'][n, j], np.nan); c1 = np.where(t + 1 < T, D['c'][n, j], np.nan); e['bk'] = np.digitize(e.adv, BK) - 1
    e['ovn'] = o1 / D['c'][t, j] - 1; e['d0'] = c1 / o1 - 1; e['entry_ok'] = np.isfinite(o1); m = K.cost_mats(D, 'base', 1e4); e['ci'] = m['open'][n, j]
    for h in (1, 2, 3, 5, 10, 20, 40, 60): e[f'f{h}'] = fwd(D, t + 1, j, h); e[f'a{h}'] = e[f'f{h}'] - bench(D, h)[t, e.bk.values]
    e.to_parquet(f'{W}/ev_f.parquet'); return e
FE = 'Lmc Ladv Lval Lvmc Lvadv Linc Lraw_c n10 n30 cxo ceo cfo off dr ten firm_prev ins_first routine lag et r1 r5 r20 r60 r120 r250 dhi dlo pvb volx vol spy200 spy20 agg ci'.split()
def rf(D, h=20):
    """walk-forward random forest: for each year 2016..2020 it is trained only on events whose h-day outcome was complete before 1 January, target = h-day return minus the liquidity-bucket average; an event passes when its score beats the 80th percentile of the out-of-bag training scores"""
    from sklearn.ensemble import RandomForestRegressor
    e = pd.read_parquet(f'{W}/ev_f.parquet'); e = e[e.entry_ok].reset_index(drop=True); t = e.t.values; spy = D['SPY']; e['spy200'] = (spy / spy.rolling(200, min_periods=100).mean() - 1).values[t]; e['spy20'] = spy.pct_change(20, fill_method=None).values[t]; a = pd.read_parquet(f'{W}/ev.parquet'); a = a[a.val >= 5e4].groupby('t').size().reindex(range(len(D['dates'])), fill_value=0).rolling(10).sum(); e['agg'] = (a / a.rolling(250, min_periods=100).median()).values[t]; e['vol'] = pd.DataFrame(np.log(D['c'] / D['pc'])).rolling(20, min_periods=10).std().values[t, e.j.values]
    for k in ('mc', 'adv', 'val', 'vmc', 'vadv', 'inc', 'raw_c'): e['L' + k] = np.log(np.maximum(e[k], 1e-9))
    Z = e[FE].astype(float).copy(); y = e[f'a{h}'].clip(-.5, .5); e['p'] = np.nan; e['ok'] = False
    for yr in range(2016, 2021):
        t0 = D['dates'].searchsorted(pd.Timestamp(f'{yr}-01-01')); tr = (t + h + 1 < t0) & y.notna() & e[f'f{h}'].notna(); te = (e.yr == yr).values; med = Z[tr].median(); m = RandomForestRegressor(300, min_samples_leaf=25, max_features=.3, random_state=0, n_jobs=1, oob_score=True).fit(Z[tr].fillna(med), y[tr]); p = m.predict(Z[te].fillna(med)); e.loc[te, 'p'] = p; e.loc[te, 'ok'] = p >= np.quantile(m.oob_prediction_, .8)
    return e[e.ok]
def under(D, minval=2.5e4, n=60, th=.6):
    c = pd.DataFrame(np.array(D['c'])).ffill(limit=5).values; on, p = state(D, minval, n); u = triggers(D, on & (c < th * p)); u = u[u.t >= 280].copy(); u['sc'] = 10 + 1 - c[u.t, u.j] / p[u.t, u.j]; return u
def rule_a(D, mcmax=3e8, minval=5e4, th=.6, n=60, uval=2.5e4):
    e = load_ev(D); q = e[(e.mc < mcmax) & (e.val >= minval)][['t', 'j', 'vmc']].rename(columns={'vmc': 'sc'}); return pd.concat([under(D, uval, n, th)[['t', 'j', 'sc']], q]).drop_duplicates(['t', 'j'])
def rule_b(D, minval=2.5e5):
    """a filing accepted before 15:45 ET can be bought at 15:50 the same day, so its eligibility and rank use row t-1 only; the others use row t"""
    e = pd.read_parquet(f'{W}/ev.parquet'); e = e[(e.val >= minval) & (e.t >= 280)].copy(); r = np.where(e.et.values < 945, e.t.values - 1, e.t.values); e = e.assign(sc=e.val.values / D['mc'][r, e.j.values]); return e[D['elig'][r, e.j.values]]
def report(D, name, q, h, k, start='2015-01-01', **kw):
    f = lambda q_, level='base', mult=1.: K.port(D, trades(D, q_, h, k, level, score='sc', **kw), K=k, mult=mult, start=start); z = f(q); r = z['r']; t = z['tr']; r.name = 'r'; r.to_frame().to_parquet(f'{W}/r_{name}.parquet'); dn = lambda x: 100 * np.expm1(np.log1p(x).mean())
    b = r.copy(); b[r.nlargest(5).index] = 0; top = t.groupby('j').pnl.sum().nlargest(5); s = z['s']; x5 = f(q[~q.j.isin(top.index)])['s']['day_net']; print(f"{name}: base {s['day_net']:.3f} opt {f(q, 'opt')['s']['day_net']:.3f} x2 {f(q, 'base', 2.)['s']['day_net']:.3f} DD {s['DD']:.1f} trades {s['trades']} gross_bp {s['gross_bp']:.0f} net_bp {s['net_bp']:.0f} expo {s['expo']:.2f} sharpe {s['sharpe']:.2f} | ex best 5 days {dn(b):.3f} | ex best 5 stocks {x5:.3f} | ex 2020 {dn(r[r.index.year < 2020]):.3f} | years {({k_: float(v) for k_, v in s['by_year'].items()})}"); d = D['dates']
    print(t.assign(buy=d[t.t_in], sell=d[t.t_exit]).nlargest(8, 'pnl')[['ticker', 'buy', 'sell', 'px_in', 'px_out', 'gross', 'pnl']].to_string(index=False)); return z
if __name__ == '__main__':
    D = K.load(); m = sys.argv[1]
    if m == 'events': e = events(D); print(e.shape, e[e.elig].groupby('yr').agg(n=('j', 'size'), firms=('j', 'nunique'), v=('val', 'median')))
    if m == 'study': print(study(D).shape)
    if m in ('final', 'rf'): qr = rf(D).assign(sc=lambda x: x.p); report(D, 'rf_top20', qr, 20, 5, start='2016-01-01')
    if m == 'final': report(D, 'under40_micro', rule_a(D), 40, 3); report(D, 'big_buy', rule_b(D), 40, 3, entry='same', refresh=True)
    if m == 'neighbours':
        base = dict(mcmax=3e8, minval=5e4, th=.6, n=60, uval=2.5e4); S_ = [('base', {}, 40, 3)] + [(f'{k}={v}', {k: v}, 40, 3) for k, vs in dict(mcmax=[1.5e8, 2e8, 4e8, 5e8, 1e9], minval=[0, 2.5e4, 1e5], th=[.5, .55, .65, .7], n=[40, 90, 120], uval=[5e4, 1e5]).items() for v in vs] + [(f'h{h}', {}, h, 3) for h in (20, 30, 50, 60)] + [(f'K{k}', {}, 40, k) for k in (1, 2, 4, 5, 8)]
        for nm, kw, h, k in S_: s = cell(D, 'A ' + nm, rule_a(D, **{**base, **kw}), h, k, score='sc')['s']; print('A', nm, round(s['day_net'], 3), 'DD', round(s['DD']), 'n', s['trades'], 'expo', round(s['expo'], 2), 'ex2020', {y: float(v) for y, v in s['by_year'].items()})
        for v in (1e5, 2.5e5, 5e5):
            for h in (20, 30, 40, 50, 60):
                o = []
                for k in (2, 3, 5): s = cell(D, f'B fixed v{v:.0f}', rule_b(D, v), h, k, score='sc', entry='same', refresh=True)['s']; o.append(f"K{k} {s['day_net']:.3f}")
                print('B', v, h, ' '.join(o))
        for h in (10, 20, 40):
            q = rf(D, h).assign(sc=lambda x: x.p); o = []
            for k in (2, 3, 5, 8): s = cell(D, f'RF open-entry h{h}', q, h, k, score='sc', start='2016-01-01')['s']; o.append(f"K{k} {s['day_net']:.3f}")
            print('RF', h, ' '.join(o))
        print('logged cells', flush())
    if m == 'null':
        g = np.random.default_rng(7); el, mc = D['elig'], D['mc']; c = pd.DataFrame(np.array(D['c'])).ffill(limit=5).values; dep = c / pd.DataFrame(c).rolling(60, min_periods=40).mean().values; on, _ = state(D, 2.5e4, 60); u = under(D); e = load_ev(D); q = e[(e.mc < 3e8) & (e.val >= 5e4)][['t', 'j', 'vmc']].rename(columns={'vmc': 'sc'}); pu = {t: np.where(el[t] & ~on[t] & (dep[t] < .65))[0] for t in u.t.unique()}; pm = {t: np.where(el[t] & ~on[t] & (mc[t] < 3e8))[0] for t in q.t.unique()}
        for t in pu:
            if len(pu[t]) < 3: k = np.where(el[t] & ~on[t] & np.isfinite(dep[t]))[0]; pu[t] = k[np.argsort(dep[t, k])[:3]]
        R = []
        for i in range(200): x = pd.concat([u.assign(j=[g.choice(pu[t]) for t in u.t])[['t', 'j', 'sc']], q.assign(j=[g.choice(pm[t]) if len(pm[t]) else j for t, j in zip(q.t, q.j)])]).drop_duplicates(['t', 'j']); R.append(cell(D, 'null', x, 40, 3, log=False, score='sc')['s']['day_net'])
        R = np.array(R); print('placebo for rule A (same days, same depth / size, no insider buying): mean', R.mean().round(3), 'sd', R.std().round(3), 'p90 p95 p99 max', np.quantile(R, [.9, .95, .99, 1]).round(3), 'share >= 0.145:', (R >= .145).mean())
    if m == 'jitter':                                                    # how much is luck of the path: drop 25% of the events at random, 200 times; other start dates; larger participation; monthly block bootstrap
        g = np.random.default_rng(3); z8 = rf(D).assign(sc=lambda x: x.p)
        for nm, q, h, k, st, kw in (('A', rule_a(D), 40, 3, '2015-01-01', {}), ('B', rule_b(D), 40, 3, '2015-01-01', dict(entry='same', refresh=True)), ('RF', z8, 20, 5, '2016-01-01', {})):
            R = np.array([cell(D, 'j', q[g.random(len(q)) > .25], h, k, log=False, score='sc', start=st, **kw)['s']['day_net'] for _ in range(200)]); tr = trades(D, q, h, k, score='sc', **kw); r = K.port(D, tr, K=k, start=st)['r']; b = [x.values for _, x in r.groupby([r.index.year, r.index.month])]; B = [100 * np.expm1(np.log1p(np.concatenate([b[i] for i in g.integers(0, len(b), len(b))])).mean()) for _ in range(2000)]
            print(nm, '25% dropout: median', np.median(R).round(3), 'p5 p95', np.quantile(R, [.05, .95]).round(3), '| monthly bootstrap p5 p50 p95', np.quantile(B, [.05, .5, .95]).round(3), '| start', {s: round(float(K.port(D, tr, K=k, start=s)['s']['day_net']), 3) for s in ('2015-04-01', '2015-07-01', '2016-01-01', '2017-01-01', '2018-01-01', '2019-01-01')}, '| part 3%', round(K.port(D, tr, K=k, start=st, part=.03)['s']['day_net'], 3), '| exposure-adjusted (per invested day)', round(100 * r.mean() / K.port(D, tr, K=k, start=st)['s']['expo'], 3))
    if m == 'extra':                                                     # sizing variants of rule A (higher use of capital) and a print check of its biggest trades
        for mc in (3e8, 5e8):
            for k, w in ((2, .5), (2, .75), (3, .5), (3, .67), (4, .5), (1, 1.)): s = cell(D, f'A mcmax={mc:.0f} w={w}', rule_a(D, mcmax=mc), 40, k, score='sc', w=w)['s']; print('A', mc, 'K', k, 'w', w, round(s['day_net'], 3), 'DD', round(s['DD']), 'expo', round(s['expo'], 2), 'n', s['trades'], {y: float(v) for y, v in s['by_year'].items()})
        print('logged cells', flush()); t = cell(D, 'x', rule_a(D), 40, 3, score='sc', log=False)['tr']; d = D['dates']; nm = D['meta'].name.values; top = t.nlargest(12, 'pnl')
        for q in top.itertuples(): i, j = int(q.t_in), int(q.j); print(nm[j], q.ticker, d[i].date(), 'raw closes', np.round(D['raw_c'][i - 2:i + 3, j], 2), 'open', round(D['o'][i, j], 2), '09:35', round(D['p0935'][i, j], 2), 'day range', round(D['l'][i, j], 2), round(D['h'][i, j], 2), '$M traded', round(D['dv'][i, j] / 1e6, 1), 'mc $M', round(D['mc'][i - 1, j] / 1e6), 'exit', d[int(q.t_exit)].date(), round(q.px_out, 2), 'range', round(D['l'][int(q.t_exit), j], 2), round(D['h'][int(q.t_exit), j], 2), f'net {q.net:.2f}')
        a = pd.read_parquet(f'{W}/ins_day.parquet'); i0 = K.insider().drop_duplicates('acc').set_index('acc')
        for q in top.itertuples(): x = a[(a.j == q.j) & (a.t_known <= q.t_sig) & (a.t_known > q.t_sig - 60)]; print(q.ticker, [(i0.insider_name[y.acc], str(y.filed.date()), round(y.val), round(y.padj, 2)) for y in x.nlargest(3, 'val').itertuples()])
        print(t.groupby(t.score > 5).agg(n=('net', 'size'), gross=('gross', 'mean'), med=('gross', 'median'), pnl=('pnl', 'sum')).rename({True: 'under-40% leg', False: 'micro-cap leg'}))
