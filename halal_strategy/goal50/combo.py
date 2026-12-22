import sys; from evaluate import *; from metrics import stats
def mix(navs, w, fees, months=6):
    cal = pd.date_range(max(n.index[0] for n in navs), min(n.index[-1] for n in navs)); r = np.column_stack([n.reindex(cal, method="ffill").pct_change().fillna(0).values for n in navs]); w = np.array(w); v = w.copy(); out = []; k = cal[0] + pd.DateOffset(months=months)
    for i, d in enumerate(cal):
        v = v * (1 + r[i])
        if d >= k: T = v.sum(); T -= (np.abs(v - w * T) * fees).sum(); v = w * T; k += pd.DateOffset(months=months)
        out.append(v.sum())
    return pd.Series(out, index=cal)
class Combo:
    def __init__(s, parts, w, fees): s.p, s.w, s.f, s.c = parts, w, np.array(fees), {}
    def build(s, start, end, coins="user", fee_mult=1., delay=0, draw=0): return mix([m.build(start, end, coins, fee_mult=fee_mult, delay=delay, draw=draw) for m in s.p], s.w, s.f * fee_mult)
if __name__ == "__main__":
    T, L, K = (load(G + "/tracks/" + k) for k in ("timing", "selection", "stocks"))
    P = dict(C1=([T, L], [.5, .5], [.0015, .0015]), C2=([T, L, K], [1/3] * 3, [.0015, .0015, .0003]), C3=([T, L, K], [.25, .25, .5], [.0015, .0015, .0003])); print("==", sys.argv[1]); report(Combo(*P[sys.argv[1]]), 20)
