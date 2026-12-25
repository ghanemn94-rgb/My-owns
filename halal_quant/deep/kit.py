"""Shared kit for the third search: halal US names down to $1M a day of dollar volume, plus events (insider purchases).
build:  python3 deep/kit.py build design        (locked: 'build oos' refuses to run before FROZEN_DEEP.json exists)
use:    import kit as K; D = K.load()           design panel 2013-10..2020-12, arrays [day, stock], split-adjusted, memory-mapped and read-only (shared between processes; copy before writing)
D keys: o h l c v dv raw_c pc pre_c pre_v post_c p0935 p1000 p1030 p1550 atr adv mc cost elig halal liq dates meta lastidx haircut SPY SPUS QQQ
        row t = everything known AFTER the close of day t (adv/mc/atr/elig include day t), except p0935..p1550, pre_c/pre_v (known at that clock time). elig = halal AND raw price >= $2 AND 20-day dollar volume >= $1M
        pre_c = last pre-market trade before 09:30, pre_v = pre-market shares, post_c = last after-hours trade
K.insider(): open-market insider purchases and sales (Form 4), one row per transaction, with row index t_known = first panel row whose CLOSE is on/after the filing date -> may trade from the open of t_known+1
simulators: K.port(D, trades, K=..)      any mix of open / intraday / closing fills, T+1 settled cash, unfilled orders reserve cash
            K.limit_run(D, score, ...)   = swing.run (resting limit orders, targets, stops) with small-cap costs
Costs (per side, fraction of price): half-spread by dollar volume (base 10 bp at >=$20M .. 35 bp at $1-2M; opt = half) + market impact 0.5*daily vol*sqrt(order/ADV) (opt 0.25) + commission. Limit fills pay commission only but need a trade-through of K pen."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE), HERE]
import json, pickle, numpy as np, pandas as pd, numba as nb, lib, intra as I, swing as W, engine
S = lib.ROOT; NOT_STOCKS = set('GUSH CWEB DWTI UWTI FTEC ANGL DRIP UCO SCO UNG BOIL KOLD UGAZ DGAZ USO TQQQ SQQQ QLD QID SSO SDS UPRO SPXU SPXL SPXS TNA TZA UVXY SVXY VXX VIXY TVIX XIV ERX ERY NUGT DUST JNUG JDST LABU LABD SOXL SOXS FAS FAZ TECL TECS YINN YANG TMF TMV GLD IAU SGOL GDX GDXJ SLV'.split())
KEYS = 'o h l c v dv raw_c pc pre_c pre_v post_c p0935 p1000 p1550 atr adv mc cost'.split(); BOOL = 'elig halal liq'.split()
MODE = os.environ.get('DEEP_MODE', 'design'); PANEL = f'{S}/panel_design' if MODE == 'design' else f'{S}/panel'; END = '2020-12-31' if MODE == 'design' else '2026-03-31'; SFX = '' if MODE == 'design' else '_oos'            # the locked run changes the period and nothing else
if MODE != 'design' and not os.path.exists(f'{os.path.dirname(HERE)}/FROZEN_DEEP.json'): raise SystemExit('locked: freeze FROZEN_DEEP.json first')
def path(mode): return f'{S}/small_{mode}'
def funds(D):
    """names still trading at the end of the panel whose ticker the exchange lists as an ETF (identity check only, no prices)"""
    if MODE == 'design': return np.zeros(len(D['meta']), bool)                 # a ticker of a company that vanished after 2020 may belong to an ETF today
    n = pd.read_csv(f'{S}/dl/sym/nt.txt', sep='|'); e = set(n[n.ETF == 'Y'].Symbol.astype(str)); return (D['meta'].ticker.isin(e).values) & (D['lastidx'] >= len(D['dates']) - 2)
def build(mode):
    if mode != 'design' and not os.path.exists(f'{os.path.dirname(HERE)}/FROZEN_DEEP.json'): raise SystemExit('locked: freeze FROZEN_DEEP.json first')
    P = path(mode); os.makedirs(P, exist_ok=True); D = lib.load(design=mode == 'design', min_adv=1e6, min_px=2.0); bad = D['meta'].ticker.isin(NOT_STOCKS).values | funds(D)
    for k in BOOL: a = np.array(D[k]); a[:, bad] = False; np.save(f'{P}/{k}.npy', a)
    for k in KEYS: np.save(f'{P}/{k}.npy', np.asarray(D[k], 'float64'))
    pickle.dump({k: v for k, v in D.items() if k in ('dates', 'meta', 'lastidx', 'haircut', 'SPY', 'SPUS', 'QQQ')}, open(f'{P}/small.pkl', 'wb')); print({k: getattr(v, 'shape', None) for k, v in D.items() if k in KEYS[:2] + BOOL}, 'excluded', D['meta'].ticker[bad].unique())
def load(mode=MODE):
    P = path(mode); D = {k: np.load(f'{P}/{k}.npy', mmap_mode='r') for k in KEYS + BOOL}; D.update(pickle.load(open(f'{P}/small.pkl', 'rb'))); return D
def insider(mode=MODE): return pd.read_parquet(f'{path(mode)}/insider.parquet')
# ------------------------------------------------ costs
def hs(px, adv, mc, level='base'):
    b = level == 'base'; adv = np.asarray(adv); h = np.asarray(I.half_spread(px, adv, mc, level)); s = np.select([adv >= 20e6, adv >= 10e6, adv >= 5e6, adv >= 3e6, adv >= 2e6], [0, 12, 15, 20, 27], 35) / 1e4 * (1 if b else .5); return np.maximum(h, s)
def cost_mats(D, level='base', notional=1e4):
    """returns dict of [day, stock] per-side cost fractions for that day's fills: open, close (closing print / 15:50 market), limit (commission only), stop, and pen = trade-through in adjusted $"""
    b = level == 'base'; q = '_cost', level, notional
    if q in D: return D[q]
    px, adv, mc = D['raw_c'], np.maximum(D['adv'], 1e5), D['mc']; h = hs(px, adv, mc, level); c = I.commission(px, notional, level); r = np.log(D['c'] / D['pc'])
    if '_vol' not in D: D['_vol'] = pd.DataFrame(r).rolling(20, min_periods=10).std().values
    im = (.5 if b else .25) * np.nan_to_num(D['_vol'], nan=.03) * np.sqrt(notional / adv); D[q] = dict(open=np.nan_to_num(h * (2 if b else 1.5) + im + c, nan=.01), close=np.nan_to_num(h * (1. if b else .7) + im + c, nan=.01), limit=np.nan_to_num(c, nan=.002), stop=np.nan_to_num(h * (3 if b else 1.5) + im + c, nan=.012), pen=np.nan_to_num(np.maximum(.01, (hs(px, adv, mc, 'base') if b else 0) * px) * D['c'] / px, nan=.01)); return D[q]
