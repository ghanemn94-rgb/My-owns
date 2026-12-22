import numpy as np, pandas as pd
def stats(nav, ann=252):
    r = nav.pct_change().dropna(); y = (nav.index[-1] - nav.index[0]).days / 365.25; dd = (nav / nav.cummax() - 1).min(); g = (nav.iloc[-1] / nav.iloc[0]) ** (1 / y) - 1
    return dict(CAGR=g, Final=nav.iloc[-1], MaxDD=dd, Sharpe=r.mean() / r.std() * ann ** .5 if r.std() > 0 else np.nan, Calmar=g / -dd if dd < 0 else np.nan)
def fmt(d): return f"CAGR {d['CAGR']*100:6.1f}%  Final ${d['Final']:>10,.0f}  MaxDD {d['MaxDD']*100:6.1f}%  Sharpe {d['Sharpe']:5.2f}  Calmar {d['Calmar']:5.2f}"
def yearly(nav): 
    e = nav.groupby(nav.index.year).last(); return (e / e.shift().fillna(nav.iloc[0]) - 1)
