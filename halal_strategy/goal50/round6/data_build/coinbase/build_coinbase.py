"""Coinbase family. Order: download_coinbase.py, download_fine.py, this, download_last.py, this again (all downloads are resumable). Reads candles/*.csv, fine_dollars.csv, last_cb.csv, last_bn.csv and sealed/coins.npz,
writes sealed/coinbase.parquet, sealed/coinbase_mkt.parquet, map_coinbase.csv.
Row t uses the Coinbase candle of UTC day t (closes 24:00 UTC of t, same instant as the panel close): lag 0. All windows are trailing."""
import os, sys, glob, json, numpy as np, pandas as pd
R = os.path.dirname(os.path.abspath(__file__)); S = os.path.abspath(R + "/../../sealed"); Q = ("USD", "USDC", "USDT")
# panel ticker -> Coinbase tickers with the same unit (first one having a candle that day is used); default is the same ticker
MAP = {"CELO": ["CGLD"], "A": ["EOS"], "BCC": ["BCH"], "BCHABC": ["BCH"], "BEAMX": ["BEAM"], "AIGENSYN": ["AI"], "VELODROME": ["VELO"], "GRAM": ["TON"], "RENDER": ["RENDER", "RNDR"], "POL": ["POL", "MATIC"], "LUNA#0": ["WLUNA"], "AXL": ["AXL", "WAXL"], "RONIN": ["RONIN", "WRON"]}
# other Coinbase tickers of the same project that trade next to it: their DOLLAR volume and listing date count, their price is not used
TWIN = {"G": ["GAL"], "GLM": ["GNT"], "RNDR": ["RENDER"], "MATIC": ["POL"]}
# the ticker exists on Coinbase but is another coin: the panel coin was never listed there (cb_listed = 0)
OTHER = {"AI#0": "Coinbase AI is Gensyn, this is Sleepless AI", "BEAM#0": "Coinbase BEAM (2025) is the gaming token = panel BEAMX, this is the privacy coin", "LUNA#1": "Terra 2; Coinbase only had WLUNA = Terra Classic", "DATA#0": "Coinbase DATA (2026-10) is Data Network, this is Streamr, dead since 2026-02"}
# same project, but Coinbase trades another version of the token: the listing facts are kept, prices, volumes and shares are not used (NaN)
LISTONLY = {"IOTX#0": "Coinbase trades the ERC-20 version, up to +150% away from the native coin", "QUICK#1": "Coinbase kept the old token, 1 old = 1000 new, price 2-6% off after rescaling"}
RENAMED_ON_CB = {"RENDER", "POL", "GLM", "G", "AXL", "WRON", "NOM", "SKY", "SYRUP", "CFG", "ZETACHAIN", "MANTLE"}                             # second ticker of a coin already listed: not counted as a listing
STABLE = {"USDT", "USDC", "DAI", "PAX", "BUSD", "GUSD", "USDS", "USD1", "PYUSD", "EURC", "EUROC", "GYEN", "XSGD", "TGBP", "AUDD", "UST", "MUSD", "RLUSD", "USDF", "OUSD", "PAXG", "ONED"}; WRAP = {"WBTC", "CBETH", "LSETH", "MSOL", "JITOSOL", "TBTC", "WAMPL"}
MAXGAP = .01
z = np.load(S + "/coins.npz", allow_pickle=True); cal = pd.DatetimeIndex(z["cal"]).as_unit("ns"); ent = z["ent"].astype(str); PC, PQ = z["c"], z["qv"]; OUT = S
if len(sys.argv) == 3: k = cal <= sys.argv[1]; cal, PC, PQ, OUT = cal[k], PC[k], PQ[k], sys.argv[2]                                            # causality test: build_coinbase.py 2023-03-15 /some/dir -> nothing after that day is read
full = pd.date_range("2015-01-01", cal[-1])
def read(pid):
    d = pd.read_csv(f"{R}/candles/{pid}.csv").drop_duplicates("time"); k = [FINE.get((pid, t)) for t in d.time]; d.index = pd.to_datetime(d.time, unit="s").astype("datetime64[ns]"); d["k"] = k; d["k"] = d.k.astype(float); d = d[(d.index <= cal[-1]) & (d.close > 0)]; oc = d[["open", "close"]]
    d["p"] = (d.open * d.close * d.high.clip(upper=1.5 * oc.max(axis=1)) * d.low.clip(lower=oc.min(axis=1) / 1.5)) ** .25; d["p"] = d.k.fillna(d.p); return d