def limit_run(D, score, K=5, level='base', mult=1.0, **kw):
    m = cost_mats(D, level, 5e4 / K); D[('_cm', level, 5e4 / K)] = (m['open'], m['limit'], m['stop'], m['pen']); return W.run(D, score, K=K, level=level, mult=mult, **kw)
# ------------------------------------------------ general portfolio of dated trades
@nb.njit(cache=True)
def _port(C, adv, last, hc, ti, pi, j, to, po, xi, xo, ci, co, fill, w, first, K, t0, t1, cash0, part):
    T = C.shape[0]; eq = np.full(T, np.nan); ex = np.zeros(T); P = np.full(K, -1); sh = np.zeros(K); lp = np.zeros(K); cost = np.zeros(K); cash = cash0; e = cash0; held = np.zeros(C.shape[1], np.bool_); out = []; n = len(ti); i = np.searchsorted(ti, t0)
    for t in range(t0, t1):
        new = 0.; resv = 0.; rs = 0
        for ph in range(2):
            for k in range(K):                                               # scheduled exits of this phase (0 = open/intraday before the close, 1 = closing print)
                q = P[k]
                if q < 0 or to[q] != t or po[q] != ph: continue
                if ti[q] == t and pi[q] == ph and ph == 0 and False: continue
                g = sh[k] * xo[q] * (1 - co[q]); new += g; out.append((q, t, g - cost[k], g / cost[k] - 1)); P[k] = -1; held[j[q]] = False
            if ph == 1: resv = 0.; rs = 0                                    # unfilled day orders are cancelled before the closing trades
            while i < n and ti[i] == t and pi[i] == ph:
                q = i; i += 1
                if held[j[q]]: continue
                f = 0
                for k in range(K): f += P[k] < 0
                if f - rs <= 0: continue
                x = min(w[q] * e, (cash - resv) / (1 + ci[q]), part * adv[t - 1, j[q]])
                if x < .25 * w[q] * e: continue
                if not fill[q]: resv += x * (1 + ci[q]); rs += 1; continue
                for k in range(K):
                    if P[k] < 0: break
                P[k] = q; held[j[q]] = True; sh[k] = x / xi[q]; lp[k] = xi[q]; cost[k] = x * (1 + ci[q]); cash -= cost[k]
                if to[q] == t and po[q] == ph:                                # same-phase round trip (bought and sold intraday)
                    g = sh[k] * xo[q] * (1 - co[q]); new += g; out.append((q, t, g - cost[k], g / cost[k] - 1)); P[k] = -1; held[j[q]] = False
        v = 0.
        for k in range(K):
            q = P[k]
            if q < 0: continue
            if t > last[j[q]]: g = sh[k] * lp[k] * (1 - hc[j[q]]); new += g; out.append((q, t, g - cost[k], g / cost[k] - 1)); P[k] = -1; held[j[q]] = False; continue
            if not np.isnan(C[t, j[q]]): lp[k] = C[t, j[q]]
            v += sh[k] * lp[k]
        cash += new; e = cash + v; eq[t] = e; ex[t] = v / e
    return eq, ex, out
