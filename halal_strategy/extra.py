"""Last checks: broker minimum commission per order, and the improved portfolio on the survivorship-free coin list."""
import warnings; warnings.filterwarnings("ignore")
from final import *
DS, DC = ES.StockData(), EC.CryptoData(); a, b = B
r = ES.run(DS, a, b, detail=True); print("baseline check", fmt(stats(r["nav"])), "| trims in both periods:", (r["fills"].side == "trim").sum(), (ES.run(DS, *A, detail=True)["fills"].side == "trim").sum())
print("-- flat minimum per stock order, test period (sleeve alone, real dollar size)")
for mf in (0, .945, 1.89):
    for n, p, cap in (("K=6  on $25,000", ES.SP(), 25000), ("K=12 on $25,000", S12, 25000), ("K=12 on $12,500", S12, 12500), ("K=8  on $12,500", ES.SP(K=8, rank_out=16), 12500)):
        q = ES.run(DS, a, b, ES.replace(p, min_fee=mf), cap=cap, detail=True); print(f"   ${mf:5.3f} {n}: {fmt(stats(q['nav']))} orders {len(q['fills'])} fees ${q['costs']:.0f}")
print("-- improved portfolio incl. $1.89 minimum:"); c = EC.run(DC, a, b); s = ES.run(DS, a, b, ES.replace(S12, min_fee=1.89), cap=12500); print("  ", fmt(stats(mix([s, etf(DS, "SPUS", a, b), c], [.25, .25, .5], 6, [FS, FS, FC]), 365)))
s = ES.run(DS, a, b, ES.SP(min_fee=1.89)); print("   original 6m:", fmt(stats(mix([s, c], [.5, .5], 6, [FS, FC]), 365)))
DP = R.pit_data(); per = (a, "2026-11-30"); s6, s12, h = ES.run(DS, *per), ES.run(DS, *per, S12), etf(DS, "SPUS", *per)
for nm, cp in (("V1", EC.CP()), ("D1", EC.D1)):
    for ds, D in (("user's 19", DC), ("survivorship-free", DP)):
        v = EC.run(D, *per, cp)
        for n, q in (("original unlinked", mix([s6, v], [.5, .5], 0, [FS, FC])), ("original 6m", mix([s6, v], [.5, .5], 6, [FS, FC])), ("improved 50%", mix([s12, h, v], [.25, .25, .5], 6, [FS, FS, FC])), ("improved 40%", mix([s12, h, v], [.3, .3, .4], 6, [FS, FS, FC]))):
            print(f"{nm} {ds:18s} {n:18s} {fmt(stats(q, 365))} | from 2022: {stats(sub(q, '2022-01-01'), 365)['CAGR']*100:.1f}% / {stats(sub(q, '2022-01-01'), 365)['MaxDD']*100:.1f}% | from 2024: {stats(sub(q, '2024-01-01'), 365)['CAGR']*100:.1f}%")