# p = typical price of the day: geometric mean of O, H, L, C with wicks capped at 1.5x; on days with high/low > 1.4 the volume-weighted price of the day's own 5-minute candles (fine_dollars.csv)
g = pd.read_csv(R + "/fine_dollars.csv"); g = g[(g.coins > 0) & (g.n >= 3)]; FINE = {(a, int(b)): c for a, b, c in zip(g.id, g.day, g.dollars / g.coins)}
def early(n): f = f"{R}/{n}.csv"; x = pd.read_csv(f) if os.path.exists(f) else pd.DataFrame(columns=["id", "day", "last_hour"]); return {(a, pd.Timestamp(b)) for a, b, h in x.values if not pd.isna(h) and h < 23}
STALE_CB, STALE_BN = early("last_cb"), early("last_bn")                                      # (product, day) without a Coinbase trade / (symbol, day) without a Binance trade in the last hour of the day
HALT = pd.DatetimeIndex(["2018-02-08"])                                                    # Binance was down from 01:00 UTC to the next morning: the panel close of that day is a 01:00 price for every coin
prod = {}
for p in sorted(json.load(open(R + "/products.json")), key=lambda p: p["id"]):
    if os.path.exists(f"{R}/candles/{p['id']}.csv"):
        d = read(p["id"])
        if len(d): prod.setdefault(p["base_currency"], {})[p["quote_currency"]] = d
FIRST = {b: min(d.index[0] for d in v.values()) for b, v in prod.items()}                                                                 # first candle against any quote
for b in ("IOTX", "ORN", "QUICK", "TRIBE", "UST"): FIRST.update({b: pd.Timestamp("2021-08-11")} if b in FIRST else {})      # trading opened 2021-08-11 19:07-23:10 UTC (Kaiko trade archive); the API has lost the candle of that day
def book(b):
    """close, dollar volume of the main book (USD, else USDC, else USDT), dollar volume over all quotes (coins x dollar price), True where the close is known to be older than one hour"""
    c = pd.Series(np.nan, full); q = c.copy(); px = c.copy(); st = pd.Series(False, full)
    for k in Q:
        if k in prod[b]: d = prod[b][k].reindex(full); m = c.isna() & d.close.notna(); c[m] = d.close[m]; q[m] = (d.volume * d.p)[m]; px[m] = d.p[m]; o = [t for i, t in STALE_CB if i == f"{b}-{k}" and t in full and m[t]]; st[o] = True
    a = sum(d.volume.reindex(full).fillna(0) for d in prod[b].values()) * px; return c, q, a, st
BK = {b: book(b) for b in prod if any(k in prod[b] for k in Q)}
usdt = (BK["USDT"][0] if "USDT" in BK else pd.Series(np.nan, full)).reindex(cal)                                                                                                         # USDT-USD close on Coinbase
i_btc = int(np.flatnonzero(ent == "BTC#0")[0]); i_eth = int(np.flatnonzero(ent == "ETH#0")[0])
def prem(e): p = BK[e.split("#")[0]][0].reindex(cal) / pd.Series(PC[:, list(ent).index(e)], cal) - 1; return p.where(~cal.isin(HALT))
btcp = prem("BTC#0"); roll = lambda s, n, m, f: getattr(s.rolling(n, min_periods=m), f)()
out, info = [], []; USE = {}                                                                                                              # USE: days on which a Coinbase base belongs to a live panel coin (each base once per day)
for j, e in enumerate(ent):
    s = e.split("#")[0]; pc = pd.Series(PC[:, j], cal); pq = pd.Series(PQ[:, j], cal); live = pc.notna()
    bs = [] if e in OTHER else [b for b in MAP.get(e, MAP.get(s, [s])) if b in BK]; tw = [] if e in OTHER else bs + [b for b in TWIN.get(s, []) if b in BK]
    if not live.any(): continue
    r = pd.DataFrame({"date": cal, "ent": e, "cb_listed": 0., "cb_trading": 0.}, index=cal)
    if e in LISTONLY and s in BK:
        first = FIRST[s]; tr = BK[s][0].notna(); info.append((e, s, "listing facts only: " + LISTONLY[e], 0, np.nan, first, tr[tr].index[-1])); L = full >= first
        r["cb_listed"] = pd.Series(L, full).reindex(cal).astype(float); r["cb_trading"] = tr.reindex(cal).astype(float); r["days_since_cb_list"] = pd.Series((full - first).days, full).where(L).reindex(cal).astype(float)
    elif tw:
        c = pd.Series(np.nan, full); st = pd.Series(False, full)
        for b in bs: m = c.isna() & BK[b][0].notna(); c[m] = BK[b][0][m]; st[m] = BK[b][3][m]
        q = sum(BK[b][1].fillna(0) for b in tw); a = sum(BK[b][2].fillna(0) for b in tw); tr = pd.concat([BK[b][0].notna() for b in tw], axis=1).any(axis=1)          # dollars of all tickers of the coin
        gap = (c.reindex(cal) / pc - 1).abs().dropna(); med = gap.median() if len(gap) else np.nan; first = min(FIRST[b] for b in tw); own = tr.idxmax(); last = tr[tr].index[-1]
        if len(gap) and not med < MAXGAP: info.append((e, "/".join(tw), f"left out: median gap {med:.3f}", len(gap), med, first, last)); continue
        t = "ok" if len(gap) else "no common day"; info.append((e, "/".join(tw), t, len(gap), med, first, last))
        if first <= cal[live][-1]:
            L = full >= first; q0 = q.where(tr, 0.).where(full >= own); a0 = a.where(tr, 0.).where(full >= own)                # listed, no trade that day -> 0 dollars; before the first candle -> NaN
            for b in tw: USE[b] = USE.get(b, False) | live
            r["cb_listed"] = L[full.isin(cal)].astype(float); r["cb_trading"] = tr.reindex(cal).astype(float)
            r["days_since_cb_list"] = pd.Series((full - first).days, full).where(L).reindex(cal).astype(float)
            r["cb_qv"] = q0.reindex(cal); r["cb_qv_all"] = a0.reindex(cal)
            for n, m in ((7, 5), (30, 20)):                                                                                                 # same days on both sides: only days when the panel coin trades and Coinbase is open or listed
                x = q0.reindex(cal).where(live); y = pq.where(x.notna()); x = roll(x, n, m, "sum"); y = roll(y, n, m, "sum"); r[f"cb_share_{n}d"] = x / (x + y)
            r["cb_share_chg"] = r.cb_share_7d - r.cb_share_30d
            bad = [t for i, t in STALE_BN if i in (s + "USDT", s + "BTC") and t in cal]; ok = pd.Series(~cal.isin(HALT), cal) & ~st.reindex(cal); ok[bad] = False; c = c.reindex(cal).where(ok)    # one of the two closes is not from the end of the day: no premium
            p = c / pc - 1; r["cb_premium"] = p; r["cb_premium_7d"] = roll(p, 7, 4, "mean")
            f = c / (pc * usdt) - 1; r["cb_premium_fx"] = f; r["cb_premium_fx_7d"] = roll(f, 7, 4, "mean")
            b_ = (1 + p) / (1 + btcp) - 1; r["cb_premium_rel"] = b_; r["cb_premium_rel_7d"] = roll(b_, 7, 4, "mean")
    else: info.append((e, "", OTHER.get(e, "no Coinbase product"), 0, np.nan, None, None))
    out.append(r[live.values])
