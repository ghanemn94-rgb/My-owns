"""Coverage of sealed/fundamentals.parquet per year: coins with data / coins eligible (90 days old, 30-day median qv >= 3m), all coins and coins that later stopped trading."""
import os, numpy as np, pandas as pd
B = os.path.dirname(os.path.abspath(__file__)); S = B + '/../../sealed'
z = np.load(S + '/coins.npz'); cal = pd.DatetimeIndex(z['cal']).as_unit('ns'); ent = z['ent'].astype(str); C = z['c']; h = np.isfinite(C); lq = pd.DataFrame(z['qv']).rolling(30, min_periods=25).median().values; EL = h & (h.cumsum(0) >= 90) & (lq >= 3e6)
end = np.array([cal[np.flatnonzero(h[:, j])[-1]] for j in range(len(ent))]); DEAD = end < cal[-1]
d = pd.read_parquet(S + '/fundamentals.parquet'); i = cal.get_indexer(d.date); j = pd.Index(ent).get_indexer(d.ent); assert (i >= 0).all() and (j >= 0).all(); yr = cal.year.values
def M(c): x = np.full(C.shape, np.nan); x[i, j] = d[c].values; return np.isfinite(x)
R = {}
cols = ['any', 'fees_30d', 'fees_live', 'rev_30d', 'rev_live', 'holders_rev_30d', 'holders_rev_live', 'tvl', 'tvl_exown', 'dexvol_30d', 'ecofees_30d', 'stables_chain', 'adr_act_30d', 'mcap', 'mvrv']
F = {c: M(c) for c in cols if c != 'any' and not c.endswith('_live')}
for c in ('fees', 'rev', 'holders_rev'): x = np.full(C.shape, np.nan); x[i, j] = d[c + '_live_share'].values; F[c + '_live'] = F[c + '_30d'] & (x >= .5)
F['any'] = np.any([F[c] for c in F], 0)
def table(mask):
    T = pd.DataFrame(index=cols + ['eligible'], columns=range(2017, 2027), dtype=object)
    for y in range(2017, 2027):
        e = EL[yr == y][:, mask]; T.loc['eligible', y] = int(e.any(0).sum())
        for c in cols: T.loc[c, y] = int((e & F[c][yr == y][:, mask]).any(0).sum())
    return T
if __name__ == '__main__':
    print('ALL'); print(table(np.ones(len(ent), bool)).to_string()); print('LATER DEAD (last trade before panel end)', DEAD.sum()); print(table(DEAD).to_string()); print('ALIVE'); print(table(~DEAD).to_string())
    # share of eligible coin-days
    print('coin-day share %'); print(pd.DataFrame({y: {c: round(100 * (EL & F[c])[yr == y].sum() / EL[yr == y].sum()) for c in cols} for y in range(2017, 2027)}).to_string())

    print('dead coins with any row', len(set(d.ent) & set(ent[DEAD])), 'of', DEAD.sum(), {c: d.ent[d[c].notna() & d.ent.isin(ent[DEAD])].nunique() for c in ('mcap', 'tvl', 'tvl_exown', 'dexvol_30d', 'adr_act_30d', 'fees_30d', 'mvrv', 'rev_30d', 'stables_chain', 'holders_rev_30d')})
    print('share of eligible coins that have the column: later dead / still alive at the end'); print(pd.DataFrame({y: {c: '%d/%d' % tuple(round(100 * (EL[yr == y] & F[c][yr == y])[:, k].any(0).sum() / max(EL[yr == y][:, k].any(0).sum(), 1)) for k in (DEAD, ~DEAD)) for c in cols} for y in range(2018, 2027)}).to_string())
    for c in ('fees', 'rev', 'holders_rev', 'dexvol'): v = d[[c + '_30d', c + '_live_share']].dropna(); print(c, 'rows with live share < 0.5: %.0f%%' % (100 * (v[c + '_live_share'] < .5).mean()))
    v = d[['tvl', 'tvl_live_share']].dropna(); print('tvl rows with live share < 0.5: %.0f%%' % (100 * (v.tvl_live_share < .5).mean()))
