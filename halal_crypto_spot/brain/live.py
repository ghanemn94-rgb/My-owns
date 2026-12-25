"""Today's decision of the frozen system, on paper only. `python3 live.py` downloads the newest public data, lets the brains relearn from everything known up to the last closed 4h bar, prints the decision and adds one line to paper/ledger.csv.
It places no orders. The ledger is the only truly fresh test of the system: every line is written before the price that decides whether it was right. `python3 live.py --score` only scores the ledger."""
import sys, json, datetime as dt, numpy as np, pandas as pd, lib, feeds
from brains import council, online
L = lib.HERE / "paper" / "ledger.csv"; API = "https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval={}&limit=1000&startTime={}"


def klines(start, step="5m"):
    out = []; t = int(pd.Timestamp(start).timestamp() * 1000)
    while True:
        k = json.loads(feeds.get(API.format(step, t))); out += k
        if len(k) < 1000: break
        t = k[-1][0] + 1
    x = pd.DataFrame([r[:6] for r in out], columns=["t", *"ohlcv"]).astype(float); x.index = pd.to_datetime(x.pop("t"), unit="ms").dt.as_unit("us"); return x[~x.index.duplicated()]


def score():
    """Paper account: 50,000 dollars, each line traded at the first 5-minute open after it was written, 0.20% on the amount traded."""
    g = pd.read_csv(L, parse_dates=["written_utc"]); k = klines(g["written_utc"].iloc[0].floor("5min")); cash, q = 50000., 0.
    for _, r in g.iterrows():
        f = k[k.index > r["written_utc"]]
        if f.empty: continue
        o = f["o"].iloc[0]; e = cash + q * o; d = r["council"] * e - q * o
        if abs(d) > .01 * e: d = min(d, cash / (1 + lib.BRIEF)); cash -= d + abs(d) * lib.BRIEF; q += d / o
    p = k["c"].iloc[-1]; e = cash + q * p; f = k[k.index > g["written_utc"].iloc[0]]; days = max((k.index[-1] - g["written_utc"].iloc[0]).total_seconds() / 86400, 1e-9)
    print(f"PAPER ACCOUNT: {len(g)} decisions over {days:.1f} days: 50,000 -> {e:,.0f} dollars | holding Bitcoin: {50000 * p / f['o'].iloc[0]:,.0f}" if len(f) else "PAPER ACCOUNT: the first decision has not been traded yet"); return e


if __name__ == "__main__":
    if "--score" in sys.argv: score(); raise SystemExit
    now = pd.Timestamp(dt.datetime.now(dt.UTC)).tz_localize(None); end = now.floor("4h"); base = pd.read_parquet(lib.RAW / "full_5m.parquet"); new = klines(base.index[-1] + pd.Timedelta("5min"))
    p = pd.concat([base, new[new.index < end]]); p = p.reindex(pd.date_range(p.index[0], end - pd.Timedelta("5min"), freq="5min", unit="us")); e = p["c"].isna(); p["c"] = p["c"].ffill(); p["v"] = p["v"].fillna(0.)
    for c in "ohl": p[c] = p[c].where(~e, p["c"])
    p.to_parquet(lib.RAW / "live_5m.parquet")
    for k, v in feeds.feeds(str(end)).items(): v.to_parquet(lib.RAW / f"live_{k}.parquet"); print(f"{k:10s} latest usable from", v.index[-1])
    D = lib.Data("live"); E = lib.all_experts(D); b = D.bars("4h"); assert b.index[-1] == end - pd.Timedelta("4h"); import importlib; W = {n: importlib.import_module("brains." + n).weights(D, E.copy()).iloc[-1] for n in council.MEMBERS}; w = float(np.mean(list(W.values()))); x = E.iloc[-1]
    print("\nBitcoin", round(b["c"].iloc[-1], 0), "at", end, "UTC | experts invested now, by family:", x.groupby(x.index.str.split(".").str[0]).mean().round(2).to_dict()); _, q, _ = online.weights(D, E.copy(), parts=True); print("most trusted now:", q.iloc[-1].nlargest(6).round(2).to_dict()); print("brains:", {k: round(float(v), 2) for k, v in W.items()}, f"\nDECISION: hold {100 * w:.0f}% of the account in Bitcoin, {100 - 100 * w:.0f}% in cash")
    line = pd.DataFrame([dict(written_utc=now.floor("s"), bar_close_utc=end, price=round(b["c"].iloc[-1], 2), council=round(w, 4), **{k: round(float(v), 4) for k, v in W.items()}, average_of_experts=round(float(x.mean()), 4))]); L.parent.mkdir(exist_ok=True); old = pd.read_csv(L) if L.exists() else None
    if old is None or str(old["bar_close_utc"].iloc[-1]) != str(end): line.to_csv(L, mode="a", header=old is None, index=False)
    score()
