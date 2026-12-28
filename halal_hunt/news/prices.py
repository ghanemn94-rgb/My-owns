"""Minute bars around every event of an allowed coin: 3 days before to 10 days after the stamp.
Venue rule (uses only what happened BEFORE the stamp):
 1. Binance pair in US dollars (USDT, else BUSD, FDUSD, USDC, TUSD, PAX) that traded in the 72 hours before the stamp;
 2. else the venue with the largest dollar volume in those 72 hours: KuCoin USDT, Gate USDT; also Coinbase USD and Bitget USDT when these two had less than 3 million dollars,
    Bitfinex USD when there was less than 0.3 million and no Binance pair at all, OKX USDT when there was nothing;
 3. the Binance BTC pair (prices and volume turned into dollars with BTCUSDT of the same minute) when rule 2 finds nothing, or less than a fifth of its volume. Flag quote=BTC.
Design files: data/news/bars/<event_id>.npz ; from 2025 on: data/news/_sealed/bars/. No return is computed or printed."""
import json, pathlib, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
import venues as V
D = V.DATA; CUT = pd.Timestamp("2025-01-01"); END = pd.Timestamp("2026-12-26 23:59"); TD = pd.Timedelta
SYMS = set(json.load(open(D / "raw" / "binance_symbols.json"))); USDQ = ["USDT", "BUSD", "FDUSD", "USDC", "TUSD", "PAX"]
BIN = {"BCH": ["BCH", "BCHABC", "BCC"], "BCHSV": ["BCHSV"], "LUNA_OLD": ["LUNA"], "AGIX": ["AGIX", "AGI"], "BTT": ["BTTC", "BTT"], "SKYCOIN": ["SKYCOIN"], "XEC": ["XEC", "BCHA"], "PHB": ["PHB", "PHX"], "FUELNET": ["FUEL"], "MNT": ["MNT"], "HEI": ["HEI"],
       "TOKAMAK": [], "PCHAIN": [], "META": [], "GXS": ["GXS"], "MED": [], "ONE": ["ONE"], "T": ["T"], "NU": ["NU"]}
OTH = {"BCHSV": ["BSV", "BCHSV"], "LUNA_OLD": ["LUNA"], "AGIX": ["AGIX", "AGI"], "BTT": ["BTT", "BTTC"], "SKYCOIN": ["SKY"], "FUELNET": ["FUEL"], "PCHAIN": ["PI"], "BCH": ["BCH", "BCHABC"], "XEC": ["XEC", "BCHA"], "ZBC": ["ZBC", "ZBCN"], "IRYS": ["IRYS"],
       "MED": ["MED", "MEDX"], "GXS": ["GXS", "GXC"], "FNSA": ["FNSA", "LN"], "META": ["META", "METADIUM"], "TOKAMAK": ["TOKAMAK"]}
CB = {"CORE": ["CORECHAIN"], "ZETA": ["ZETACHAIN"], "AXL": ["AXL", "WAXL"], "LUNA_OLD": ["WLUNA"], "MNT": ["MANTLE", "MNT"]}
# the same letters belonged to another coin on that venue / before that date
NOTBEFORE = {"KEEP": "2021-06-16 11:00", "LUNA": "2022-05-28", "XNO": "2021-11-01", "G": "2024-07-01", "S": "2024-12-01", "A": "2025-05-01", "W": "2024-04-01", "FUELNET": "2024-10-01", "ZK": "2024-06-16", "SAFE": "2024-04-20", "T": "2022-01-20", "MNT": "2023-07-01", "IO": "2024-06-01", "AT": "2025-09-01",
             "OP": "2022-05-25", "ID": "2023-03-20", "ARB": "2023-03-20", "APT": "2022-10-19 01:00", "SUI": "2023-05-01", "ZRO": "2024-06-15", "CORE": "2023-01-15", "CC": "2025-10-01", "H": "2025-06-01", "ES": "2025-07-01", "POL": "2023-10-20", "OMNI": "2024-04-10", "IP": "2025-02-10",
             "PYTH": "2023-11-18", "TIA": "2023-10-28", "ALT": "2024-01-20", "SAGA": "2024-04-05", "TAO": "2023-03-01", "SEI": "2023-08-10", "STRK": "2024-02-18", "AI": "2024-01-01", "BERA": "2025-02-04", "MOVE": "2024-12-08", "TON": "2021-08-01", "ENS": "2021-11-08", "NEON": "2023-07-15",
             "FLR": "2023-01-05", "GAL": "2022-05-03", "LIT": "2021-02-01", "LA": "2025-06-01", "RED": "2025-02-25", "OPEN": "2025-09-01", "SIGN": "2025-04-25", "ERA": "2025-07-15", "MIRA": "2025-09-20", "ZKC": "2025-09-10", "ESP": "2025-01-01", "MON": "2025-11-20", "MEGA": "2025-01-01",
             "CAMP": "2025-08-20", "KITE": "2025-10-25", "INIT": "2025-04-20", "XPL": "2025-09-20", "FOGO": "2025-01-01", "0G": "2025-09-15", "2Z": "2025-09-25", "TRUST": "2025-10-20", "MANTA": "2024-01-15", "KTA": "2025-03-01", "GRASS": "2024-10-28", "AVAIL": "2024-07-20", "ATH": "2024-06-10",
             "STABLE": "2025-12-01", "ALIGN": "2025-01-01", "PROVE": "2025-08-01", "BREV": "2025-12-01", "ZKP": "2025-12-01", "SOON": "2025-05-01", "NEAR": "2020-10-12", "FLOW": "2021-01-20", "ICP": "2021-05-10"}
