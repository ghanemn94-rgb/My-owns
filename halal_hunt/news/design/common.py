"""Shared helpers of the design scripts: the event table, one-line result print, order table with equal defaults. Order of runs: table.py, features.py, then any other script."""
import sys; import pathlib; sys.path[:0]=[str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[2])]
from study import *
from news.lib import *
import warnings; warnings.filterwarnings('ignore')
def line(name,o):
    s=o['stats']; t=o['trades']; ok=t[t.status=='ok'] if len(t) else t; print(f"{name:55s} day {s['per_day_pct']:.3f} dd {s['max_drawdown_pct']:.0f} n {s['trades']} fill {s['filled_share']:.2f} avg {s['mean_ret_pct']:.1f} med {s['median_ret_pct']:.1f} worst {100*ok.ret.min():.0f} final {s['final']:.0f}")
def mk(M,**k): 
    d=M[['event_id','ts']].copy(); d['weight']=1.0; d['extra_cost']=np.where(M.quote=='BTC',.002,0.0)
    for a,b in k.items(): d[a]=b
    return d
