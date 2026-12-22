"""Download daily OHLC + adjclose + splits from Yahoo's chart API for every ticker that was
in the S&P 500 at any time since 2016 (following ticker renames), plus SPY/SPSK."""
import json, sys, time, concurrent.futures as cf, datetime as dt
import requests, pandas as pd
from common import DATA, SP500

def intervals():
    i = pd.read_csv(SP500 / "S&P 500 Ticker Intervals.csv", parse_dates=["start_date", "end_date"])
    return i[i.end_date.isna() | (i.end_date > "2016-06-01")].reset_index(drop=True)

def rename_map():
    c = pd.read_csv(SP500 / "inputs/sp500_changes.csv", parse_dates=["date"])
    r = c[(c.reason == "rename") & (c.action == "remove")]
    return {(t, d): n for t, d, n in zip(r.ticker, r.date, r.related)}

def fetch(sym, start="2015-06-01"):
    f = DATA / "yahoo" / f"{sym}.json"
    if f.exists(): return sym, "cached"
    p1 = int(pd.Timestamp(start).timestamp()); p2 = int(time.time()) + 86400
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym.replace('.', '-')}"
    for k in range(5):
        try:
            r = requests.get(url, params=dict(period1=p1, period2=p2, interval="1d", events="div,split"),
                             headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
            if r.status_code == 200: f.write_text(r.text); return sym, "ok"
            if r.status_code in (404, 400): return sym, f"http{r.status_code}"
        except requests.RequestException: pass
        time.sleep(2 ** k)
    return sym, "fail"

if __name__ == "__main__":
    syms = sys.argv[1:]
    if not syms:
        iv = intervals(); syms = sorted(set(iv.ticker) | set(rename_map().values()) - {None})
        need = set(iv.ticker); rm = rename_map()
        need |= {n for (t, d), n in rm.items() if d > pd.Timestamp("2016-01-01")}
        syms = sorted(need) + ["SPY", "SPSK", "SPUS", "HLAL", "^IRX"]
    with cf.ThreadPoolExecutor(8) as ex: res = list(ex.map(fetch, syms))
    s = pd.Series(dict(res)); print(s.value_counts()); print("missing:", " ".join(s[~s.isin(["ok", "cached"])].index))
