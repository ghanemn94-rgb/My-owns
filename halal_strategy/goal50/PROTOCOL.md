# Goal
The user wants 50% a year (CAGR) from a rules-based, unlevered, long-only strategy. Find rules that genuinely raise the EXPECTED return. A frank "nothing robust found" is a good answer; a lucky number is a bad one.

# Hard rules (not negotiable, set by the user)
- Spot, long-only. No shorts, leverage/margin, futures, options, leveraged/inverse funds, interest, staking. Gross exposure never above 100% of equity.
- No gold (GLD, PAXG). No meme coins. No DeFi-lending coins (AAVE, COMP, MKR, CRV, UNI is a DEX...: skip anything lending). Stocks only where `sharia.pkl["ok"]` is True that day and the name is an index member that day.
- Decide on the close of day t, trade at the OPEN of t+1. Nothing after close t may influence that decision.
- Costs per side: 0.03% stocks/ETFs/sukuk, 0.15% crypto. Cash earns 0%.
- Few, simple rules. Every parameter must have an economic reason.

# Data and the seal
- `export HALAL_DATA=<LAB>/design OMP_NUM_THREADS=1`. It holds data up to 2020-12-31 ONLY. 2021-2026 is a holdout that the judge opens once, after you freeze.
- Do NOT look for, open or download anything dated 2021 or later, and do not read the repo's REPORT.md, results/, final.py, plan.py, extra.py, improve.py, robustness.py or `scratchpad/data`: they contain holdout results. You surely know roughly what markets did in 2021-2026; do not design rules or pick coins/stocks from that knowledge, and say so if a choice might be influenced by it.
- Files: panel.pkl (dict: open, close = total-return adjusted, px, dvol, member), sharia.pkl (ok, debt, cash, inc, cik), bench_close/open.pkl (SPY, SPSK from 2019-12-30, SPUS, HLAL), crypto.pkl (dict: close, open; the user's coins), crypto_pit/ (~100 coins incl. ones that later died), sec/<cik>.parquet (XBRL facts with `filed` dates: usable the day AFTER `filed`).
- `<LAB>/lib` has the existing engines: engine_stocks.py (SP, StockData, run), engine_crypto.py (CP, D1, CryptoData, run), universe.py (crypto("user"|"pit"), halal_index). Read them first. You may import them or write your own engine in your track folder. Do not modify lib/.
- The design window is extreme: BTC went from about $1k to $29k, so EVERY crypto rule clears 50% there. Clearing 50% on design proves nothing. Judge a change by whether it beats the baseline V1 (tracks/_baseline) in the user AND the pit universe, across neighbouring parameters, in most calendar years, with 2x costs and +1 day delay.

# Deliverable
`<your track folder>/strat.py` exposing `build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0) -> pd.Series`: NAV starting at 1.0 on the last date before `start`, daily index. draw=0 is your frozen rule; draw>=1 is a neighbour with every numeric parameter jittered about ±20% using np.random.default_rng(draw). It must work unchanged when HALAL_DATA points to a folder with the same files running to 2026 (do not hard-code dates or coin names other than BTC/ETH). delay=1 means one more day of execution lag. Cache data loading.
Check with `python3 <LAB>/evaluate.py <your track folder>` (takes seconds to a few minutes; keep one process, the machine has 4 cores shared by 4 researchers).
Write scratch files only in your track folder. No git commands. No network.
