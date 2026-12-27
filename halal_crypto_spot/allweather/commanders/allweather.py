"""THE WHOLE SYSTEM: the table (commanders/table.py) run by four traders whose clocks start 0, 1, 2 and 3 hours apart, each with a quarter of the money. The weight of the account is the average of the four.
Why: with one clock the result depends on the lucky hour at which 4-hour bars happen to start. Four clocks give the ordinary result instead of the luckiest one, and positions are built and closed in up to four steps an hour apart. Added after the audit, before anything after 2020 was opened; no trading number was changed."""
import pandas as pd, lib
from commanders import table
CLOCKS = (0, 1, 2, 3)
def on_clocks(f, D): return pd.Series(sum(f(lib.Shift(D, k)).to_numpy() for k in CLOCKS) / len(CLOCKS), D.bars("5min").index)
def weights(D): return on_clocks(table.weights, D)
