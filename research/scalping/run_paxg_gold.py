"""PAXG strategies that use a gold reference price as the SIGNAL (trades are PAXG/USDT spot only).

Reference: Binance XAUUSDT perpetual 1-minute klines (available from 2025-12-11). The perp is
never traded here; it only tells us where gold is. Two ideas:
  * lead-lag catch-up : gold jumps over the last n minutes and PAXG has not followed yet
  * premium reversion : PAXG is unusually cheap versus gold (z-score of the log premium)

  python run_paxg_gold.py CACHE_DIR XAU_ZIP_DIR OUT_JSON
"""
import glob
import io
import json
import sys
import zipfile

import numpy as np

from engine import Market, daily_mtm, rstd, shift, simulate, sma, stats
from strategies_crypto import grid

FEE, SLIP = 0.0010, 0.00015
START, SPLIT = "2025-12-12", "2026-07-01"


def load_xau(zip_dir):
    parts = []
    for path in sorted(glob.glob(f"{zip_dir}/XAUUSDT-1m-*.zip")):
        with zipfile.ZipFile(path) as z:
            txt = z.read(z.namelist()[0]).decode()
        if txt[:1].isalpha():
            txt = txt.split("\n", 1)[1]
        parts.append(np.loadtxt(io.StringIO(txt), delimiter=",", usecols=(0, 4), ndmin=2))
    a = np.concatenate(parts)
    ts = np.where(a[:, 0] > 1e14, a[:, 0] / 1e6, a[:, 0] / 1e3).astype(np.int64)
    o = np.argsort(ts)
    return ts[o], a[o, 1]


def leadlag(m, x, n, k, hold):
    lx, lp = np.log(x), np.log(m.c)
    rx, rp = lx - shift(lx, n), lp - shift(lp, n)
    sd = rstd(np.diff(lx, prepend=lx[0]), 1440) * np.sqrt(n)
    entry = (rx > k * sd) & (rp < 0.5 * rx)
    return dict(entry=entry, stop=None, target=None, exit=None, max_hold=hold)


def premium(m, x, z0, win):
    prem = np.log(m.c) - np.log(x)
    mu, sd = sma(prem, win), rstd(prem, win)
    z = (prem - mu) / np.maximum(sd, 1e-9)
    entry = (z < -z0) & (shift(z) >= -z0)
    return dict(entry=entry, stop=m.c * (1 - 0.01), target=None, exit=z >= 0, max_hold=720)


STRATS = {
    "Gold-leads-PAXG catch-up": (leadlag, grid(n=[1, 3, 5], k=[2.0, 3.0, 4.0], hold=[5, 15, 60]), "1m"),
    "PAXG-vs-gold premium reversion": (premium, grid(z0=[2.0, 3.0, 4.0], win=[240, 1440]), "1m"),
}

