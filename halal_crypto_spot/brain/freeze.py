"""Writes FROZEN_BRAIN.json: the system, code hashes, design numbers and the success rules, all fixed before anything after 2020 is opened for this system."""
import json, hashlib, importlib, lib, pandas as pd
import exam
h = lambda p: hashlib.sha256((lib.HERE / p).read_bytes()).hexdigest(); D = lib.Data(); E = lib.all_experts(D); B = ["council", "online", "meta", "regime"]; R = {}
for n in B:
    m = importlib.import_module("brains." + n); c = lib.DAILY if m.DECIDE == "1D" else lib.BRIEF; w = m.weights(D, E.copy()); r = lib.run(w, D, c); R[n] = {**lib.stats(r), "net_2018_2020": round(float(lib.geo(r["2018":"2020"])), 4), "net_2x_cost": round(float(lib.geo(lib.run(w, D, 2 * c)["2014":"2020"])), 4), "exposure": round(float(w["2014":"2020"].mean()), 3)}; print(n, R[n])
R["Hold BTC"], R["BTC > SMA50"] = lib.stats(lib.hold(D)), lib.stats(lib.sma50(D))
files = ["lib.py", "exam.py", "feeds.py"] + sorted(str(p.relative_to(lib.HERE)) for d in ("experts", "brains") for p in (lib.HERE / d).glob("*.py"))
json.dump(dict(primary="council", brains=B, experts=list(E.columns), design="Bitcoin 2012-01-01..2020-12-31 (Bitstamp, then Binance from 2017-08-17). Expert rules chosen on 2014-2017 and scored once on 2018-2020. Brain settings chosen on 2014-2019; 2020 looked at once by each brain's author for at most two finalists.",
    design_results=R,
    selection="705 expert configurations (trend 195, reversal 301, information 113, learners 96) and 1108 brain configurations (online 363, meta 588, regime 157), all on design data. No expert was removed after its 2018-2020 score. The primary system is the plain average of the three brains, fixed before anything after 2020 was opened, so that no brain can be picked afterwards.",
    candidates="ONE candidate: the council. The three brains inside it are reported to explain the result; if one of them does better than the council that is hindsight, not success.",
    target="PRIMARY: council at least 0.30% net per day (geometric) at base cost (0.20% per side) in BOTH 2022-2026 and 2024-2026. Anything less is NOT MET.",
    secondary=["Does the council beat BTC > SMA50 and buy & hold, in return and in drawdown?", "Is the learning worth anything: does the council beat the two simple rivals (all in when the plain average of experts is above 0.3; equal trust with the same sizing)?"],
    prior_use="This is the ninth time 2021-2026 Bitcoin prices are used in this repository (one daily study, six scalping tests, one Bitcoin-only test). The window is not fresh. The rules here were not fitted to it, but the author knows Bitcoin's general history and knew the earlier results. Only prices after 2026-12-23 are truly new; paper/ledger.csv is meant for those.",
    audit="Two separate auditors: no lookahead (23 cut dates, 9 noise replacements, null test with random signs gives about zero), and an independent rebuild from the written rules gave the same results. Known limits: the learned trust adds little over equal trust; the design figures sit at the favourable end (with tiny price noise they fall by about 0.015 per day).",
    expectation="Not expected to reach 0.30%. No brain did so even on the design years. Expected on 2022-2026: 0.05% to 0.15% per day.",
    rules="One run of exam.py. No parameter changes afterwards.", sha256={p: h(p) for p in files}), open(lib.HERE / "FROZEN_BRAIN.json", "w"), indent=1, default=float)
