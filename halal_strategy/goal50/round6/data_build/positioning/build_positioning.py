"""build_positioning.py - futures positioning as information for the spot coin panel (Binance public archive, USD-M perpetuals in USDT).
Stages (rerunnable; each skips work whose output exists):  python3 build_positioning.py list | get | metrics | extra | build | all
 list    S3 listing of the archive for every perpetual that maps to a panel ticker -> manifest.parquet
 get     funding / 1d klines / 1d premium index files, all raw rows kept          -> funding_raw.parquet klines_raw.parquet premium_raw.parquet
 metrics one 5-minute file per symbol and day, parsed in memory, daily values kept -> metrics_daily/<SYM>.parquet
 extra   repairs from finer files of the same archive: closing days, broken daily candles, premium holes, funding holes -> closing_days.csv candles_fix.parquet premium_fix.parquet funding_rebuilt.parquet
 build   mapping, checks, features                                                -> ../../sealed/positioning.parquet, positioning_mkt.parquet
"""
import sys, os, re, io, json, time, zipfile, threading, numpy as np, pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor, as_completed
R = os.path.dirname(os.path.abspath(__file__)); S = os.path.normpath(R + "/../../sealed"); LAST = pd.Timestamp("2026-11-30")
LIST = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"; GET = "https://data.binance.vision/"; UM = "data/futures/um/"
_l = threading.local()
def ses():
    if not hasattr(_l, "s"):
        _l.s = requests.Session(); _l.s.headers["User-Agent"] = "research-client/1.0"; a = requests.adapters.HTTPAdapter(pool_connections=2, pool_maxsize=2); _l.s.mount("https://", a)
    return _l.s
def get(url, params=None, tries=8):
    for k in range(tries):
        try:
            r = ses().get(url, params=params, timeout=60)
            if r.status_code == 200: return r
            if r.status_code == 404: return None
            time.sleep(float(r.headers.get("Retry-After", 0) or 0) + 2 ** k if r.status_code in (429, 418) else 1 + k)
        except requests.RequestException: time.sleep(1 + k)
    raise RuntimeError("failed " + url)
def ls(prefix):
    keys, pre, m = [], [], ""
    while True:
        t = get(LIST, dict(delimiter="/", prefix=prefix, marker=m)).text; keys += re.findall(r"<Key>(.*?)</Key>", t); pre += re.findall(r"<CommonPrefixes><Prefix>(.*?)</Prefix>", t)
        if "<IsTruncated>true" not in t: return keys, pre
        m = re.findall(r"<NextMarker>(.*?)</NextMarker>", t)[0]
def panel():
    z = np.load(S + "/coins.npz"); return dict(cal=pd.DatetimeIndex(z["cal"]), ent=z["ent"].astype(str), c=z["c"], qv=z["qv"])
# ---- mapping: futures symbol -> (panel ticker, coins per contract unit). Everything else is "same ticker, unit 1"; the life is chosen by date and every pair is checked against the spot price of the same day (build).
ALIAS = {"1000XECUSDT": ("XEC", 1000), "1000BTTCUSDT": ("BTTC", 1000), "DODOXUSDT": ("DODO", 1), "RAYSOLUSDT": ("RAY", 1), "LUNA2USDT": ("LUNA", 1)}
FAM = {"funding": "monthly/fundingRate/%s/", "klm": "monthly/klines/%s/1d/", "kld": "daily/klines/%s/1d/", "prm": "monthly/premiumIndexKlines/%s/1d/", "prd": "daily/premiumIndexKlines/%s/1d/", "metrics": "daily/metrics/%s/"}
def tick(sym):
    if sym in ALIAS: return ALIAS[sym]
    m = re.fullmatch(r"(.+?)USDT(?:_?SETTLED)*", sym); return (m.group(1), 1) if m else (None, 1)
