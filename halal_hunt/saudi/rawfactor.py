"""Find the raw (as traded) price level from the adjusted series.

Argaam's history is adjusted for every later bonus issue, capital cut and rights issue.
As-traded opens, highs and lows sit on the exchange's tick grid, so for each stretch between two
capital events there is one multiplier K with raw = adjusted * K that puts all of them on the grid.
We walk backwards from the last design day. At each break we first try the ratio of the published
event text (bonus issue, capital cut), then search for a rights issue factor (no text for those).
"""
import numpy as np, pandas as pd, json, os, re, glob
from numba import njit
ROOT = '/home/user/My-owns/halal_hunt/data/saudi'
T1 = pd.Timestamp('2017-06-04')          # new tick table (Tadawul notice of 23 May 2017)

@njit(cache=True)
def tick1(p, new):
    if new:
        if p < 9.9999: return 0.01
        if p < 24.9999: return 0.02
        if p < 49.9999: return 0.05
        if p < 99.9999: return 0.10
        return 0.20
    if p < 25.0001: return 0.05
    if p < 50.0001: return 0.10
    return 0.25

def tick_of(p, new):
    p = np.asarray(p, float); n = np.broadcast_to(np.asarray(new), p.shape)
    return np.array([tick1(a, b) for a, b in zip(p.ravel(), n.ravel())]).reshape(p.shape)

@njit(cache=True)
def score(x, new, Ks, w, frac):
    """for each K: share of prices on the grid within the rounding error w*K, corrected for chance.
    Prices whose rounding error is too large against the tick (no power) are left out."""
    out = np.empty(len(Ks)); n = len(x)
    for i in range(len(Ks)):
        K = Ks[i]; ok = 0.0; ch = 0.0; m = 0
        for j in range(n):
            p = x[j] * K; t = tick1(p, new[j])
            tol = max(w * K + 1e-7, frac * t)
            if tol > .34 * t: continue
            r = p / t; d = abs(r - np.round(r)) * t
            ok += d <= tol; ch += 2 * tol / t; m += 1
        if m < 12: out[i] = np.nan; continue
        ok /= m; ch /= m
        out[i] = (ok - ch) / (1 - ch)
    return out

def refine(x, new, K0, w, half):
    K = K0; h = half
    for frac in (.15, .06, .03, .0):
        Ks = np.unique(np.concatenate([K * (1 + np.linspace(-h, h, 301)), [K]]))
        s = score(x, new, Ks, w, frac)
        if np.all(np.isnan(s)): return K0
        m = s >= np.nanmax(s) - 1e-9; K = float(np.median(Ks[m])); h = max(h / 4, 1e-6)
    return K

def offgrid(x3, new, K, w):
    """per day: True when at least two of open, high, low are off the grid (days without power: False)"""
    p = x3 * K; t = tick_of(p, np.repeat(new[:, None], 3, 1)); tol = np.maximum(w * K + 1e-6, .02 * t)
    r = p / t; bad = (np.abs(r - np.round(r)) * t > tol) & (tol < .34 * t)
    return bad.sum(1) >= 2

def off_after(x3, new, k, w, a, b):
    o = offgrid(x3[a:b], new[a:b], k, w)
    return o[-6:].sum() >= 4

def parse_event(t):
    """raw_before / raw_after implied by an event text: bonus > 1, capital cut < 1"""
    s = re.sub('<br/>', ' ', t or '').lower()
    s = re.sub(r'^date: \S+', '', s).strip()
    if 'writing off 14.45 mln shares (1 for every 2.38' in s: return 1 - 1 / 2.38, 'cut'
    m = re.search(r'(\d+(?:\.\d+)?)\s*[:/]\s*(\d+(?:\.\d+)?)\s*(?:free|bonus|share)', s) or \
        re.search(r'equivalent to\s*(\d+(?:\.\d+)?)\s*[:/]\s*(\d+(?:\.\d+)?)', s) or \
        re.search(r'through an? (\d+(?:\.\d+)?)\s*[:/]\s*(\d+(?:\.\d+)?)', s)
    pc = re.search(r'(\d+(?:\.\d+)?)\s*%', s)
    if any(k in s for k in ['reduc', 'cut', 'decreas', 'lower']) and pc: return 1 - float(pc.group(1)) / 100, 'cut'
    if m: return 1 + float(m.group(1)) / float(m.group(2)), 'bonus'
    if pc: return 1 + float(pc.group(1)) / 100, 'bonus'
    return np.nan, '?'

def load_marks(path):
    if not os.path.exists(path): return []
    out = []
    for x in json.load(open(path)):
        g, how = parse_event(x['text']); out.append((pd.to_datetime(x['t'], unit='s').normalize(), g, how))
    return sorted(out, key=lambda z: z[0])

