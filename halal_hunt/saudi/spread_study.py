"""Spread estimates per share and year, design period only: tick/price, Corwin-Schultz (2012), Abdi-Ranaldo (2017).
All as % of price, FULL spread. Writes data/saudi/spreads.csv, prints a table by bucket of the median value traded."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
P = load_panel(); T, C = P.close.shape; ok = P.tradable & np.isfinite(P.ref); y = pd.DatetimeIndex(P.dates).year.values
sh = lambda x: np.vstack([np.full((1, C), np.nan), x[:-1]])
H, L, K = (np.where(ok, x, np.nan) for x in (P.high, P.low, P.close)); Kp, Hp, Lp = sh(K), sh(H), sh(L)
# Corwin-Schultz with the overnight correction, negative two-day values set to 0
adj = np.where(Kp > H, Kp - H, np.where(Kp < L, Kp - L, 0.)); H2, L2 = H + adj, L + adj
be = np.log(H2 / L2) ** 2 + np.log(Hp / Lp) ** 2; ga = np.log(np.fmax(H2, Hp) / np.fmin(L2, Lp)) ** 2; k = 3 - 2 * np.sqrt(2)
al = (np.sqrt(2 * be) - np.sqrt(be)) / k - np.sqrt(ga / k); cs = np.maximum(2 * (np.exp(al) - 1) / (1 + np.exp(al)), 0)
# Abdi-Ranaldo: 4 (c_t - eta_t)(c_t - eta_t+1), averaged over the year
eta = (np.log(H) + np.log(L)) / 2; ar = 4 * (np.log(Kp) - sh(eta)) * (np.log(Kp) - eta)
# distance open -> VWAP of the first day after, a look at what a market order at the open pays against the day
ov = np.abs(P.open / P.vwap - 1); tk = P.tick / P.close; rows = []
for yy in range(2010, 2021):
    m = (y == yy)[:, None] & ok; n = m.sum(0)
    for j in np.flatnonzero(n >= 60):
        i = m[:, j]; rows.append(dict(code=int(P.codes[j]), year=yy, days=int(n[j]), halal=bool(P.halal[j] and not P.fund[j]), price=float(np.nanmedian(P.raw_close[i, j])), value=float(np.nanmedian(P.value[i, j])),
                    tick_pct=100 * float(np.nanmedian(tk[i, j])), cs_pct=100 * float(np.nanmean(cs[i, j])), ar_pct=100 * float(np.sqrt(max(np.nanmean(ar[i, j]), 0))), range_pct=100 * float(np.nanmedian(np.log(P.high[i, j] / P.low[i, j]))), open_vwap_pct=100 * float(np.nanmedian(ov[i, j]))))
D = pd.DataFrame(rows); D.to_csv(ROOT + '/spreads.csv', index=False); D = D[D.halal]
D['bucket'] = pd.cut(D.value / 1e6, [0, 1, 2, 5, 10, 20, 50, 1e9], labels=['<1', '1-2', '2-5', '5-10', '10-20', '20-50', '>50']); D['era'] = np.where(D.year < 2017, '2010-16', np.where(D.year == 2017, '2017', '2018-20'))
if __name__ == '__main__':
    print('halal equities, share-years, medians; value in million SAR a day'); f = ['tick_pct', 'cs_pct', 'ar_pct', 'range_pct', 'open_vwap_pct']
    print(D.groupby(['era', 'bucket'], observed=True)[f].median().assign(n=D.groupby(['era', 'bucket'], observed=True).size()).round(3).to_string())
    print(D.groupby('year')[f + ['value']].median().round(3).to_string())
    D['half_need'] = D.tick_pct / 2; print('share of share-years with half a tick <= 0.05% / 0.10% of the price:'); print(D.groupby(['era', 'bucket'], observed=True).tick_pct.agg(half_le_05=lambda x: (x <= .10).mean(), half_le_10=lambda x: (x <= .20).mean()).round(2).to_string())
