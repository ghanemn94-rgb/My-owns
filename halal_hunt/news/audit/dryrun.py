"""AUDIT: can candidates.py run unchanged on the sealed set?
1  synthetic: design events and bars of 2021-2022 moved forward by 1461 days into a scratch folder <scratch>/_sealed; lib.ROOT points there, so the real sealed folder is never opened. The result must equal the same trades in design time.
2  structure of the real sealed files: columns, types, row counts, presence and finiteness of bars. No return, price or outcome is computed or printed."""
import os, sys, pathlib, shutil; H = pathlib.Path(__file__).resolve().parent; sys.path[:0] = [str(H.parents[1]), str(H)]
import numpy as np, pandas as pd
from news import lib as L, candidates as C
import mysim as S
real = L.ROOT; syn = pathlib.Path("/tmp/claude-0/s/746854440310/scratchpad/audit-N/syn"); shutil.rmtree(syn, ignore_errors=True); (syn / "_sealed" / "bars").mkdir(parents=True); SH = pd.Timedelta(days=1461)
E = pd.read_pickle(real / "events.pkl"); E = E[(E.ts >= "2021-01-01") & (E.ts < "2022-12-15")].copy(); base = {n: C.run(n, start="2021-01-01", end="2022-12-26") for n in C.CANDIDATES}
F = E.copy(); F["event_id"] = "SYN_" + F.event_id
for c in ("ts", "trade_start", "fill_minute", "ts_market_live", "first_bar", "last_bar"): F[c] = F[c] + SH
F.to_pickle(syn / "_sealed" / "events.pkl")
for i in E[E.usable].event_id: z = np.load(real / "bars" / f"{i}.npz"); np.savez(syn / "_sealed" / "bars" / f"SYN_{i}.npz", t=z["t"] + 1461 * 1440, a=z["a"])
try: C.run("N1_binance_listing", sealed=True); print("SEAL BROKEN")
except PermissionError as e: print("1 without the unlock: refused:", e)
L.ROOT = syn; assert not str(L._dir(False)).startswith(str(real)); os.environ["HUNT_UNLOCK"] = "1"
for n in C.CANDIDATES:
    o = C.run(n, sealed=True, start="2025-01-01", end="2026-12-26"); b = base[n]; print("1 synthetic", n, "trades", o["stats"]["trades"], "vs", b["stats"]["trades"], "| final value equal:", np.isclose(o["stats"]["final"], b["stats"]["final"]), "| days", o["stats"]["days"], "| last day", o["equity"].index[-1].date())
empty = F.iloc[:0]; empty.to_pickle(syn / "_sealed" / "events.pkl")
for n in C.CANDIDATES:
    try: o = C.run(n, sealed=True, start="2025-01-01", end="2026-12-26"); print("1 no event at all:", n, "runs, trades", o["stats"]["trades"])
    except Exception as e: print("1 no event at all:", n, "FAILS", repr(e))
G = F[~((F.exchange == "Binance") & (F.kind == "new_spot"))]; G.to_pickle(syn / "_sealed" / "events.pkl")
for n in C.CANDIDATES:
    try: o = C.run(n, sealed=True, start="2025-01-01", end="2026-12-26"); print("1 no Binance listing:", n, "runs, trades", o["stats"]["trades"])
    except Exception as e: print("1 no Binance listing:", n, "FAILS", repr(e))
del os.environ["HUNT_UNLOCK"]; L.ROOT = real
# ---- 2 structure only
D = pd.read_pickle(real / "events.pkl"); X = pd.read_pickle(real / "_sealed" / "events.pkl"); print("2 same columns:", list(D.columns) == list(X.columns), "| type differences:", {c: (str(D[c].dtype), str(X[c].dtype)) for c in D if D[c].dtype != X[c].dtype}); print("2 rows", len(X), "usable", int(X.usable.sum()), "stamps", X.ts.min().date(), "to", X.ts.max().date())
U = X[X.usable]; n1 = U[(U.exchange == "Binance") & (U.kind == "new_spot") & ~U.stamp_late]; l2 = U[U.exchange.isin(["Coinbase", "Upbit", "Bithumb"]) & ((U.kind == "new_spot") | ((U.kind == "new_pair") & (U.subkind == "krw_market"))) & ~U.stamp_late & (U.quote == "USD")]; print("2 rows that rule N1 can look at, by year:", n1.groupby(n1.ts.dt.year).size().to_dict(), "| with a printed opening", int(n1.trade_start.notna().sum()), "| before the +10-day end of data", int((n1.ts < "2026-12-16").sum())); print("2 rows that leg 2 can look at, by year:", l2.groupby(l2.ts.dt.year).size().to_dict())
miss = 0; nonfin = 0; short = 0; unsorted = 0
for e in pd.concat([n1, l2]).itertuples():
    p = real / "_sealed" / "bars" / f"{e.event_id}.npz"
    if not p.exists(): miss += 1; continue
    z = np.load(p); nonfin += int((~np.isfinite(z["a"])).sum()); unsorted += int((np.diff(z["t"]) <= 0).any()); short += int(z["t"][-1] < S.first_full_minute(e.ts) + 1440)
print("2 bar files missing", miss, "non-finite numbers", nonfin, "unsorted", unsorted, "ending less than a day after the entry minute", short)