def stage_list():
    f = R + "/manifest.parquet"
    if os.path.exists(f): return
    T = {e.split("#")[0] for e in panel()["ent"]}; syms = set()
    for p in FAM.values(): syms |= {x.split("/")[-2] for x in ls(UM + p.split("%s")[0])[1]}
    json.dump(sorted(syms), open(R + "/all_symbols.json", "w")); use = sorted(s for s in syms if tick(s)[0] in T); print(len(syms), "symbols in the archive,", len(use), "map to a panel ticker"); rows = []
    def one(s, k): return [(s, k, x, x.rsplit("/", 1)[1][:-4]) for x in ls(UM + FAM[k] % s)[0] if x.endswith(".zip")]
    with ThreadPoolExecutor(24) as ex:
        for r in ex.map(lambda a: one(*a), [(s, k) for s in use for k in FAM]): rows += r
    d = pd.DataFrame(rows, columns=["sym", "kind", "key", "name"]); d["per"] = d.name.str.extract(r"(\d{4}-\d{2}(?:-\d{2})?)$")[0]; print("odd names, not used:", d[d.per.isna()].key.tolist()[:40], d.per.isna().sum()); d = d[d.per.notna()]; d.drop(columns="name").to_parquet(f); print(d.groupby("kind").size())
def rows_of(key):
    """all data rows of a zipped csv as lists of strings, plus its header (None when the file has none)"""
    r = get(GET + key)
    if r is None: return None, []
    z = zipfile.ZipFile(io.BytesIO(r.content)); L = [x.split(",") for x in z.read(z.namelist()[0]).decode().replace("\r", "").split("\n") if x]
    return (L[0], L[1:]) if L and not L[0][0][:4].isdigit() else (None, L)
KC = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume", "count", "taker_buy_volume", "taker_buy_quote_volume"]; FC = ["calc_time", "funding_interval_hours", "last_funding_rate"]
def fetch(keys, cols, thr=48):
    """keys: [(sym, key)] -> frame with sym + cols, text turned into numbers, nothing dropped"""
    out, bad = [], []; t0 = time.time()
    def one(s, k):
        h, L = rows_of(k)
        if h is not None: j = [h.index(c) for c in cols]; L = [[x[i] for i in j] for x in L]
        return s, k, [x[:len(cols)] for x in L]
    with ThreadPoolExecutor(thr) as ex:
        for n, (s, k, L) in enumerate(ex.map(lambda a: one(*a), keys)):
            if not L: bad.append(k)
            out += [[s] + x for x in L]
            if n % 5000 == 0: print(n, len(keys), round(time.time() - t0), "s", flush=True)
    d = pd.DataFrame(out, columns=["sym"] + cols); print("empty or absent files:", bad[:20], len(bad))
    for c in cols: d[c] = pd.to_numeric(d[c], errors="coerce")
    return d
def stage_get():
    M = pd.read_parquet(R + "/manifest.parquet")
    for name, mk, dk, cols in [("funding", "funding", None, FC), ("klines", "klm", "kld", KC), ("premium", "prm", "prd", KC)]:
        f = R + f"/{name}_raw.parquet"
        if os.path.exists(f): continue
        m = M[(M.kind == mk) & (M.per <= "2026-11")]; d = fetch(list(zip(m.sym, m.key)), cols); tc = cols[0]
        if dk:                                                                       # days that the monthly files lack but a daily file holds
            have = set(zip(d.sym, pd.to_datetime(d[tc], unit="ms").dt.strftime("%Y-%m-%d"))); q = M[(M.kind == dk) & (M.per <= str(LAST.date()))]
            q = q[[(s, p) not in have for s, p in zip(q.sym, q.per)]]; print(name, "days only in daily files:", len(q)); d["src"] = "m"
            if len(q): e = fetch(list(zip(q.sym, q.key)), cols); e["src"] = "d"; d = pd.concat([d, e])
        d.sort_values(["sym", tc]).reset_index(drop=True).to_parquet(f); print(name, len(d), "rows", d.sym.nunique(), "symbols", flush=True)
MF = ["sum_open_interest", "sum_open_interest_value", "count_toptrader_long_short_ratio", "sum_toptrader_long_short_ratio", "count_long_short_ratio", "sum_taker_long_short_vol_ratio"]
MN = ["oi_coins", "oi_usd", "top_acc", "top_pos", "all_acc", "taker"]
def fnum(x):
    try: return float(x)
    except ValueError: return np.nan