def segments(d, K_end, marks, w, wide=(.25, 4.)):
    """d: traded days (date, open, high, low). marks: [(date, g, how)] inside the window.
    returns K per day, list of breaks"""
    x3 = d[['open', 'high', 'low']].values.astype(float); new = (d.date >= T1).values; dt = d.date.values; n = len(d)
    K = np.full(n, np.nan); br = []
    X = lambda a, b: (x3[a:b].ravel(), np.repeat(new[a:b], 3))
    m = max(0, n - 40)
    k = refine(*X(m, n), K_end, w, 1e-3); s = score(*X(m, n), np.array([k]), w, 0.)[0]
    br.append(dict(date=d.date.iloc[-1], g=k / K_end, K=k, score=s, kind='end'))
    end = n; todo = list(marks); w0 = w; verified = np.zeros(n, bool)
    for _ in range(60):
        if end <= 0: break
        w = w0 * (1 + .7 * sum(b['kind'] not in ('end',) for b in br))   # each adjustment adds its own rounding
        off = offgrid(x3[:end], new[:end], k, w)
        c = np.convolve(off.astype(int), np.ones(6, int))[5:]
        J = np.where(c >= 4)[0]
        cut = -1
        if len(J):
            cut = min(J.max() + 5, end - 1)
            while cut >= 0 and not off[cut]: cut -= 1
        # a published event that lies later than the break (or no break at all): test it on its own date
        ev = None
        if todo:
            e = todo[-1]; pos = int(np.searchsorted(dt, np.datetime64(e[0])))   # first session on or after the date
            if cut < 0 or pos >= cut - 90: ev = e      # the price adjustment can lag the vote by weeks (creditor period)
        if ev is None and cut < 0: K[:end] = k; break
        done = False
        if ev is not None and np.isfinite(ev[1]):
            pos = min(int(np.searchsorted(dt, np.datetime64(ev[0]))), end)
            lag = cut + 1 - pos if cut >= 0 else 0
            bd = cut + 1 if cut >= 0 and -12 <= lag <= 91 else pos
            bd = min(max(bd, 1), end)
            a = max(0, bd - 60); g0 = ev[1]
            k2 = refine(*X(a, bd), k * g0, w, 1.5e-3); s2 = score(*X(a, bd), np.array([k2]), w, 0.)[0]
            s1 = score(*X(a, bd), np.array([k]), w, 0.)[0]
            if np.isnan(s2) or s2 > .6 or (np.isnan(s1)):
                kind = ev[2] + ('' if s2 > .6 else ' (grid has no power)')
                # with no power on the grid keep the text ratio and take the break from the price jump
                K[bd:end] = k; br.append(dict(date=d.date.iloc[min(bd, n - 1)], g=k2 / k if s2 > .6 else g0, K=k2 if s2 > .6 else k * g0, score=s2, kind=kind, text=str(ev[0].date()), pos=bd))
                k = br[-1]['K']; end = bd; done = True; todo.pop()
            elif s1 > .6 and not (cut >= 0 and lag > 12):
                todo.pop()
                br.append(dict(date=ev[0], g=1., K=k, score=s1, kind=ev[2] + ' NOT in prices', text=str(ev[0].date()), pos=bd)); done = True
            elif cut < 0:
                todo.pop(); br.append(dict(date=ev[0], g=np.nan, K=k, score=s2, kind=ev[2] + ' unclear', text=str(ev[0].date()), pos=bd)); done = True
        elif ev is not None and cut < 0:
            todo.pop(); continue
        if done: continue
        bd = cut + 1; best = None
        # first: is it only drift of the fitted K (rounding), not a break?
        a = max(0, bd - 60)
        if bd - a >= 5:
            k2 = refine(*X(a, bd), k, w, 8e-4); s2 = score(*X(a, bd), np.array([k2]), w, 0.)[0]
            if s2 > .8 and abs(k2 / k - 1) > 1e-9 and not off_after(x3, new, k2, w, a, bd):
                K[bd:end] = k; k = k2; end = bd; continue
        # rights issue or an unlisted event: search
        for L in (60, 30, 15):
            a = max(0, bd - L)
            if bd - a < 6: continue
            g = np.exp(np.arange(np.log(wide[0]), np.log(wide[1]), 1.0e-4)); s_ = score(*X(a, bd), k * g, w, .1)
            if np.all(np.isnan(s_)): continue
            top = np.argsort(-np.nan_to_num(s_, nan=-9))[:30]
            for i in top:
                k2 = refine(*X(a, bd), k * g[i], w, 1.5e-4); s2 = score(*X(a, bd), np.array([k2]), w, 0.)[0]
                key = s2 - .05 * abs(np.log(k2 / k))
                if best is None or key > best[0]: best = (key, k2, s2, L)
            if best and best[2] > .9: break
        if best is None or not best[2] > .82:
            K[bd:end] = k                      # keep the old K for 40 more sessions, marked unverified, and go on
            br.append(dict(date=d.date.iloc[min(bd, n - 1)], g=np.nan, K=k, score=best[2] if best else np.nan, kind='unresolved', pos=bd))
            a = max(0, bd - 40); K[a:bd] = -k; end = a; continue
        K[bd:end] = k
        br.append(dict(date=d.date.iloc[min(bd, n - 1)], g=best[1] / k, K=best[1], score=best[2], kind='search', pos=bd))
        k = best[1]; end = bd
    # look-alikes: a price of 30 with tick 0.10 and one of 15 with tick 0.05 have the same grid. When a searched
    # break is exactly a ratio of two ticks and the stretch after it also fits with that ratio, it was no event.
    LOOK = (.2, .4, .5, 2., 2.5, 5.)
    i = 1
    while i < len(br):
        b = br[i]
        if b['kind'] == 'search' and any(abs(b['g'] / q - 1) < .006 for q in LOOK):
            j = i - 1
            while j > 0 and not ('pos' in br[j] and np.isfinite(br[j].get('g', np.nan)) and 'NOT' not in br[j]['kind']): j -= 1
            a, z = b['pos'], (br[j]['pos'] if j > 0 else n)
            if z > a:
                x_, n_ = X(a, z); kk = float(np.abs(K[a])); q = b['g']
                s2 = score(x_, n_, np.array([refine(x_, n_, kk * q, w, 5e-4)]), w, 0.)[0]
                if (np.isnan(s2) or s2 > .85) and j > 0:
                    K[a:z] *= q; br[j]['g'] *= q; br[j]['K'] *= q; br[j]['kind'] += '+'; br.pop(i); continue
        i += 1
    return K, br, todo       # negative K = unverified stretch
