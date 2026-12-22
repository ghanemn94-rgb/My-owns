from evaluate import *; import engine_crypto as EC
S = os.environ.get("BTC_EARLY_DIR", ".")      # folder with btc_early.parquet (Bitstamp daily candles 2012-2016)
B, L = load(G + "/tracks/_baseline"), load(G + "/tracks/allocation"); rng = np.random.default_rng(7)
print("== chance of 50% (test window)")
for n, m in (("V1", B), ("V1 + bear cash in halal index", L)):
    for c in ("user", "pit"):
        x = m.build("2021-01-01", "2026-11-30", c); d = pd.date_range(x.index[0], x.index[-1] - pd.DateOffset(months=12), freq="MS"); w = np.array([x.asof(k + pd.DateOffset(months=12)) / x.asof(k) - 1 for k in d]); r = np.log(x).diff().dropna().values
        def boot(r, yrs): k = int(yrs * 365); i = (rng.integers(0, len(r), (4000, k // 30 + 1))[:, :, None] + np.arange(30)).reshape(4000, -1)[:, :k] % len(r); return np.exp(r[i].sum(1) / yrs) - 1
        q = boot(r, 5); r2 = np.log(x.loc["2021-12-31":]).diff().dropna().values; q2 = boot(r2, 5)
        print(f"{n:30s} {c:4s} 12m windows >=50%: {(w>=.5).mean():.0%}, losing: {(w<0).mean():.0%} (n={len(w)}) | 5-year CAGR>=50%: {(q>=.5).mean():.0%} (median {np.median(q):.0%}) | resampling 2022+ only: {(q2>=.5).mean():.0%} (median {np.median(q2):.0%})")
print("== BTC-only on 2012-07..2016 (never used before)")
e = pd.read_parquet(S + "/btc_early.parquet"); fr = dict(close=e[["close"]].rename(columns={"close": "BTC"}), open=e[["open"]].rename(columns={"open": "BTC"})); D = EC.CryptoData(frames=fr)
for a, b in (("2012-10-01", "2016-12-31"), ("2014-01-01", "2016-12-31")):
    h = e.close.loc[pd.Timestamp(a) - pd.Timedelta(days=1):b]; print(a[:7], "BTC hold %.0f%% DD %.0f%%" % st(h / h.iloc[0])[:2], "| V1 BTC-only %.0f%% DD %.0f%%" % st(EC.run(D, a, b, EC.CP(allow_alt=False)))[:2], "| D1 BTC-only %.0f%% DD %.0f%%" % st(EC.run(D, a, b, EC.replace(EC.D1, allow_alt=False)))[:2])