def port(D, tr, K=5, start='2015-01-01', end='2020-12-31', cash0=5e4, part=.01, mult=1.0):
    """tr: DataFrame with t_in, j, t_out, px_in, px_out (split-adjusted), c_in, c_out (cost fractions), score (higher first) and optionally ph_in / ph_out (0 = open or intraday, 1 = closing print / 15:50; default 0 / 0), fill (False = order rested and never filled: it still reserves cash and a slot that day), w (share of equity, default 1/K).
    A sale's money is spendable from the next session. No leverage: positions are cut to settled cash. At most `part` of 20-day dollar volume. An exit row must exist (t_out <= last panel row); use last_close(D, ...) helpers of your own."""
    d = D['dates']; t0 = max(1, d.searchsorted(pd.Timestamp(start))); t1 = d.searchsorted(pd.Timestamp(end), side='right'); x = tr.copy()
    for k, v in dict(ph_in=0, ph_out=0, fill=True, w=1. / K).items(): x[k] = x[k] if k in x else v
    x = x[(x.t_in >= t0) & (x.t_in < t1) & (~x.fill | (np.isfinite(x.px_in) & np.isfinite(x.px_out)))].copy(); assert ((x.t_out > x.t_in) | ((x.t_out == x.t_in) & (x.ph_out >= x.ph_in)) | ~x.fill).all(), 'exit before entry'; x = x.sort_values(['t_in', 'ph_in', 'score'], ascending=[True, True, False], kind='stable').reset_index(drop=True); g = lambda k, t: np.ascontiguousarray(x[k].values.astype(t))
    x['px_out'] = np.where(x.fill, x.px_out, 1.); x['px_in'] = np.where(x.fill, x.px_in, 1.)
    eq, ex, out = _port(D['c'], D['adv'], D['lastidx'].astype('int64'), D['haircut'], g('t_in', 'int64'), g('ph_in', 'int64'), g('j', 'int64'), g('t_out', 'int64'), g('ph_out', 'int64'), g('px_in', float), g('px_out', float), g('c_in', float) * mult, g('c_out', float) * mult, g('fill', bool), g('w', float), 0, K, t0, t1, cash0, part)
    q = pd.DataFrame(out, columns=['q', 't_exit', 'pnl', 'net']); q = q.join(x, on='q'); q['gross'] = q.px_out / q.px_in - 1; q['ticker'] = D['meta'].ticker.values[q.j.astype(int)] if len(q) else []; r = pd.Series(eq[t0:t1], d[t0:t1]).pct_change(); r.iloc[0] = eq[t0] / cash0 - 1
    return dict(r=r, tr=q, s=summ(r, q, ex[t0:t1].mean()))
def summ(r, q, expo=np.nan):
    e = (1 + r).cumprod(); g = np.log1p(r).mean(); h = lambda k: k.gross.mean() * 1e4 if len(k) else np.nan
    return dict(day_net=100 * np.expm1(g), CAGR=100 * np.expm1(252 * g), DD=100 * (e / np.maximum(e.cummax(), 1) - 1).min(), sharpe=r.mean() / r.std() * 252 ** .5 if r.std() > 0 else 0, trades=len(q), win=100 * (q.net > 0).mean() if len(q) else np.nan, gross_bp=h(q), net_bp=1e4 * q.net.mean() if len(q) else np.nan, expo=expo, by_year={int(y): round(100 * np.expm1(np.log1p(k).mean()), 3) for y, k in r.groupby(r.index.year)})
if __name__ == '__main__' and sys.argv[1] == 'build': build(sys.argv[2])
