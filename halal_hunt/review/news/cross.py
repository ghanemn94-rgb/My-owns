"""REVIEW news, part 2. Right coin and right price? The buy minute and the first sale minute of every trade on a SECOND venue (KuCoin, Bitget, Coinbase, Bithumb/won), fetched afresh."""
from base import *; import urllib.request, time
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) research-script"}
def J(u):
    try: time.sleep(.25); return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read())
    except Exception: return None
def kucoin(c, s): d = J(f"https://api.kucoin.com/api/v1/market/candles?type=1min&symbol={c}-USDT&startAt={s-600}&endAt={s+60}"); r = [x for x in (d or {}).get("data", []) or [] if int(x[0]) <= s]; return (float(r[0][6]) / float(r[0][5]) if int(r[0][0]) == s and float(r[0][5]) else float(r[0][2])) if r else np.nan
def bitget(c, s): d = J(f"https://api.bitget.com/api/v2/spot/market/history-candles?symbol={c}USDT&granularity=1min&endTime={(s+60)*1000}&limit=3"); r = [x for x in (d or {}).get("data", []) or [] if int(x[0]) // 1000 == s]; return float(r[0][6]) / float(r[0][5]) if r and float(r[0][5]) else np.nan
def coinbase(c, s): z = lambda x: pd.Timestamp(x, unit="s").strftime("%Y-%m-%dT%H:%M:%SZ"); d = J(f"https://api.exchange.coinbase.com/products/{c}-USD/candles?granularity=60&start={z(s)}&end={z(s)}"); r = [x for x in d if x[0] == s] if isinstance(d, list) else []; return float(np.mean(r[0][1:5])) if r else np.nan
E, O1, O2 = orders(SR); X = E.set_index("event_id"); D = pd.read_pickle(TMP / "N2_f1.pkl").set_index("event_id"); R = []
for i in D.sort_values("pnl").index:
    c, d = X.loc[i].symbol.replace("-USDT", "").replace("-USD", "").replace("USDT", ""), D.loc[i]; tp = S.Tape(i, SR); a, b = int(d.m0.value // 10 ** 9), int(d.decided.value // 10 ** 9); row = dict(event=i, ours=X.loc[i].venue, coin=c, buy=d.avg_in)
    for nm, g in (("kucoin", kucoin), ("bitget", bitget), ("coinbase", coinbase)):
        if nm == X.loc[i].venue: continue
        x, y = g(c, a), g(c, b); v = tp.at(b // 60); v = v[0] if v else tp.close(b // 60); row[nm + " buy%"] = 100 * (x / d.avg_in - 1); row[nm + " sale%"] = 100 * (y / v - 1)
    R.append(row)
R = pd.DataFrame(R); R.to_pickle(TMP / "cross.pkl"); pd.set_option("display.width", 250, "display.max_columns", 20); print("price of the same minute elsewhere against ours, %"); print(R.round(2).to_string())
for day in ("2025-11-27", "2025-11-28"):
    x = J(f"https://api.bithumb.com/v1/candles/days?market=KRW-XION&count=2&to={day}T00:00:00"); y = J(f"https://api.bithumb.com/v1/candles/days?market=KRW-BTC&count=2&to={day}T00:00:00"); print("XION on Bithumb", day, [(r["candle_date_time_utc"], r["trade_price"]) for r in x] if isinstance(x, list) else x, "BTC won", [(r["candle_date_time_utc"], r["trade_price"]) for r in y] if isinstance(y, list) else y)
tp = S.Tape("BITHUMB_20251126T023223_XION", SR); print("XION Gate close at 2025-11-26 23:59 and 11-27 23:59", tp.close(S.mins("2025-11-26 23:59")), tp.close(S.mins("2025-11-27 23:59")))