NOTAFTER = {"LUNA_OLD": "2022-05-13", "AGIX": "2024-07-20", "BCD": "2099-01-01", "NANO": "2022-02-15"}


def span(coin, a, b):
    """clip a window to the life of the ticker"""
    if coin in NOTBEFORE: a = max(a, pd.Timestamp(NOTBEFORE[coin]))
    if coin in NOTAFTER: b = min(b, pd.Timestamp(NOTAFTER[coin]))
    return a, b


_btc = {}
def btc(a, b):
    """BTCUSDT minutes (Bitfinex BTC/USD is not needed: every window starts after 2017-08-17)"""
    P = []
    for m in V.months(a, b - TD("1s")):
        with _lk(("btc", m)):
            if m not in _btc: _btc[m] = V.binance_month("BTCUSDT", m)
        P.append(_btc[m])
    return V.cut(pd.concat(P), a, b)


_locks, _LL = {}, threading.Lock()
def _lk(k):
    with _LL: return _locks.setdefault(k, threading.Lock())


def bin_series(coin, a, b, t, quotes):
    """the Binance pair that traded in the 72 hours before t: USDT if there is one, else the busiest -> (symbol, frame of [a, b))"""
    got = []
    for q in quotes:
        for k in BIN.get(coin, [coin]):
            s = k + q
            if s not in SYMS: continue
            with _lk(s): d = V.binance(s, a, b)
            p = d[d.index < t]
            if (p.bv > 0).sum() >= 30: got.append((float(p.qv.sum()), s, d))
        if q in ("USDT", "BTC") and got: break
    if not got: return None, V.EMPTY()
    x = max(got, key=lambda g: g[0]); return x[1], x[2]


def to_usd(d, a, b):
    x = btc(a, b).c.reindex(d.index).ffill().bfill(); r = d.copy()
    for k in ("o", "h", "l", "c", "qv"): r[k] = d[k] * x
    return r


def other(name, coin, a, b):
    f = {"kucoin": V.kucoin, "gate": V.gate, "coinbase": V.coinbase, "bitfinex": V.bitfinex, "bitget": V.bitget, "okx": V.okx}[name]
    for t in (CB if name == "coinbase" else OTH).get(coin, [coin]):
        try: d = f(t, a, b)
        except Exception as e: d = V.EMPTY(); _err.append((name, t, str(a), repr(e)[:120]))
        if len(d): return t, rescale(name, coin, d)
    return None, V.EMPTY()


def rescale(name, coin, d):
    """DOT became 100 new DOT on 2020-08-21; Gate switched at 12:30 UTC, Binance listed the new unit from the start -> older bars in new units"""
    if (name, coin) != ("gate", "DOT"): return d
    d = d.copy(); k = d.index < pd.Timestamp("2020-08-21 12:30"); d.loc[k, ["o", "h", "l", "c"]] /= 100; d.loc[k, "bv"] *= 100; return d


_err = []
# coins of the allowed list that Bitfinex is known to have traded; the others are not asked for (the public API is slow: about one request in 2.5 s)
BFX = set("""ETC XRP IOTA EOS NEO OMG QTUM BTG TRX XLM VET VEN ZIL REQ GNT GLM STORJ LRC AION IOST ELF RLC POA CTXC AVT RDN BCH BCHSV BCD ATOM ALGO XTZ DOT ADA LINK SOL AVAX FIL LUNA_OLD FTM EGLD KSM NEAR MATIC ICP OCEAN GRT DATA
 BTT VSYS FET DGB UTK WPR DRGN FSN STEEM XEM LTC ETH BTC STRK APT ARB SUI SEI TIA MNA QTM NEC TON WLD JASMY FUN IOTX XCN ORS""".split())



