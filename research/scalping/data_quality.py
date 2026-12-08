"""Check the stock 1-minute dataset against official daily bars from a second vendor (Yahoo).

  python data_quality.py CACHE_STOCKS DAILY_DIR OUT_JSON

For every stock and session in the dataset this compares
  * the close of the session's last 1-minute bar with the official daily close, and
  * the session's summed 1-minute volume with the consolidated daily volume.
Daily bars are downloaded once into DAILY_DIR (one .npz per stock) and re-used afterwards.
"""
import json
import os
import sys
import time

import numpy as np

from run_stocks import UNIVERSE


def daily_bars(sym, folder, first, last):
    path = os.path.join(folder, f"{sym}_1d.npz")
    if not os.path.exists(path):
        import requests
        s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0"
        p1 = int(np.datetime64(first, "s").astype(np.int64)) - 5 * 86400
        p2 = int(np.datetime64(last, "s").astype(np.int64)) + 5 * 86400
        for attempt in range(5):
            r = s.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}",
                      params=dict(interval="1d", period1=p1, period2=p2, events="split"), timeout=30)
            if r.status_code == 200:
                break
            time.sleep(2 + 3 * attempt)
        else:
            raise SystemExit(f"download failed for {sym}: {r.status_code}")
        res = r.json()["chart"]["result"][0]
        q = res["indicators"]["quote"][0]
        ok = [i for i, c in enumerate(q["close"]) if c is not None]
        days = (np.array(res["timestamp"])[ok] + res["meta"]["gmtoffset"]).astype("datetime64[s]").astype("datetime64[D]").astype(str)
        splits = sorted(str(np.datetime64(int(v["date"]), "s").astype("datetime64[D]")) for v in (res.get("events", {}).get("splits") or {}).values())
        np.savez_compressed(path, days=days, c=np.array(q["close"], float)[ok], v=np.array(q["volume"], float)[ok], splits=np.array(splits, dtype=str))
        time.sleep(0.4)
    return np.load(path)


if __name__ == "__main__":
    cache, folder, outp = sys.argv[1:4]
    os.makedirs(folder, exist_ok=True)
    diffs, shares, per, splits = [], [], {}, {}
    for sym in UNIVERSE:
        z = np.load(f"{cache}/{sym}.npz")
        d = daily_bars(sym, folder, z["days"][0], z["days"][-1])
        idx = {x: i for i, x in enumerate(d["days"])}
        rows = [(k, idx[x]) for k, x in enumerate(z["days"]) if x in idx]
        a, b = np.array([r[0] for r in rows]), np.array([r[1] for r in rows])
        last_close = z["c"][a, -1]
        vol = z["v"][a].sum(axis=1)
        diff = np.abs(last_close / d["c"][b] - 1) * 1e4
        share = vol / np.maximum(d["v"][b], 1.0)
        diffs.append(diff); shares.append(share)
        per[sym] = dict(sessions=int(len(a)), sessions_without_daily_bar=int(len(z["days"]) - len(a)), median_close_diff_bps=float(np.median(diff)),
                        share_within_25bps=float((diff <= 25).mean()), max_close_diff_bps=float(diff.max()), median_volume_share=float(np.median(share)))
        if len(d["splits"]):
            splits[sym] = [str(x) for x in d["splits"]]
        print("%-5s %3d sessions: close differs by a median %.1f bp (%.1f%% within 25 bp, max %.0f bp); dataset carries a median %.1f%% of daily volume" % (
            sym, len(a), np.median(diff), (diff <= 25).mean() * 100, diff.max(), np.median(share) * 100))
    diff, share = np.concatenate(diffs), np.concatenate(shares)
    out = dict(stock_days=int(len(diff)), median_close_diff_bps=float(np.median(diff)), share_within_25bps=float((diff <= 25).mean()),
               share_within_10bps=float((diff <= 10).mean()), median_volume_share=float(np.median(share)),
               volume_share_p10=float(np.percentile(share, 10)), volume_share_p90=float(np.percentile(share, 90)),
               splits_in_period=splits, per_stock=per, reference="Yahoo Finance daily bars (official close, consolidated volume)")
    json.dump(out, open(outp, "w"), indent=1)
    print("all: %d stock-days, median close difference %.1f bp, %.1f%% within 25 bp, median share of consolidated volume %.1f%% (10th-90th percentile %.1f-%.1f%%)" % (
        out["stock_days"], out["median_close_diff_bps"], out["share_within_25bps"] * 100, out["median_volume_share"] * 100,
        out["volume_share_p10"] * 100, out["volume_share_p90"] * 100))