def metric_day(day, key):
    """one file -> one row. Only rows stamped on that UTC day count, one per stamp; last = the latest stamp with a value, mean = all stamps of the day.
    swapped: in a few files of December 2023 the all-account column holds (true ratio + 1) and the taker column holds the TRUE all-account ratio; the taker ratio itself is lost.
    Proof: TRB and MATIC 2023-12-18 exist twice, once right and once like this (*-metrics-1993.zip): all other columns equal, all-account differs by exactly 1, odd taker column = right all-account column."""
    h, L = rows_of(key); o = dict(date=day, rows=0)
    if not L: return o
    h = h or ["create_time", "symbol"] + MF; q = {x[h.index("create_time")]: x for x in L if len(x) >= 8 and x[h.index("create_time")][:10] == day}; o["rows"] = len(q); o["other_day"] = sum(x[h.index("create_time")][:10] != day for x in L)
    if not q: return o
    ts = sorted(q); V = np.array([[fnum(q[k][h.index(c)]) for c in MF] for k in ts]); V[V <= 0] = np.nan; tied = np.abs(V[:, 5] - V[:, 4] + 1) < 2e-8; o["swapped"] = int(tied.sum()) if tied.mean() > .5 else 0
    if o["swapped"]: V[:, 4] = np.where(tied, V[:, 5], np.nan); V[:, 5] = np.nan
    o["stamp_first"], o["stamp_last"] = ts[0][11:16], ts[-1][11:16]
    for j, n in enumerate(MN):
        k = np.flatnonzero(np.isfinite(V[:, j])); o[n + "_n"] = len(k); o[n + "_last"] = V[k[-1], j] if len(k) else np.nan; o[n + "_mean"] = V[k, j].mean() if len(k) else np.nan
        if n == "oi_usd": o["oi_stamp"] = ts[k[-1]][11:16] if len(k) else None
    return o
def stage_metrics(part=0, parts=1, thr=30):
    P = panel(); os.makedirs(R + "/metrics_daily", exist_ok=True); M = pd.read_parquet(R + "/manifest.parquet"); M = M[M.kind == "metrics"]; t0 = time.time(); n = 0; life = {}
    for j, e in enumerate(P["ent"]):
        k = np.flatnonzero(np.isfinite(P["c"][:, j])); a, b = P["cal"][k[0]] - pd.Timedelta("40D"), P["cal"][k[-1]]; s = e.split("#")[0]; life[s] = (min(a, life[s][0]), max(b, life[s][1])) if s in life else (a, b)
    with ThreadPoolExecutor(thr) as ex:
        for i, (s, g) in enumerate(M.groupby("sym")):
            f = R + f"/metrics_daily/{s}.parquet"
            if i % parts != part or os.path.exists(f): continue
            a, b = life[tick(s)[0]]; K = {p: k for p, k in zip(g.per, g.key) if str(a.date()) <= p <= str(b.date())}
            r = list(ex.map(lambda x: metric_day(*x), sorted(K.items()))); n += len(r); d = pd.DataFrame(r if r else [], columns=None if r else ["date", "rows"]); d.to_parquet(f + ".tmp"); os.replace(f + ".tmp", f)
            print(i, s, len(r), n, round(time.time() - t0), "s", flush=True)
# ---- repairs from finer files of the same archive
def fine(kind, s, itv, a, b=None):
    """candles of the monthly files a..b ('2021-05'), or of one day ('2021-05-11'), indexed by open time; None when absent"""
    out = []
    for p in ([a] if len(a) == 10 else [str(x) for x in pd.period_range(a, b or a, freq="M")]):
        h, L = rows_of(UM + f"{'daily' if len(p) == 10 else 'monthly'}/{kind}/{s}/{itv}/{s}-{itv}-{p}.zip")
        if L: out.append(pd.DataFrame([x[:11] for x in L], columns=KC).astype(float))
    if not out: return None
    d = pd.concat(out); d.index = pd.to_datetime(d.open_time, unit="ms"); return d[~d.index.duplicated()].sort_index()