if __name__ == "__main__":
    cache, xdir, out = sys.argv[1:4]
    m = Market(f"{cache}/PAXGUSDT.npz", start=START)
    xts, xc = load_xau(xdir)
    idx = np.clip(np.searchsorted(xts, m.ts, side="right") - 1, 0, len(xts) - 1)
    x = xc[idx]
    stale = (m.ts - xts[idx]) > 120  # reference older than two minutes -> no signal
    split_day = int((np.datetime64(SPLIT, "s").astype(np.int64) - m.ts[0]) // 86400)
    cost = FEE + SLIP
    res = []
    for name, (fn, params, tf) in STRATS.items():
        rows = []
        for p in params:
            sp = fn(m, x, **p)
            sp["entry"] = sp["entry"] & ~stale
            tr = simulate(m.o, m.h, m.l, m.c, sp["entry"], sp["stop"], sp["target"], sp["max_hold"], sp["exit"])
            day = m.day[tr["ext"]] if len(tr["ext"]) else np.zeros(0, int)
            ev = {}
            for c_label, c in (("net", cost), ("zero_fee", SLIP)):
                r = tr["xpx"] * (1 - c) / (tr["epx"] * (1 + c)) - 1
                g = tr["xpx"] / tr["epx"] - 1
                full = daily_mtm(tr, c, c, m.day_close, m.day, m.n_days)  # marked to market each UTC day
                for seg, sel, sl in (("is", day < split_day, slice(0, split_day)),
                                     ("oos", day >= split_day, slice(split_day, m.n_days))):
                    s = stats(full[sl], r[sel], (tr["ext"] - tr["ent"])[sel])
                    s["gross_trade"] = float(g[sel].mean()) if sel.any() else 0.0
                    ev[(c_label, seg)] = s
            rows.append((p, ev))
        best = max(rows, key=lambda r: r[1][("net", "is")]["mean_daily"])
        p, ev = best
        res.append(dict(name=name, tf=tf, n_params=len(params), chosen=p, is_=ev[("net", "is")], oos=ev[("net", "oos")],
                        alt=dict(zero_fee=dict(oos_mean_daily=ev[("zero_fee", "oos")]["mean_daily"],
                                               is_mean_daily=ev[("zero_fee", "is")]["mean_daily"])),
                        hindsight=dict(oos_mean_daily=max(r[1][("net", "oos")]["mean_daily"] for r in rows)),
                        all=[dict(params=r[0], is_mean=r[1][("net", "is")]["mean_daily"],
                                  oos_mean=r[1][("net", "oos")]["mean_daily"], oos_trades=r[1][("net", "oos")].get("trades", 0),
                                  oos_gross_trade=r[1][("net", "oos")]["gross_trade"],
                                  oos_zero_fee=r[1][("zero_fee", "oos")]["mean_daily"]) for r in rows]))
        o = ev[("net", "oos")]
        print(f"{name}: chosen {p} OOS {o['mean_daily'] * 100:+.4f}%/d trades {o.get('trades', 0)} "
              f"gross/trade {o['gross_trade'] * 1e4:+.2f}bps (IS {ev[('net', 'is')]['mean_daily'] * 100:+.4f}%/d) "
              f"zero-fee OOS {ev[('zero_fee', 'oos')]['mean_daily'] * 100:+.4f}%/d")
        for r in rows:
            print("   ", r[0], "IS %+.4f OOS %+.4f trades %d gross %+.2fbps zeroFeeOOS %+.4f" % (
                r[1][("net", "is")]["mean_daily"] * 100, r[1][("net", "oos")]["mean_daily"] * 100,
                r[1][("net", "oos")].get("trades", 0), r[1][("net", "oos")]["gross_trade"] * 1e4,
                r[1][("zero_fee", "oos")]["mean_daily"] * 100))
    # how tightly does PAXG track the reference?
    prem = np.log(m.c) - np.log(x)
    ok = ~stale
    lag = {k: float(np.corrcoef((np.log(x) - shift(np.log(x), 1))[ok][k + 2:-k - 2] if k == 0 else
                                (np.log(x) - shift(np.log(x), 1))[2:-k],
                                (np.log(m.c) - shift(np.log(m.c), 1))[2:-k] if k == 0 else
                                (np.log(m.c) - shift(np.log(m.c), 1))[2 + k:])[0, 1]) for k in (1, 2, 3, 5)}
    meta = dict(start=START, split=SPLIT, end=str(np.datetime64(int(m.ts[-1]), "s")), is_days=split_day,
                oos_days=m.n_days - split_day, premium_sd_bps=float(np.nanstd(prem[ok]) * 1e4),
                premium_abs_p50_bps=float(np.nanmedian(np.abs(prem[ok] - np.nanmedian(prem[ok]))) * 1e4),
                corr_gold_ret_leads_paxg_by_minutes=lag, stale_share=float(stale.mean()))
    print(meta)
    json.dump(dict(meta=meta, results=res), open(out, "w"), indent=1, default=float)
