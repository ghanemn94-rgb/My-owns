import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd, mysim as S
E = S.events(); O = S.rule_leg2(E); O = [o for o in O if o["m0"] >= S.mins("2018-01-01")]; X = E.set_index("event_id"); D = pd.read_pickle("/tmp/claude-0/s/746854440310/scratchpad/audit-N/N2_listing_plus_strong_reaction.pkl").set_index("event_id")
for o in O:
    e = X.loc[o["id"]]; tp = S.Tape(o["id"]); s = pd.Timestamp(e["ts"]).as_unit("ns").value // (60 * 10 ** 9); p0 = tp.close(s - 1); q = lambda a, b: tp.qv[(tp.t >= a) & (tp.t < b)].sum(); base = q(s - 1440, s) / 1440
    ch = [f"{100 * (tp.close(s + k) / p0 - 1):5.1f}" for k in range(-5, 9)]; vol = [f"{q(s + k, s + k + 1) / max(base, 1):5.0f}" for k in range(-5, 9)]; d = D.loc[o["id"]]
    print(f"{e.exchange[:4]} {e.coin:6s} {str(e['ts'])[:19]} {e.subkind[:14]:14s} {e.source[:14]:14s} {e.venue:9s} fl[{e['flags']}] same {e.same_ratio:.3f} ret {100 * d.ret:6.1f}% pnl {d.pnl:8.0f}"); print("      price% " + " ".join(ch) + "  vol x " + " ".join(vol))