def grab(ev):
    """one event -> meta dict and the frame"""
    t = ev["ts"].floor("min"); a, b = span(ev["coin"], t - TD("3D"), t + TD("10D")); sealed = ev["ts"] >= CUT
    b = min(b, CUT if not sealed else END + TD("1min")); m = dict(event_id=ev["event_id"], venue="", symbol="", quote="", approx_qv=False, alt="", pre_vol={})
    if a >= t or b <= t: return m, V.EMPTY()
    s, d = bin_series(ev["coin"], a, b, t, USDQ)
    if s is not None: return {**m, "venue": "binance", "symbol": s, "quote": "USD"}, d
    A = {}                                                                                               # 72 hours before, every other venue
    def ask(n):
        tk, x = other(n, ev["coin"], a, t)
        if len(x): A[n] = (tk, float(x.qv.sum()), int((x.bv > 0).sum()))
    top = lambda: max([v[1] for k, v in A.items() if v[2] >= 30], default=0)
    ask("kucoin"); ask("gate"); sb, xb = bin_series(ev["coin"], a, t, t, ["BTC"])
    if top() < 3e6:
        ask("coinbase")
        if ev["ts"] >= pd.Timestamp("2022-07-01"): ask("bitget")
    if top() < 3e5 and sb is None and ev["coin"] in BFX: ask("bitfinex")
    if top() == 0 and ev["ts"] >= pd.Timestamp("2021-06-01"): ask("okx")
    if sb is not None: xb = to_usd(xb, a, t); A["binance_btc"] = (sb, float(xb.qv.sum()), int((xb.bv > 0).sum()))
    m["pre_vol"] = {k: round(v[1]) for k, v in A.items()}; U = {k: v for k, v in A.items() if k != "binance_btc" and v[2] >= 30}
    best = max(U, key=lambda k: U[k][1]) if U else None
    if "binance_btc" in A and A["binance_btc"][2] >= 30 and (best is None or A["binance_btc"][1] > 5 * U[best][1]):
        s = A["binance_btc"][0]; d = to_usd(V.binance(s, a, b), a, b); return {**m, "venue": "binance_btc", "symbol": s, "quote": "BTC", "alt": best or ""}, d
    if best is None: return m, V.EMPTY()
    tk, x = other(best, ev["coin"], a, b)
    return {**m, "venue": best, "symbol": f"{tk}-{'USD' if best in ('coinbase', 'bitfinex') else 'USDT'}", "quote": "USD", "approx_qv": best in ("coinbase", "bitfinex"), "alt": "binance_btc" if "binance_btc" in A else ""}, x


def where(sealed): return D / ("_sealed/bars" if sealed else "bars")


def save(ev, m, d):
    t = ev["ts"].floor("min"); f = where(ev["ts"] >= CUT) / (ev["event_id"] + ".npz"); f.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(f, t=(d.index.astype("datetime64[s]").astype(np.int64) // 60).astype(np.int32), a=d[V.COL].to_numpy(np.float64))
    p = d[d.index < t]; p24 = p[p.index >= t - TD("1D")]
    return {**{k: v for k, v in m.items() if k != "pre_vol"}, "pre_vol_by_venue": json.dumps(m["pre_vol"]), "n_bars": len(d), "pre_min_72h": int((p.bv > 0).sum()), "pre_min_24h": int((p24.bv > 0).sum()), "pre_usd_24h": float(p24.qv.sum()),
            "first_bar": d.index[0] if len(d) else pd.NaT, "last_bar": d.index[-1] if len(d) else pd.NaT}


KINDS = ["new_spot", "futures", "new_pair", "delisting", "roadmap", "wallet_added"]


def run(sealed=False, workers=10):
    E = pd.read_pickle(D / ("_sealed/events_all.pkl" if sealed else "events_all.pkl")); E = E[E.halal & E.kind.isin(KINDS) & (E.ts >= pd.Timestamp("2017-08-20")) & (E.ts < END - TD("1D"))]
    mf = D / ("_sealed/bars_meta.pkl" if sealed else "bars_meta.pkl"); done = {} if not mf.exists() else {r["event_id"]: r for r in pd.read_pickle(mf).to_dict("records")}
    todo = [e for e in E.to_dict("records") if e["event_id"] not in done]; print("events", len(E), "to do", len(todo), flush=True); n = [0]; t0 = time.time(); L = threading.Lock()
    def one(e):
        try: m, d = grab(e); r = save(e, m, d)
        except Exception as x: _err.append((e["event_id"], repr(x)[:200])); return
        with L:
            done[e["event_id"]] = r; n[0] += 1
            if n[0] % 100 == 0: pd.DataFrame(list(done.values())).to_pickle(mf); print(n[0], f"{time.time() - t0:.0f}s", "errors", len(_err), flush=True)
    todo.sort(key=lambda e: (e["ts"].year, e["ts"].month, e["coin"]))
    with ThreadPoolExecutor(workers) as ex: list(ex.map(one, todo))
    M = pd.DataFrame(list(done.values())); M.to_pickle(mf); print("done", len(M), "errors", len(_err), _err[:8], flush=True); print(M.venue.value_counts().to_string())


if __name__ == "__main__": run(sealed="sealed" in sys.argv, workers=int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 10)