D = pd.concat(out, ignore_index=True); cols = "cb_listed cb_trading days_since_cb_list cb_qv cb_qv_all cb_share_7d cb_share_30d cb_share_chg cb_premium cb_premium_7d cb_premium_fx cb_premium_fx_7d cb_premium_rel cb_premium_rel_7d".split()
D = D[["date", "ent"] + cols]; D["date"] = D.date.astype("datetime64[ns]"); assert not D.duplicated(["date", "ent"]).any() and np.isfinite(D[cols].fillna(0).values).all(); D.to_parquet(OUT + "/coinbase.parquet", index=False)
pd.DataFrame(info, columns="ent coinbase status days median_gap cb_first cb_last".split()).to_csv((R if OUT == S else OUT) + "/map_coinbase.csv", index=False)
# ---- market-wide
K = pd.DataFrame(index=cal); K.index.name = "date"
for n, j in (("btc", i_btc), ("eth", i_eth)):
    p = prem(ent[j]); K[f"{n}_premium"] = p; K[f"{n}_premium_7d"] = roll(p, 7, 4, "mean"); f = (1 + p) / usdt - 1; K[f"{n}_premium_fx"] = f; K[f"{n}_premium_fx_7d"] = roll(f, 7, 4, "mean")
    x = BK[n.upper()][1].reindex(cal); y = pd.Series(PQ[:, j], cal); K[f"{n}_cb_share"] = x / (x + y)
    for w, m in ((7, 5), (30, 20)): a, b = roll(x, w, m, "sum"), roll(y, w, m, "sum"); K[f"{n}_cb_share_{w}d"] = a / (a + b)
tot = pd.Series(np.nansum(PQ, 1), cal); mapped = sum(BK[b][1].reindex(cal).fillna(0).where(m, 0.) for b, m in sorted(USE.items())); coins = sorted(b for b in BK if b not in STABLE)
allq = sum(BK[b][1].reindex(cal).fillna(0) for b in coins); K["cb_qv_panel_coins"] = mapped; K["cb_qv_all_coins"] = allq; K["panel_qv"] = tot
K["cb_vol_ratio"] = mapped / tot; K["cb_vol_ratio_7d"] = roll(mapped, 7, 5, "sum") / roll(tot, 7, 5, "sum"); K["cb_vol_ratio_30d"] = roll(mapped, 30, 20, "sum") / roll(tot, 30, 20, "sum"); K["cb_all_vol_ratio"] = allq / tot; K["cb_all_vol_ratio_7d"] = roll(allq, 7, 5, "sum") / roll(tot, 7, 5, "sum")
K["usdt_usd"] = usdt; lst = pd.Series({b: d for b, d in FIRST.items() if b not in STABLE | WRAP | RENAMED_ON_CB}); n = lst.groupby(lst).size().reindex(full, fill_value=0)
K["cb_new_30d"] = n.rolling(30).sum().reindex(cal); K["cb_new_90d"] = n.rolling(90).sum().reindex(cal); K["cb_coins_trading"] = sum(BK[b][0].notna().reindex(cal).astype(int) for b in coins)
K = K.reset_index(); K["date"] = K.date.astype("datetime64[ns]"); K.to_parquet(OUT + "/coinbase_mkt.parquet", index=False); print(D.shape, K.shape, "listings counted", len(lst))