CAP = .0075                                                                          # the usual limit of one 8-hour payment for all but the largest contracts
def funding_from_premium(p):
    """8-hour funding from the premium index of the 8 hours BEFORE the payment: P = mean of the 1-minute premium weighted 1..480, rate = P + clamp(0.01% - P, +-0.05%), limited to +-CAP"""
    b = p.index.floor("8h"); w = pd.Series((p.index - b).total_seconds() / 60 + 1, p.index); x = (p.open + p.close) / 2; e = b + pd.Timedelta("8h"); P = (x * w).groupby(e).sum() / w.groupby(e).sum(); n = x.groupby(e).size()
    return (P + (1e-4 - P).clip(-5e-4, 5e-4)).clip(-CAP, CAP)[n >= 470]
def stage_extra():
    K = pd.read_parquet(R + "/klines_raw.parquet"); K = K[~K.sym.str.contains("SETTLED") & (K.quote_volume > 0)].copy(); K["date"] = pd.to_datetime(K.open_time, unit="ms").dt.normalize(); K = K[K.date <= LAST].sort_values(["sym", "date"]); ex = ThreadPoolExecutor(12)
    f = R + "/closing_days.csv"
    if not os.path.exists(f):                                                         # days on which trading stopped before midnight and did not go on the next day; last_trade shows that this was public by the close of the day
        q = K[((K.groupby("sym").date.shift(-1) - K.date).dt.days != 1) & (K.date < LAST)][["sym", "date"]]
        def last(a): p = fine("klines", a[0], "1m", str(a[1].date())); return p[p.volume > 0].index[-1].strftime("%H:%M")
        q["last_trade"] = list(ex.map(last, q.values)); q.to_csv(f, index=False); print("closing days", len(q), q.last_trade.max())
    f = R + "/candles_fix.parquet"
    if not os.path.exists(f):                                                         # 2023-08..11: some daily candles do not add up to their own hours (2023-08-16 about 3% low for every coin, QNT 2023-09-20 less than half)
        m = K[(K.date >= "2023-08-01") & (K.date < "2023-12-01")].assign(m=lambda x: x.date.dt.strftime("%Y-%m")); jobs = m[["sym", "m"]].drop_duplicates().values
        def hours(a): p = fine("klines", a[0], "1h", a[1]); return None if p is None else p.groupby(p.index.normalize())[["volume", "quote_volume", "taker_buy_volume", "taker_buy_quote_volume"]].sum().assign(sym=a[0], n=p.groupby(p.index.normalize()).size())
        h = pd.concat([x for x in ex.map(hours, jobs) if x is not None]).rename_axis("date").reset_index(); z = m.merge(h, on=["sym", "date"], suffixes=("_1d", "")); z = z[(z.n == 24) & (((z.quote_volume_1d / z.quote_volume - 1).abs() > 1e-4) | ((z.taker_buy_quote_volume_1d / z.taker_buy_quote_volume - 1).abs() > 1e-4))]
        z[["sym", "date", "quote_volume_1d", "quote_volume", "taker_buy_quote_volume_1d", "taker_buy_quote_volume"]].to_parquet(f); print("candles repaired", len(z), z.groupby("date").size().to_dict())
    X = pd.read_parquet(R + "/premium_raw.parquet"); X = X[X["count"] > 0]; X["date"] = pd.to_datetime(X.open_time, unit="ms").dt.normalize(); have = set(zip(X.sym, X.date)); f = R + "/premium_fix.parquet"
    if not os.path.exists(f):                                                         # days that the 1d premium files lack although the hourly files hold them
        q = [(s, d) for s, d in zip(K.sym, K.date) if (s, d) not in have]
        def prem(a):
            for w in (str(a[1].date()), str(a[1].date())[:7]):
                p = fine("premiumIndexKlines", a[0], "1h", w); p = None if p is None else p[(p.index >= a[1] + pd.Timedelta("23h")) & (p.index < a[1] + pd.Timedelta("24h")) & (p["count"] > 0)]
                if p is not None and len(p): return p.close.iloc[-1]
            return np.nan
        q = pd.DataFrame(q, columns=["sym", "date"]); q["close"] = list(ex.map(prem, q.values)); q.to_parquet(f); print("premium holes", len(q), "filled", q.close.notna().sum(), q[q.close.isna()].values.tolist()[:20])
    f = R + "/funding_rebuilt.parquet"
    if not os.path.exists(f):                                                         # whole stretches without any funding row although the contract traded: rebuilt from the exchange's own 1-minute premium index
        F = pd.read_parquet(R + "/funding_raw.parquet"); F["t"] = pd.to_datetime(F.calc_time, unit="ms").dt.round("min"); hf = set(zip(F.sym, F.t.dt.normalize())); q = K[[k not in hf for k in zip(K.sym, K.date)]][["sym", "date"]]; q = q[q.date >= "2020-01-01"]
        print("trading days without funding", q.groupby("sym").date.agg(["min", "max", "size"]).to_string()); cl = pd.read_csv(R + "/closing_days.csv", parse_dates=["date"]).set_index(["sym", "date"]).last_trade; out = []
        for s, g in q.groupby("sym"):
            p = fine("premiumIndexKlines", s, "1m", str((g.date.min() - pd.Timedelta("1D")).to_period("M")), str(g.date.max().to_period("M")))
            if p is None: print("no premium", s); continue
            for t in g.date[~g.date.isin((lambda n: n[n >= 1430].index)(p.groupby(p.index.normalize()).size()))]:   # days with gaps in the monthly file: take the day's own file
                x = fine("premiumIndexKlines", s, "1m", str(t.date())); p = p if x is None else pd.concat([p, x])
            p = p[~p.index.duplicated()].sort_index(); r = funding_from_premium(p[p["count"] > 0]); r = r[r.index.normalize().isin(g.date)]
            n = r.groupby(r.index.normalize()).size(); part = n[(n < 3) & (n.index > g.date.min()) & np.array([(s, t) not in cl.index for t in n.index])].index; r = r[~r.index.normalize().isin(part)]; print(s, "days left empty because the minutes have gaps:", len(part), [str(t.date()) for t in part])
            if (s, g.date.max()) in cl.index: r = r[r.index <= g.date.max() + pd.Timedelta(cl[(s, g.date.max())] + ":59")]
            out.append(pd.DataFrame(dict(sym=s, t=r.index, rate=r.values)))
        pd.concat(out).to_parquet(f); v = []                                          # check of the method on contract-months that have both; same symbols after the hole, other symbols during it
        T = [(s, m) for s in ["FILUSDT", "DOTUSDT", "ALICEUSDT", "CHRUSDT", "AXSUSDT", "GTCUSDT", "KLAYUSDT", "XTZUSDT"] for m in ["2020-02", "2021-05", "2021-09", "2021-12", "2022-03", "2022-05", "2022-07", "2022-11", "2023-01"]] + [("ICPUSDT", "2022-10"), ("ICPUSDT", "2023-03"), ("TLMUSDT", "2023-04"), ("TLMUSDT", "2023-07"), ("BNXUSDT", "2023-03"), ("BNXUSDT", "2023-05"), ("QTUMUSDT", "2020-03"), ("QTUMUSDT", "2020-05")]
        for (s, m), p in zip(T, ex.map(lambda a: fine("premiumIndexKlines", a[0], "1m", a[1]), T)):
            if p is not None: r = funding_from_premium(p); v.append(pd.DataFrame(dict(sym=s, t=r.index, est=r.values)))
        v = pd.concat(v).merge(F[["sym", "t", "last_funding_rate"]], on=["sym", "t"]); v.to_csv(R + "/funding_rebuild_check.csv", index=False); e = (v.est - v.last_funding_rate).abs(); print("funding method: payments", len(v), "corr", np.corrcoef(v.est, v.last_funding_rate)[0, 1], "abs error p50 p90 p99 max", e.quantile([.5, .9, .99, 1]).tolist())
