"""Writes FROZEN_BTC.json: the chosen candidates, code hashes, design numbers and the success rules, all fixed before any locked sample is opened."""
import json, hashlib, importlib, lib
C = ["trend", "intraday", "swing"]; h = lambda p: hashlib.sha256((lib.HERE / p).read_bytes()).hexdigest(); D = {}
for n in C + ["ml"]: m = importlib.import_module("cands." + n); w = m.position(lambda f: lib.bars(f)); assert lib.prefix_test(m.position); D[n] = {**lib.stats(lib.run(w, m.FREQ, cost=m.COST)), "net_2x_cost": round(lib.geo(lib.run(w, m.FREQ, cost=2 * m.COST)), 4)}; print(n, D[n])
D["Hold BTC"], D["BTC > SMA50"] = lib.stats(lib.hold_btc()), lib.stats(lib.sma50())
json.dump(dict(candidates=C, design="Binance BTCUSDT 2017-08-17..2020-12-31", design_results=D,
    selection="Five families were searched by separate agents on design data only (478 + 659 + 1219 + 562 + 1103 = 4021 configurations). Chosen: the three highest design returns among those that passed the audit. Not chosen: liquidity (failed 2020; audit found the fills too generous), ml (lowest return, behaves like the trend rule).",
    target="PRIMARY: at least 0.30% net per day (geometric) at base cost in BOTH 2022-2026 and 2024-2026. Anything less is NOT MET.",
    secondary=["On 2012-2017 (never used in this project): does the rule beat buy & hold and BTC > SMA50 in return, and in drawdown? A return above 0.30% there does not count as meeting the target, because holding Bitcoin through that rise may itself exceed it. 2014-2017 is weighted more than 2012-2013, when the market was thin.",
               "December 2026 (never used) is reported but is too short to prove anything."],
    prior_use="2021-2026 Bitcoin prices were already used by one daily study and six scalping tests in this repository, so that window is not fresh. 2012-2017 and December 2026 were not used. The author knows the general history of Bitcoin in all periods; the design agents were told not to use it.",
    expectation="No candidate reached 0.30% even on the design data (best 0.227%). The designers expected 0.05% to 0.20% on locked data.",
    rules="One run of exam.py. No parameter changes afterwards.", sha256={p: h(p) for p in ["lib.py", "exam.py"] + [f"cands/{n}.py" for n in C + ["ml", "liquidity"]]}), open(lib.HERE / "FROZEN_BTC.json", "w"), indent=1, default=float)
