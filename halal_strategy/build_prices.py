"""Point-in-time price panel. One column per *entity* (ticker renames are followed).
Outputs: panel.pkl dict(open, close: total-return adjusted; px: split-adjusted close; vol: $ volume; member: bool; meta)."""
import json, glob, os
import duckdb, numpy as np, pandas as pd
from common import DATA
from fetch_yahoo import intervals, rename_map
END = pd.Timestamp("2026-12-18")

def load_yahoo(sym):
    f = DATA / "yahoo" / f"{sym}.json"
    if not f.exists(): return None
    r = json.load(open(f))["chart"]["result"][0]
    if not r.get("timestamp"): return None
    q = r["indicators"]["quote"][0]; ix = pd.to_datetime(r["timestamp"], unit="s").tz_localize("UTC").tz_convert("America/New_York").normalize().tz_localize(None)
    d = pd.DataFrame(dict(o=q["open"], h=q["high"], l=q["low"], c=q["close"], v=q["volume"], a=r["indicators"]["adjclose"][0]["adjclose"]), index=ix).dropna(subset=["o", "c", "a"])
    d = d[~d.index.duplicated()]; d["sf"] = 1.0
    for s in (r.get("events") or {}).get("splits", {}).values():     # sf = product of later splits -> unadjusted = c*sf
        t = pd.Timestamp(s["date"], unit="s").normalize(); d.loc[d.index < t, "sf"] *= s["numerator"] / s["denominator"]
    return d
_c = duckdb.connect()
def load_dolt(sym):
    d = _c.execute("select date,o,h,l,c,v from '%s' where sym=? and date>='2015-06-01' order by date" % (DATA / "dolt/ohlcv.parquet"), [sym]).df().set_index("date")
    return d[~d.index.duplicated()]
M = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(DATA / "minute/*.parquet")))])
M["date"] = pd.to_datetime(M.date)
def load_minute(sym): return M[M.sym == sym].set_index("date").sort_index()[list("ohlcv")]

REAL_SPLITS = {("TECH", "2022-11-30"): 4, ("EVHC", "2016-12-02"): 1 / 3}   # verified corporate actions on vendor-only names
SPINOFFS = {("CTXS", "2017-02-01")}                                          # GoTo/LogMeIn distribution: neutralise the opening gap
def raw_series(sym, lo, hi):
    """Unadjusted vendor bars (DoltHub first, gaps filled from minute data) with verified splits applied. Dividends are NOT available."""
    d, m = load_dolt(sym), load_minute(sym); d = d[(d.index >= lo) & (d.index < hi)]; m = m[(m.index >= lo) & (m.index < hi)]
    x = pd.concat([d, m[~m.index.isin(d.index)]]).sort_index(); x = x[(x.c > 0) & (x.o > 0)].copy(); x["sf"] = 1.0
    r = x.o / x.c.shift()
    for (s, t), k in REAL_SPLITS.items():
        if s == sym: x.loc[x.index < t, "sf"] *= k
    for k in "ohlc": x[k] = x[k] / x.sf
    x["a"] = x.c
    for s, t in SPINOFFS:
        if s == sym and pd.Timestamp(t) in x.index: x.loc[x.index < t, "a"] *= r[pd.Timestamp(t)]
    flags = [(str(t.date()), round(v, 3)) for t, v in r.items() if abs(np.log(v)) > .3]
    return x, flags

def chain(iv, rm, i):
    t, e, seen = iv.ticker[i], iv.end_date[i], [iv.ticker[i]]
    while (t, e) in rm:
        t = rm[(t, e)]; seen.append(t); r = iv[(iv.ticker == t) & (iv.start_date == e)]
        if r.empty: break
        e = r.end_date.iloc[0]
    return seen

