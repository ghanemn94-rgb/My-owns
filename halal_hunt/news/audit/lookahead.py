"""AUDIT: look-ahead tests on the designer's own candidates.py (design files only).
A  every bar from the first fill minute on is replaced by nonsense, event by event: the order table must not change.
B  every bar from a cut moment on is replaced by nonsense: everything decided or filled before the cut must be the same.
C  the event table is rebuilt from raw posts dated before a cut only: rows before the cut must be the same."""
import sys, pathlib; H = pathlib.Path(__file__).resolve().parent; sys.path[:0] = [str(H.parents[1]), str(H.parent)]
import numpy as np, pandas as pd
from news import lib as L, candidates as C
real = L._bars; ev = L.load_events().set_index("event_id"); CUT = {}
rng = np.random.default_rng(7)
def fake(path):
    d = real(path); i = pathlib.Path(path).stem; t = CUT.get(i, CUT.get("*"))
    if t is None: return d
    d = d.copy(); k = np.flatnonzero(d.index >= t)
    if len(k): f = np.exp(rng.normal(0, .5, len(k))); d.iloc[k, :4] = d.iloc[k, :4].to_numpy() * f[:, None]; d.iloc[k, 4:6] = d.iloc[k, 4:6].to_numpy() * rng.uniform(0, 20, len(k))[:, None]; d.iloc[k, 6] = d.iloc[k, 6].to_numpy() * f
    return d
base = {n: f() for n, f in C.CANDIDATES.items()}; run0 = {n: L.simulate(base[n]) for n in C.CANDIDATES}
L._bars = fake
CUT = {i: L.first_fill_minute(t) for i, t in ev.ts.items()}
print("A", {n: bool(f().equals(base[n])) for n, f in C.CANDIDATES.items()}, "orders", {n: len(b) for n, b in base.items()})
CUT = {i: L.first_fill_minute(t) - pd.Timedelta("1min") for i, t in ev.ts.items()}; print("  control: one minute earlier must change leg 2:", {n: bool(f().equals(base[n])) for n, f in C.CANDIDATES.items()})
bad = 0; n = 0
for T in [pd.Timestamp(x) for x in ("2018-06-01 04:00", "2019-04-28 20:00", "2019-09-24 05:00", "2020-10-15 13:00", "2021-03-09 05:02", "2021-06-04 04:00", "2021-11-23 02:03", "2021-12-08 22:50", "2022-05-31 22:10", "2022-06-01 02:00", "2023-11-30 05:20", "2024-04-11 09:00", "2024-12-05 03:30")]:
    CUT = {"*": T}
    for nm, f in C.CANDIDATES.items():
        o = f(); o = o[[L.first_fill_minute(t) <= T for t in o.ts]].reset_index(drop=True); b = base[nm]; b = b[[L.first_fill_minute(t) <= T for t in b.ts]].reset_index(drop=True); s = L.simulate(o); s0 = run0[nm]; a = s["trades"].set_index("event_id"); a0 = s0["trades"].set_index("event_id"); m = a0.index[(a0.entry + pd.Timedelta("5min") <= T)]; z = a0.index[a0.last_sale <= T]; z = [i for i in z if i in m]; dec = [i for i in m if a0.exit_decided[i] <= T]
        ok = [o.equals(b), np.allclose(a.spent[m].fillna(0), a0.spent[m].fillna(0)), np.allclose(a.pnl[z], a0.pnl[z]), (a.exit_decided[dec] == a0.exit_decided[dec]).all(), np.allclose(s["equity"][: T - pd.Timedelta("1D")], s0["equity"][: T - pd.Timedelta("1D")])]; n += 1; bad += not all(ok)
        if not all(ok): print("  B FAIL", T, nm, ok)
print("B cuts tested", n, "failed", bad); L._bars = real
# ---- C
import events as EV, parse_tg as TG, parse_binance as PB
cl0 = EV.cluster; EV.cluster = lambda X, days: cl0(X, days) if len(X) else X.iloc[:0].assign(followups=pd.Series(dtype=object))            # a kind without any post before the cut
allr, rows, fd = TG.all_rows(), PB.rows(), EV.first_days(); E0 = pd.read_pickle(L.ROOT / "events_all.pkl"); rc = pd.read_csv
for T in [pd.Timestamp(x) for x in ("2019-07-01", "2021-05-20", "2021-12-15", "2023-01-01", "2024-06-01")]:
    EV.TG.all_rows = lambda: allr[allr.ts < T].reset_index(drop=True); EV.PB.rows = lambda: rows[rows.ts < T].reset_index(drop=True); EV.first_days = lambda: {k: {q: t for q, t in v.items() if t < T} for k, v in fd.items() if any(t < T for t in v.values())}
    EV.pd.read_csv = lambda p, **k: (lambda d: d[d.first_trade < T] if "first_trade" in d else d)(rc(p, **k)); E, _ = EV.build(); EV.pd.read_csv = rc
    K = lambda X: X[(X.ts < T - pd.Timedelta("31D")) & X.halal].set_index("event_id"); a, b = K(E), K(E0); c = a.index.intersection(b.index); ch = [k for k in ("ts", "kind", "subkind", "is_first", "trade_start", "flags", "source") if not ((a.loc[c, k] == b.loc[c, k]) | (a.loc[c, k].isna() & b.loc[c, k].isna())).all()]
    print("C cut", T.date(), "rows before", len(b), "only full", len(b.index.difference(a.index)), "only cut", len(a.index.difference(b.index)), "columns that differ", {k: int((~((a.loc[c, k] == b.loc[c, k]) | (a.loc[c, k].isna() & b.loc[c, k].isna()))).sum()) for k in ch}, list(b.index.difference(a.index))[:6], list(a.index.difference(b.index))[:6])
    for k in ch: w = c[~((a.loc[c, k] == b.loc[c, k]) | (a.loc[c, k].isna() & b.loc[c, k].isna()))][:4]; print("     ", k, [(i, str(a.loc[i, k]), str(b.loc[i, k])) for i in w])
