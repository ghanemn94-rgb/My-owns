"""The cash account of the second hybrid = hybrid/account.py line by line, with ONE new ability: budgets may overlap.   import account2 as A2; q = A2.run(D, trades, W, ...)      same arguments and result as account.run
Every budget is a ceiling between 0 and 1 of equity; their SUM may be above 1. What limits a purchase is still the cash that is really there at that clock time, so nothing is borrowed: a style that rarely trades (scalping: about 25 mornings a year) no longer keeps money away from the others all year.
Who comes first gets the money: by clock slot, inside one slot in the order of the dict `trades` (put the overnight style last: it takes what is left when idle=1).
All other rules are the old ones: settlement T+1, same-day round trips only with settled money, no reuse inside one auction, 1% of dollar volume, cap per name over all styles, $500 minimum, idle cash earns 0.
settle = None | 'T+1' | 'then': see below (stricter accounts: money of a sale may not buy anything before it has settled).
The function is made from the source of account.run with a few lines changed, so that it cannot drift away from the tested original (test_hybrid2.py compares both on real trades)."""
import os, sys, inspect; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import pandas as pd, lab as B; B.AUC.update(moo=1., moc=.5); A = B.A;                                          # auction costs of execution.py, also when that file was not imported
COLS, SLOT, stats, show = A.COLS, A.SLOT, A.stats, A.show
_s = inspect.getsource(A.run); _a = "(W.sum(1) <= 1 + 1e-6).all(), 'weights must be >= 0 and sum to at most 1'"; assert _s.count(_a) == 1
_s = _s.replace(_a, "(W <= 1 + 1e-6).all(), 'every weight must lie between 0 and 1'")
for _x, _y in (("drop=None, log=False):", "drop=None, log=False, settle=None):"),                                          # settle=None: T+1, money of a sale may buy an overnight holding the same day (the rule of today); 'T+1': purchases with settled money only; 'then': the same with the settlement of the time (T+3 to 2017-09-04, T+2 to 2024-05-27, T+1)
               ("settled = cash0; uns = 0.;", "due = {}; settled = cash0; uns = 0.;"),
               ("settled += uns; uns = 0.;", "due[t - 1 + (lag(d[t - 1], settle) if t > a else 1)] = due.get(t - 1 + (lag(d[t - 1], settle) if t > a else 1), 0.) + uns; settled += due.pop(t, 0.); uns = 0.;"),
               ("uns - (g6 if s == 7 else 0.)", "(uns - (g6 if s == 7 else 0.) if settle is None else 0.)"),
               ("u = min(uns, c); uns -= u; settled -= c - u; uns_ -= u;", "u = min(uns_, c); uns -= u; settled -= c - u; uns_ -= u;"),
               ("E = settled + uns + v.sum()", "E = settled + uns + sum(due.values()) + v.sum()")): assert _s.count(_x) == 1, _x; _s = _s.replace(_x, _y)
def lag(day, settle): return 1 if settle != 'then' or day >= pd.Timestamp('2024-05-28') else 2 if day >= pd.Timestamp('2017-09-05') else 3
_g = dict(A.__dict__, lag=lag); exec(compile(_s, 'account2.run', 'exec'), _g); run = _g['run']