if __name__ == "__main__":
    iv, rm = intervals(), rename_map(); cache = {}; rows = []; ser = {}; FL = {}
    FORCE_RAW = {("DD", "2017-09-01")}                # old E.I. du Pont: Yahoo's DD history is Dow Chemical's
    for i in range(len(iv)):
        t, s, e = iv.ticker[i], iv.start_date[i], iv.end_date[i]; e2 = e if pd.notna(e) else END; ch = chain(iv, rm, i)
        lo, hi = max(s - pd.Timedelta(days=420), pd.Timestamp("2015-06-01")), e2 + pd.Timedelta(days=400)
        if t == "IR" and s < pd.Timestamp("2020-03-02"):   # Ingersoll-Rand plc became TT; Gardner Denver took the IR symbol
            rows.append((t, s, pd.Timestamp("2020-03-02"), "TT", "Y:TT", None)); rows.append((t, pd.Timestamp("2020-03-02"), pd.NaT, "IR", "Y:IR", None)); continue
        src = None
        for y in dict.fromkeys(reversed(ch)):
            if (t, str(e)[:10]) in FORCE_RAW: break
            if y not in cache: cache[y] = load_yahoo(y)
            d = cache[y]
            if d is not None and d.index[0] <= max(s, pd.Timestamp("2016-01-04")) + pd.Timedelta(days=5) and d.index[-1] >= e2 - pd.Timedelta(days=7): src = y; break
        if src: rows.append((t, s, e, src, f"Y:{src}", None))
        else:
            ent, parts, a0, pre = None, [], lo, iv.ticker[i]
            # walk back to the first ticker of the chain so a rename keeps its history
            head, hs = t, s
            while True:
                p = [k for k, n in rm.items() if n == head and k[1] == hs]
                if not p: break
                head = p[0][0]; r0 = iv[(iv.ticker == head) & (iv.end_date == hs)]; hs = r0.start_date.iloc[0] if len(r0) else pd.Timestamp("2015-06-01")
                pre = head
            full = [pre]; q = iv[(iv.ticker == pre) & (iv.start_date == hs)].end_date
            cuts = [lo if pre == t else max(hs - pd.Timedelta(days=420), pd.Timestamp("2015-06-01"))]; ee = q.iloc[0] if len(q) else s
            while (full[-1], ee) in rm:
                n = rm[(full[-1], ee)]; full.append(n); cuts.append(ee); r1 = iv[(iv.ticker == n) & (iv.start_date == ee)]
                if r1.empty: break
                ee = r1.end_date.iloc[0]
            last = ee if pd.notna(ee) else END; ent = f"{full[-1]}~{str(last)[:7]}"
            if ent not in ser:
                for k, c0, c1 in zip(full, cuts, cuts[1:] + [last + pd.Timedelta(days=30)]): parts.append(raw_series(k, c0, c1))
                x = pd.concat([p[0] for p in parts]).sort_index(); ser[ent] = x[~x.index.duplicated(keep="last")]; FL[ent] = sum([p[1] for p in parts], [])
            rows.append((t, s, e, ent, "R", FL[ent]))
    T = pd.DataFrame(rows, columns="ticker start end entity src splits".split())
    # second pass: identity check of every Yahoo series against independent unadjusted closes
    chk = []
    for i, r in T[T.src.str.startswith("Y")].iterrows():
        d = load_yahoo(r.entity); w = load_dolt(r.ticker); a, b = r.start, r.end if pd.notna(r.end) else END
        j = d.join(w.c.rename("w"), how="inner"); j = j[(j.index >= a) & (j.index < b)]
        if len(j) < 20: chk.append((r.ticker, r.entity, len(j), np.nan, np.nan)); continue
        q = j.c * j.sf / j.w; chk.append((r.ticker, r.entity, len(j), q.median(), (abs(q - 1) > .02).mean()))
    C = pd.DataFrame(chk, columns="ticker entity n medratio frac_bad".split()); C.to_csv(DATA / "identity_check.csv", index=False)
    print("Yahoo series:", len(C), "| no overlap:", C.medratio.isna().sum(), "| median ratio off:", (abs(C.medratio - 1) > .02).sum())
    print(C[(abs(C.medratio - 1) > .02) | (C.frac_bad > .05)].to_string())
    R = T[T.src == "R"].drop_duplicates("entity"); print("vendor-only entities:", len(R)); print({r.entity: r.splits for r in R.itertuples() if r.splits})
    gaps = {k: int((x.index.to_series().diff().dt.days > 6).sum()) for k, x in ser.items()}; print("series with holes >6d:", {k: v for k, v in gaps.items() if v})
    # ---- assemble the panel on the SPY calendar
    spy = load_yahoo("SPY"); cal = spy.index[(spy.index >= "2015-06-01") & (spy.index <= END)]
    O, C_, P, V, A = {}, {}, {}, {}, {}
    for e in T.entity.unique():
        x = ser[e] if e in ser else load_yahoo(e); x = x.reindex(cal); f = x.a / x.c
        O[e], C_[e], P[e], V[e] = x.o * f, x.a, x.c, x.c * x.v
    M_ = pd.DataFrame(False, index=cal, columns=list(O))
    for r in T.itertuples(): M_.loc[(cal >= r.start) & (cal < (r.end if pd.notna(r.end) else END + pd.Timedelta(days=1))), r.entity] = True
    pd.to_pickle(dict(open=pd.DataFrame(O), close=pd.DataFrame(C_), px=pd.DataFrame(P), dvol=pd.DataFrame(V), member=M_, T=T), DATA / "panel.pkl")
    pd.DataFrame({s: load_yahoo(s).a.reindex(cal) for s in ("SPY", "SPSK", "SPUS", "HLAL")}).to_pickle(DATA / "bench_close.pkl")
    pd.DataFrame({s: (load_yahoo(s).o * load_yahoo(s).a / load_yahoo(s).c).reindex(cal) for s in ("SPY", "SPSK", "SPUS", "HLAL")}).to_pickle(DATA / "bench_open.pkl")
    pc = pd.DataFrame(C_); cov = (M_ & pc.notna()).sum(1) / M_.sum(1)
    print("members per day:", M_.sum(1)["2017":].describe()[["min", "mean", "max"]].round(0).to_dict()); print("price coverage by year:", cov.groupby(cov.index.year).agg(["min", "mean"]).round(4).to_dict("index"))
    miss = (M_ & pc.isna())["2017":].sum(); print("missing member-days:", miss[miss > 5].sort_values(ascending=False).to_dict())
