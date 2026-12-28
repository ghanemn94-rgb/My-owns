"""Is the price series really the coin that was announced? The level of our series is compared with the announcing exchange itself on the first full days after the stamp
(daily closes of its public market-data API; won prices are turned into dollars through the same exchange's BTC price). Only the ratio of two prices of the SAME moment is formed, no return.
Reference for Binance listings: Binance's own first bars. Fallback: a second venue before the stamp. Usage: python samecoin.py [sealed]. Output: samecoin.pkl (ratio, reference)"""
import sys, json
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
import venues as V, prices as P, lib as L
D, CUT = P.D, P.CUT; TD = pd.Timedelta; _d = {}


def daily(ex, market, end):
    """[(day, close)] of the 9 days before `end`"""
    if ex in ("Upbit", "Bithumb"):
        h = {"Upbit": "https://api.upbit.com/v1/candles/days", "Bithumb": "https://api.bithumb.com/v1/candles/days"}[ex]
        x = V.J(f"{h}?market={market}&count=9&to={end:%Y-%m-%dT00:00:00}" + ("Z" if ex == "Upbit" else ""), rate=5)
        return {pd.Timestamp(r["candle_date_time_utc"]).normalize(): float(r["trade_price"]) for r in x} if isinstance(x, list) else {}
    x = V.J(f"https://api.exchange.coinbase.com/products/{market}/candles?granularity=86400&start={end - TD('9D'):%Y-%m-%dT00:00:00Z}&end={end:%Y-%m-%dT00:00:00Z}")
    return {pd.Timestamp(r[0], unit="s"): float(r[4]) for r in x} if isinstance(x, list) else {}


def bars(p): z = np.load(p); return L._grid(z["t"].astype(np.int64), z["a"]) if len(z["t"]) else None


def check(e, root):
    d = bars(root / "bars" / (e["event_id"] + ".npz")); ex = e["exchange"]; t = e["ts"].normalize(); end = min(t + TD("9D"), d.index[-1].normalize() + TD("1D")); lim = lambda s: s[(s.index > e["ts"])]
    if ex == "Binance" and (root / "newcoin" / (e["event_id"] + ".npz")).exists() and e["venue"] not in ("binance", "binance_btc"):
        n = bars(root / "newcoin" / (e["event_id"] + ".npz")); x = pd.concat([d.c[d.bv > 0], n.c[n.bv > 0]], axis=1, keys=["a", "b"], sort=True).dropna().iloc[30:3000]
        if len(x) > 20: return float((x.a / x.b).median()), "binance first bars"
    if ex in ("Upbit", "Bithumb", "Coinbase"):
        for q in (["KRW", "BTC", "USDT"] if ex != "Coinbase" else ["USD"]):
            m = f"{q}-{e['ticker']}" if ex != "Coinbase" else f"{e['ticker']}-USD"; r = daily(ex, m, end); R = []
            if not r: continue
            if q == "KRW": b = daily(ex, "KRW-BTC", end)
            for day, c in r.items():
                k = day + TD("1D") - TD("1min")
                if k <= e["ts"] or k not in d.index: continue
                u = P.btc(k, k + TD("1min")).c.iloc[0] if q != "USD" and q != "USDT" else 1.0; ref = c / b[day] * u if q == "KRW" and day in b else c * u if q == "BTC" else c if q in ("USD", "USDT") else np.nan; R.append(d.c[k] / ref)
            if R: return float(np.nanmedian(R)), f"{ex} {m} daily closes"
    if e["venue"] in ("binance", "binance_btc") and ex == "Binance": return np.nan, "same exchange archive"
    a, b = d.index[0], e["ts"].floor("min")                                                                 # a second venue before the stamp
    for v in ("gate", "kucoin", "coinbase"):
        if v == e["venue"] or (v, e["coin"]) == ("gate", "AXL"): continue                                 # AXL on Gate was another coin in 2022
        tk, x = P.other(v, e["coin"], a, b); x = x[x.bv > 0]
        if len(x) > 30: y = pd.concat([d.c[d.bv > 0], x.c], axis=1, keys=["a", "b"], sort=True).dropna(); return (float((y.a / y.b).median()), v + " before the stamp") if len(y) > 10 else (np.nan, "no common minutes")
    return np.nan, "no reference"


def run(sealed=False):
    root = D / "_sealed" if sealed else D; E = pd.read_pickle(root / "events_all.pkl"); M = pd.read_pickle(root / "bars_meta.pkl"); X = E.merge(M, on="event_id"); X = X[(X.n_bars > 0) & (X.venue != "")]; f = root / "samecoin.pkl"
    old = {} if not f.exists() else {r["event_id"]: r for r in pd.read_pickle(f).to_dict("records")}; todo = [e for e in X.to_dict("records") if e["event_id"] not in old and not (e["exchange"] == "Binance" and e["venue"].startswith("binance"))]; print("to check", len(todo), flush=True)
    def one(e):
        try: r, ref = check(e, root)
        except Exception as x: r, ref = np.nan, "error " + repr(x)[:80]
        return dict(event_id=e["event_id"], same_ratio=r, same_ref=ref)
    with ThreadPoolExecutor(8) as ex: new = list(ex.map(one, todo))
    S = pd.DataFrame(list(old.values()) + new); S.to_pickle(f); ok = S.same_ratio.between(.8, 1.25); no = S.same_ratio.isna(); print("same level", int(ok.sum()), "| no reference", int(no.sum()), "| DIFFERENT", int((~ok & ~no).sum())); print(S[~ok & ~no].event_id.tolist() if sealed else S[~ok & ~no].to_string())
    print(S.same_ref.str.replace(r" [A-Z]+-\S+", "", regex=True).value_counts().to_string())


if __name__ == "__main__": run("sealed" in sys.argv)
