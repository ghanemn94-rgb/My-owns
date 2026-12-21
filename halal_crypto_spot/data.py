"""Build the daily panel and serve it through an out-of-sample LOCK."""
import json, pathlib, subprocess
import numpy as np, pandas as pd
from universe import CATEGORY

ROOT = pathlib.Path(__file__).parent; RAW = ROOT / "data" / "raw"; PANEL = ROOT / "data" / "panel_1d.parquet"
IS_END = "2020-12-31"; COLS = ["open", "high", "low", "close", "qvol"]


def _b(sym): return pd.read_parquet(RAW / "binance_1d" / f"{sym}USDT.parquet")
def _cm(a):
    c = pd.read_parquet(RAW / "legacy" / f"cm_{a}.parquet").close.astype(float); c.index = pd.to_datetime(c.index).tz_localize(None).normalize()
    o = c.shift().fillna(c)                       # close-only source: next open := previous close
    return pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c, "qvol": np.nan})
def _leg(f): return pd.read_parquet(RAW / "legacy" / f"{f}.parquet")
def _polo(a, btc):
    d = _leg(f"polo_{a}_BTC").copy(); b = btc.reindex(d.index)
    for c in ("open", "high", "low"): d[c] *= b.open if c == "open" else b.close
    d["close"] *= b.close; d["qvol"] *= b.close
    d["high"] = d[["open", "high", "close"]].max(axis=1); d["low"] = d[["open", "low", "close"]].min(axis=1)
    return d.dropna()
def _join(old, new): return pd.concat([old[old.index < new.index[0]], new])


def build():
    P = {}
    P["BTC"] = _join(_leg("coinbase_BTC-USD"), _b("BTC")); btc = P["BTC"]
    have = {p.name[:-12] for p in (RAW / "binance_1d").glob("*USDT.parquet")}
    for a in CATEGORY:
        if a in ("BTC", "LUNA", "LUNA_OLD", "BCH", "VTC", "MAID", "GNT"): continue
        if a in have: P[a] = _b(a)
    luna = _b("LUNA"); P["LUNA_OLD"] = luna[:"2022-05-13"]; P["LUNA"] = luna["2022-05-31":]     # ticker reuse
    P["VEN"] = P["VEN"][:"2018-07-31"]
    for a, cut in {"STRAX": "2024-03-28", "VIDT": "2022-11-09"}.items():                          # redenominations 1:10
        d = P[a]; k = d[cut:].open.iloc[0] / d[:cut].close.iloc[-2]; f = 0.1; assert abs(k / f - 1) < .25, (a, k)
        d.loc[d.index < cut, ["open", "high", "low", "close"]] *= f
    P["BCH"] = pd.concat([_b("BCC")[:"2018-11-15"], _b("BCHABC")["2018-11-16":], _b("BCH")])
    P["BCH"] = P["BCH"][~P["BCH"].index.duplicated(keep="last")]
    # pre-Binance history
    P["ETH"] = _join(_leg("coinbase_ETH-USD"), P["ETH"]); P["LTC"] = _join(_leg("coinbase_LTC-USD"), P["LTC"])
    for a in ("XRP", "XLM", "ETC"): P[a] = _join(_polo(a, btc), P[a])
    P["BCH"] = _join(_cm("BCH"), P["BCH"])
    P["NEO"] = _join(_leg("bitfinex_tNEOUSD"), P["NEO"]); P["IOTA"] = _join(_leg("bitfinex_tIOTUSD"), P["IOTA"])
    P["EOS"] = _join(_leg("bitfinex_tEOSUSD"), P["EOS"])
    P["LINK"] = _join(_cm("LINK"), P["LINK"]); P["ADA"] = _join(_cm("ADA"), P["ADA"])
    for a in ("VTC", "MAID", "GNT"): P[a] = _cm(a)[:"2018-12-31"]                                   # faded coins, never on Binance USDT
    P["XEM"] = _cm("XEM")[:"2018-12-31"] if "XEM" not in P else pd.concat([_cm("XEM")[:"2018-12-31"], P["XEM"]])
    P["DGB"] = pd.concat([_cm("DGB")[:"2018-12-31"], P["DGB"]])
    out = []
    for a, d in P.items():
        d = d[["open", "high", "low", "close", "qvol"]].astype(float).sort_index(); d = d[~d.index.duplicated(keep="last")]["2015-01-01":]
        assert (d[["open", "high", "low", "close"]] > 0).all().all(), a
        d.columns = pd.MultiIndex.from_product([[a], COLS]); out.append(d)
    X = pd.concat(out, axis=1).sort_index(); X = X.reindex(pd.date_range(X.index[0], X.index[-1]))
    X.columns = [f"{a}|{c}" for a, c in X.columns]; X.astype("float64").to_parquet(PANEL, compression="zstd"); return X


def _unlocked():
    """OOS opens only when FROZEN.json AND strategies.py/engine.py/data.py are committed and unmodified."""
    if not (ROOT / "FROZEN.json").exists(): return False
    files = ["FROZEN.json", "strategies.py", "engine.py", "data.py", "universe.py"]
    g = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True).stdout
    return all(f in g("ls-files").split() for f in files) and g("status", "--porcelain", "--", *files).strip() == ""


def load(end=IS_END):
    """dict of DataFrames open/high/low/close/qvol (dates x coins). Anything after 2020 is refused until frozen."""
    if pd.Timestamp(end) > pd.Timestamp(IS_END) and not _unlocked():
        raise PermissionError("OUT-OF-SAMPLE LOCKED: commit FROZEN.json and the frozen code first")
    X = pd.read_parquet(PANEL)[:end].dropna(axis=1, how="all")
    names = list(dict.fromkeys(c.split("|")[0] for c in X.columns))
    names = ["BTC"] + sorted(n for n in names if n != "BTC")
    return {f: pd.DataFrame({n: X[f"{n}|{f}"] if f"{n}|{f}" in X else np.nan for n in names}, index=X.index) for f in COLS}


if __name__ == "__main__":
    X = build(); print(X.shape, PANEL.stat().st_size / 1e6, "MB")
    d = load(); h = d["close"].notna().cumsum()
    for y in ("2017-01-01", "2017-07-01", "2018-01-01", "2018-07-01", "2019-01-01", "2020-01-01", "2020-12-31"):
        n = h.loc[y]; e = n[(n >= 200) & d["close"].loc[y].notna()].index; print(y, len(e), " ".join(e[:45]))
    try: load("2026-12-20"); print("LOCK BROKEN")
    except PermissionError as e: print("lock ok:", e)