# ---- features
def daily(idx_sym, date, val): return pd.DataFrame({"sym": idx_sym, "date": date, "v": val}).pivot(index="date", columns="sym", values="v")
def chg(X, n): return X / X.ffill(limit=3).shift(n) - 1                              # against the value n days ago (or up to 3 days older when that day has none)
def rsum(X, n, m): return X.rolling(n, min_periods=m).mean() * n                      # sum over n days; at most n-m days may be missing and are then filled with the window's mean
def stage_build():
    P = panel(); cal = pd.date_range("2019-06-01", LAST); day = lambda ms: pd.to_datetime(ms, unit="ms").dt.normalize()
    K = pd.read_parquet(R + "/klines_raw.parquet"); K["date"] = day(K.open_time); K = K[~K.sym.str.contains("SETTLED") & (K.quote_volume > 0) & (K.date <= LAST)]          # zero-volume candles = contract closed or suspended
    fx = pd.read_parquet(R + "/candles_fix.parquet").set_index(["sym", "date"]); k = pd.MultiIndex.from_arrays([K.sym, K.date])
    for c in ["quote_volume", "taker_buy_quote_volume"]: r = fx[c].reindex(k).values; K[c] = np.where(np.isfinite(r), r, K[c].values)
    Q = daily(K.sym, K.date, K.quote_volume).reindex(cal); TB = daily(K.sym, K.date, K.taker_buy_quote_volume).reindex(cal); FCL = daily(K.sym, K.date, K.close).reindex(cal); syms = list(Q.columns); live = Q.notna()
    pos = pd.Series(np.arange(len(cal)), cal); AGEP = pd.DataFrame(np.nan, cal, syms); EP = pd.DataFrame(np.nan, cal, syms)                    # contract epochs: every pause in trading is a contract that was closed and listed anew, so counters and windows start again
    for s in syms:
        k = np.flatnonzero(live[s].values); cut = np.r_[0, np.flatnonzero(np.diff(k) > 1) + 1, len(k)]
        for e in range(len(cut) - 1): a, b = k[cut[e]], k[cut[e + 1] - 1]; AGEP.iloc[a:b + 1, syms.index(s)] = np.arange(b - a + 1); EP.iloc[a:b + 1, syms.index(s)] = e
    F = pd.read_parquet(R + "/funding_raw.parquet"); F["date"] = day(F.calc_time); b = pd.read_parquet(R + "/funding_rebuilt.parquet"); F = pd.concat([F[["sym", "date", "last_funding_rate"]], pd.DataFrame(dict(sym=b.sym, date=b.t.dt.normalize(), last_funding_rate=b.rate))]); F = F[F.sym.isin(syms)]; g = F.groupby(["sym", "date"]).last_funding_rate; FD = g.sum().unstack(0).reindex(index=cal, columns=syms); FL = g.size().unstack(0).reindex(index=cal, columns=syms)
    X = pd.read_parquet(R + "/premium_raw.parquet"); X["date"] = day(X.open_time); X = X[X.sym.isin(syms) & (X["count"] > 0)]; PR = daily(X.sym, X.date, X.close).reindex(index=cal, columns=syms)
    b = pd.read_parquet(R + "/premium_fix.parquet").dropna(); b = b[b.sym.isin(syms)]; PR = PR.where(PR.notna(), daily(b.sym, b.date, b.close).reindex(index=cal, columns=syms))
    CL = pd.DataFrame(False, cal, syms); b = pd.read_csv(R + "/closing_days.csv", parse_dates=["date"]); b = b[b.last_trade < "23:30"]
    for s, t in zip(b.sym, b.date): CL.loc[t, s] = True                                 # the contract no longer exists at the close of this day
    D = []
    for s in syms:
        f = R + f"/metrics_daily/{s}.parquet"
        if os.path.exists(f): d = pd.read_parquet(f); d["sym"] = s; D.append(d)
    D = pd.concat(D); D["date"] = pd.to_datetime(D.date).astype("datetime64[ns]"); D = D[D.rows > 0]; D.to_parquet(R + "/metrics_all.parquet")
    mt = {n: daily(D.sym, D.date, D[n]).reindex(index=cal, columns=syms) for n in ["oi_usd_last", "oi_coins_last", "all_acc_mean", "all_acc_last", "top_acc_mean", "top_acc_last", "top_pos_mean", "top_pos_last", "taker_mean", "taker_last"]}
    unit = pd.Series([tick(s)[1] for s in syms], syms); inep = EP.notna(); new = EP.ne(EP.shift()) & inep
    FD, PR = FD.where(inep & live), PR.where(inep & live & ~CL); mt = {k: v.where(inep & live & ~CL) for k, v in mt.items()}
    n = mt["oi_usd_last"].notna().sum(axis=1)                                          # a ratio that the archive left blank for most coins on a day is blanked for all: the few exceptions (BNX, TLM) are contracts that were closed and listed anew LATER
    mt = {k: v.where(v.notna().sum(axis=1) >= .5 * n) for k, v in mt.items()}
    def by_epoch(fn, X):                                                              # rolling windows never reach into an earlier listing of the same symbol
        out = []
        for e in range(int(np.nanmax(EP.values)) + 1): out.append(fn(X.where(EP == e)).where(EP == e))
        r = out[0]
        for o in out[1:]: r = r.where(r.notna(), o)
        return r
    OI = mt["oi_usd_last"]; OC = mt["oi_coins_last"] * unit
    W = {"funding_day": FD, "funding_events": FL.where(FD.notna()), "funding_7d": by_epoch(lambda x: rsum(x, 7, 6), FD).where(FD.notna()), "funding_30d": by_epoch(lambda x: rsum(x, 30, 27), FD).where(FD.notna()),
         "oi_usd": OI, "oi_usd_chg_7d": by_epoch(lambda x: chg(x, 7), OI), "oi_coins": OC, "oi_coins_chg_7d": by_epoch(lambda x: chg(x, 7), OC),
         "ls_all": mt["all_acc_mean"], "ls_all_last": mt["all_acc_last"], "ls_top_acc": mt["top_acc_mean"], "ls_top_acc_last": mt["top_acc_last"], "ls_top_pos": mt["top_pos_mean"], "ls_top_pos_last": mt["top_pos_last"], "taker_ratio": mt["taker_mean"], "taker_ratio_last": mt["taker_last"],
         "premium_close": PR, "premium_mean_7d": by_epoch(lambda x: x.rolling(7, min_periods=6).mean(), PR).where(PR.notna()), "fut_qv": Q, "fut_taker_share": (TB / Q).where(TB <= Q), "days_since_perp_listed": AGEP.where(live)}
    # panel side: life by date, contract price against the spot price of the same day
    ent = P["ent"]; tk = np.array([e.split("#")[0] for e in ent]); I = P["cal"].get_indexer(cal); C, V = P["c"][I], P["qv"][I]; C[I < 0] = np.nan; V[I < 0] = np.nan; full = pd.DataFrame(P["qv"]).rolling(30, min_periods=25).median().values; LQ = full[I]; age = np.cumsum(np.isfinite(P["c"]), 0)[I]
    rows, chk = [], []; A = {k: v.values for k, v in W.items()}
    for j, s in enumerate(syms):
        t, u = tick(s)
        for q in np.flatnonzero(tk == t):
            k = np.flatnonzero(np.isfinite(C[:, q]) & live.values[:, j])
            if not len(k): continue
            r = FCL.values[k, j] / u / C[k, q] - 1; chk.append(dict(sym=s, ent=ent[q], first=cal[k[0]].date(), last=cal[k[-1]].date(), days=len(k), unit=u, med_basis=np.median(r), days_over_10pct=int((np.abs(r) > .1).sum())))
            d = pd.DataFrame({n: a[k, j] for n, a in A.items()}); d.insert(0, "date", cal[k]); d.insert(1, "ent", ent[q]); d.insert(2, "sym", s); v = V[k, q]; v = np.where(v > 0, v, np.nan); d["fut_qv_to_spot"] = d.fut_qv / v; d["oi_to_spotvol"] = d.oi_usd / np.where(LQ[k, q] > 0, LQ[k, q], np.nan); d["_el"] = (age[k, q] >= 90) & (LQ[k, q] >= 3e6); rows.append(d)
    chk = pd.DataFrame(chk); chk.to_csv(R + "/mapping_check.csv", index=False); assert (chk.med_basis.abs() < .01).all(), chk[chk.med_basis.abs() >= .01]
    d = pd.concat(rows, ignore_index=True).sort_values(["date", "ent"]).reset_index(drop=True); assert not d.duplicated(["date", "ent"]).any(); assert not np.isinf(d.select_dtypes("number").values).any()
    # market-wide, over the rows above (panel coins with a trading perpetual); the _el series only over coins that are 90 days old with a 30-day median spot volume >= 3m
    m = {}; g = d.groupby("date"); w = d[d.funding_day.notna()]; gw = w.groupby("date"); el = d[d._el]; ge = el.groupby("date"); wv = lambda x: x.assign(z=x.funding_day * x.fut_qv).groupby("date").z.sum() / x.groupby("date").fut_qv.sum()
    m["n_perps"] = g.size(); m["n_funding"] = gw.size().reindex(m["n_perps"].index, fill_value=0); m["fund_median"] = gw.funding_day.median(); m["fund_vw"] = wv(w); m["fund_share_neg"] = (w.funding_day < 0).groupby(w.date).mean(); m["fund_7d_median"] = g.funding_7d.median(); m["fund_30d_median"] = g.funding_30d.median()
    m["fund_median_el"] = ge.funding_day.median(); m["fund_share_neg_el"] = (el[el.funding_day.notna()].funding_day < 0).groupby(el[el.funding_day.notna()].date).mean()
    m["premium_median"] = g.premium_close.median(); m["fut_qv_total"] = g.fut_qv.sum(); m["fut_qv_to_spot_total"] = g.fut_qv.sum() / d.assign(s=d.fut_qv / d.fut_qv_to_spot).groupby("date").s.sum(); m["fut_taker_share_total"] = (d.fut_taker_share * d.fut_qv).groupby(d.date).sum() / m["fut_qv_total"]
    o = d[d.oi_usd.notna()]; m["n_oi"] = o.groupby("date").size(); m["oi_total"] = o.groupby("date").oi_usd.sum(); m["oi_total_ex_btc_eth"] = o[~o.ent.isin(["BTC#0", "ETH#0"])].groupby("date").oi_usd.sum(); m["oi_chg_7d_median"] = g.oi_usd_chg_7d.median(); m["ls_all_median"] = g.ls_all.median(); m["ls_top_pos_median"] = g.ls_top_pos.median()
    M = pd.DataFrame(m); full_oi = M.n_oi >= .8 * M.n_perps
    for c in ["oi_total", "oi_total_ex_btc_eth", "oi_chg_7d_median"]: M[c] = M[c].where(full_oi)                 # a total over few coins is no total (before 2021-12 only BTC has data)
    for c in ["ls_all", "ls_top_pos"]: M[c + "_median"] = M[c + "_median"].where(g[c].count() >= .8 * M.n_perps)
    for c, e in [("btc", "BTC#0"), ("eth", "ETH#0")]:
        x = d[d.ent == e].set_index("date")
        for n in ["funding_day", "funding_7d", "funding_30d", "oi_usd", "oi_usd_chg_7d", "oi_coins_chg_7d", "ls_all", "ls_top_acc", "ls_top_pos", "taker_ratio", "premium_close", "premium_mean_7d", "fut_qv", "fut_qv_to_spot", "fut_taker_share", "oi_to_spotvol"]: M[f"{c}_{n}"] = x[n]
    M = M.rename_axis("date").reset_index(); el = d._el.copy(); out = d.drop(columns=["sym", "_el"])
    for x in (out, M): x["date"] = x.date.astype("datetime64[ms]")
    out.to_parquet(S + "/positioning.parquet", index=False); M.to_parquet(S + "/positioning_mkt.parquet", index=False); d.to_parquet(R + "/rows_with_symbol.parquet", index=False); print(out.shape, M.shape, out.date.min(), out.date.max(), out.ent.nunique())
if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "all"
    if a in ("list", "all"): stage_list()
    if a in ("get", "all"): stage_get()
    if a in ("metrics", "all"): stage_metrics(*[int(x) for x in sys.argv[2:4]])          # optional: part, parts
    if a in ("extra", "all"): stage_extra()
    if a in ("build", "all"): stage_build()
