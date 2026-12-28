"""Build the wide panels. usage: build_panel.py            design panel, data/saudi/panel_design.npz (2009-01 to 2020-12-31)
                                 HUNT_UNLOCK=1 build_panel.py sealed   -> data/saudi/_sealed/panel_full.npz (2009 to the end); prints counts only
Price unit of the design panel: as traded on the last design day, adjusted only for capital events dated inside the design period."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clean import *
from rawfactor import tick1
from numba import njit
T3 = np.datetime64('2025-06-29')

@njit(cache=True)
def tick(p, era):
    if era == 2:
        if p < 24.9999: return 0.01
        if p < 49.9999: return 0.02
        if p < 99.9999: return 0.05
        if p < 249.999: return 0.10
        if p < 499.999: return 0.20
        return 0.50
    return tick1(p, era == 1)

@njit(cache=True)
def limits(ref, lim, era):
    """highest and lowest price allowed: the band around the reference, moved inwards to the tick grid"""
    n = len(ref); up = np.full(n, np.nan); dn = np.full(n, np.nan); tk = np.full(n, np.nan)
    for i in range(n):
        if not ref[i] > 0: continue
        tk[i] = tick(ref[i], era[i])
        if not np.isfinite(lim[i]): continue
        u = ref[i] * (1 + lim[i]); t = tick(u, era[i]); up[i] = np.floor(u / t + 1e-6) * t
        d = ref[i] * (1 - lim[i]); t = tick(d, era[i]); dn[i] = np.ceil(d / t - 1e-6) * t
    return up, dn, tk

def dividends(c, a, K, sealed):
    """cash dividend per share on the ex-date, in the unit of the adjusted prices. Source Yahoo (ex-dates tested: right in all years)"""
    p = f'{ROOT}/raw_yahoo/{c}.ev.json'
    if not os.path.exists(p): return []
    ev = json.load(open(p)); sp = [e for e in json.load(open(f'{ROOT}/_sealed/raw_yahoo/{c}.ev.json'))]
    dv = [e for e in ev if e['kind'] == 'div'] + ([e for e in sp if e['kind'] == 'div'] if sealed else []); sp = [e for e in ev + sp if e['kind'] == 'split']
    y = yahoo_raw(c, sealed); out = []; R = []
    for e in dv:
        d = pd.to_datetime(e['t'] + 10800, unit='s').normalize(); i = int(np.searchsorted(a.date.values, np.datetime64(d)))
        if i == 0 or i >= len(a): continue
        f = float(np.prod([s['num'] / s['den'] for s in sp if s['t'] > e['t']])); rr = 1.
        if y is not None:
            q = a.iloc[max(0, i - 10):i + 10][['date', 'close']].assign(K=K[max(0, i - 10):i + 10]).merge(y[['date', 'close']], on='date'); rr = float((q.close_x * q.K / q.close_y).median()) if len(q) else 1.
        R.append((i, e['amount'], f, rr))
    if not R: return []
    rnd = lambda x: np.abs(x / .05 - np.round(x / .05)) * .05 < .0012
    am = np.array([r[1] for r in R]); f = np.array([r[2] for r in R]); rr = np.array([r[3] for r in R]); r1 = am * f; r2 = r1 * rr
    raw = np.where(rnd(r1) | (np.abs(rr - 1) < .02), r1, r2); off = ~(rnd(r1) | rnd(r2)) & (np.abs(rr - 1) > .02)
    if off.sum() >= 3 and np.ptp(f[off]) < 1e-6:           # one common factor that makes these amounts round
        g = np.exp(np.arange(np.log(min(f[off].min(), (f * rr)[off].min()) * .5), np.log(max(f[off].max(), (f * rr)[off].max()) * 2), 2e-4))
        sc = np.array([rnd(am[off] * x).mean() for x in g]) - .05 * np.abs(np.log(g / np.median((f * rr)[off]))); j = int(np.argmax(sc))
        if sc[j] > .85: raw[off] = am[off] * g[j]
    for (i, *_), x in zip(R, raw):
        pc = a.close.values[i - 1]; yl = x / (pc * K[i - 1])
        if 0 < yl < .35: out.append((i, yl * pc))
    return out

def main(sealed=False):
    T = pd.read_pickle(ROOT + '/tadawul_official.pkl'); U = pd.read_csv(ROOT + '/universe.csv'); KK = pd.read_pickle(ROOT + '/rawK.pkl').set_index(['code', 'date']); log = []; B = {}
    for c in U.code:
        src = 'argaam'
        if os.path.exists(f'{ROOT}/raw_argaam/{c}.csv.gz'): a = clean_code(c, T, log, sealed)
        else: a = pd.DataFrame()
        if sealed and not len(a):                         # listed after 2020: Yahoo is the only source
            p = f'{ROOT}/_sealed/raw_yahoo/{c}.csv.gz'
            if not os.path.exists(p): continue
            a = pd.read_csv(p, parse_dates=['date']); a = a[(a.volume > 0) & (a.close > 0) & (a.open > 0)].drop(columns='adjclose').drop_duplicates('date').reset_index(drop=True)
            a['value'] = a.close * a.volume; a['synth'] = False; src = 'yahoo'
            if not len(a): continue
        if not len(a): continue
        a.attrs['src'] = src; B[c] = a
    days = pd.DatetimeIndex(sorted(set().union(*[set(a.date) for a in B.values()])))
    cnt = pd.Series(0, index=days)
    for a in B.values(): cnt[a.date] += 1
    days = days[cnt.values >= max(20, 0)]                     # a session has many shares trading
    codes = np.array(sorted(B)); nT, nC = len(days), len(codes); pos = {d: i for i, d in enumerate(days)}
    F = {k: np.full((nT, nC), np.nan) for k in ['open', 'high', 'low', 'close', 'vwap', 'value', 'raw', 'ref', 'up', 'dn', 'tick']}
    F['div'] = np.zeros((nT, nC)); traded = np.zeros((nT, nC), bool); synth = np.zeros((nT, nC), bool); age = np.full((nT, nC), -1); main_ = np.zeros((nT, nC), bool)
    info = []; brk = []
    for j, c in enumerate(codes):
        a = B[c]; a = a[a.date.isin(days)].reset_index(drop=True); ix = np.array([pos[d] for d in a.date])
        K = KK.loc[c].K.reindex(a.date).bfill().ffill().values if c in KK.index.get_level_values(0) else np.ones(len(a)); K = np.where(np.isfinite(K), K, 1.)
        if sealed:                                        # as-traded level after 2020: from Yahoo's split list where it exists, only used for tick sizes and limits
            s = a.date.values >= np.datetime64(CUT)
            if 'kfix' in a: K = K * np.where(s, 1., a.kfix.values)
            if s.any():
                yr = yahoo_raw(c, True); k1 = np.full(len(a), np.nan)
                if yr is not None: k1 = pd.Series(yr.set_index('date').close.reindex(a.date).values / a.close.values).rolling(15, min_periods=1, center=True).median().ffill().bfill().values
                K = np.where(s, np.where(np.isfinite(k1), k1, 1.), K)
            K_end = 1.
        else: K_end = K[-1]
        era = np.where(a.date.values >= T3, 2, np.where(a.date >= T1, 1, 0)); rf = f'{ROOT}/raw_argaam/{c}.csv.gz'
        first = pd.read_csv(rf, usecols=['date', 'volume'], parse_dates=['date']).query('volume > 0').date.min() if os.path.exists(rf) else a.date.iloc[0]
        if first is pd.NaT or first != first: first = a.date.iloc[0]
        new = first > days[0] + pd.Timedelta(days=10)
        lim = limits_for(c, a.date, 0 if new else 99); pc = a.close.shift().values; ref = pc * K
        up, dn, tk = limits(ref, lim, era)
        P = {k: a[k].values * K_end for k in ['open', 'high', 'low', 'close']}
        vw = np.clip(a.value.values / a.volume.values * K_end, P['low'], P['high'])
        for k in P: F[k][ix, j] = P[k]
        F['vwap'][ix, j] = vw; F['value'][ix, j] = a.value.values; F['raw'][ix, j] = a.close.values * K; q = K_end / K
        F['ref'][ix, j] = pc * K_end; F['up'][ix, j] = up * q; F['dn'][ix, j] = dn * q; F['tick'][ix, j] = tk * q
        traded[ix, j] = True; synth[ix, j] = a.synth.values
        for i, x in dividends(c, a, K, sealed): F['div'][ix[i], j] = x * K_end
        m0 = max(NOMU[c], first) if c in NOMU else first
        i0 = int(np.searchsorted(days.values, np.datetime64(m0))); main_[i0:, j] = True; pre = 0 if m0 >= days[0] else int(np.busday_count(m0.date(), days[0].date()) * .96)
        age[i0:, j] = np.arange(nT - i0) + pre
        if c in NOMU:                                       # the parallel-market period is left out altogether
            for k in F: F[k][:i0, j] = np.nan if k != 'div' else 0.
            traded[:i0, j] = False; synth[:i0, j] = False
        info.append((c, a.attrs.get('src', B[c].attrs['src']), str(a.date.iloc[0].date()), str(a.date.iloc[-1].date()), len(a)))
    keep = traded.any(0)
    out = {k: v[:, keep].astype(np.float64) for k, v in F.items()}; out.update(traded=traded[:, keep], synth=synth[:, keep], age=age[:, keep], main=main_[:, keep], dates=days.values.astype('datetime64[D]'), codes=codes[keep])
    p = ROOT + ('/_sealed/panel_full.npz' if sealed else '/panel_design.npz'); np.savez_compressed(p, **out)
    L = pd.DataFrame(log, columns=['code', 'date', 'what', 'x'])
    if sealed: L[L.date >= CUT].to_csv(ROOT + '/_sealed/repairs.csv', index=False); print('sealed repairs', L[L.date >= CUT].what.value_counts().to_dict())
    else: L.to_csv(ROOT + '/repairs.csv', index=False)
    print(p, 'sessions', nT, 'codes', int(keep.sum()), 'share-days', int(traded[:, keep].sum())); return out

if __name__ == '__main__': main(len(sys.argv) > 1 and sys.argv[1] == 'sealed')
