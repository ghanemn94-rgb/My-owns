"""AUDIT: is 'no choice among these events and holding times reaches 0.30%' true? Upper bound: every winning event gets the full account at once (as if cash were never tied up), sold at its best holding time, sales without volume cap, cost paid."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd, mysim as S
E = S.events(); E = E[(E.ts >= "2018") & (E.stamp_late == False)]
def bound(E, fill, holds, part=.05, any_minute=None):
    ev = []
    for e in E.to_dict("records"):
        tp = S.Tape(e["event_id"]); f = S.first_full_minute(e["ts"]); k = (tp.t >= f) & (tp.t < f + fill) & (tp.bv > 0) & (tp.qv > 0)
        if not k.any(): continue
        px = tp.qv[k] / tp.bv[k]; cap = part * tp.qv[k]; j0 = tp.t[k][-1]; v = tp.bv > 0; vw = np.where(v, tp.qv / np.where(v, tp.bv, 1), np.nan)
        if any_minute: z = (tp.t > j0) & (tp.t <= f + any_minute) & v; best = np.nanmax(vw[z]) if z.any() else np.nan; last = f
        else:
            x = []
            for h in holds: i = np.searchsorted(tp.t, max(f + h, j0 + 1)); x.append(vw[i] if i < len(tp.t) else np.nan)
            best = np.nanmax(x) if np.isfinite(x).any() else np.nan
        gain = np.maximum(best * (1 - .002) / (px * (1 + .002)) - 1, 0) if np.isfinite(best) else np.zeros(len(px)); ev.append((f, cap, gain))
    ev.sort(key=lambda x: x[0]); eq = 5e4
    for f, cap, gain in ev:
        left = eq; p = 0.0
        for i in np.argsort(-gain): x = min(left, cap[i]); left -= x; p += x * gain[i]
        eq += p
    return round(100 * ((eq / 5e4) ** (1 / 2557) - 1), 4), round(eq)
K = E.kind != "delisting"
for fill in (1, 5, 30): print("fill", fill, "min | best of 7 holds", bound(E[K], fill, [5, 15, 60, 240, 1440, 4320, 10080]), "| best minute within 7 days", bound(E[K], fill, None, any_minute=10080))
print("listings and first won markets only, fill 5:", bound(E[(E.kind == "new_spot") | (E.subkind == "krw_market")], 5, [5, 15, 60, 240, 1440, 4320, 10080]))
