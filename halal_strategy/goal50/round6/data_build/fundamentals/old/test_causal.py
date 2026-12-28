"""Look-ahead test: rebuild with every source value after a cut day removed; all rows up to cut+1 day must be identical."""
import build_fundamentals as b, pandas as pd, numpy as np
full, mf = b.main(write=False); ser0, cm0 = b.ser, b.cm
for cut in ('2021-06-30', '2023-02-15', '2025-08-31'):
    c = pd.Timestamp(cut); b.ser = lambda ts, v: ser0(ts, v).where(b.FULL <= c); b.cm = lambda a: (lambda x: None if x is None else x.where(np.broadcast_to((b.FULL <= c)[:, None], x.shape)))(cm0(a))
    d, m = b.main(write=False); L = c + pd.Timedelta(days=1); x = full[full.date <= L].set_index(['date', 'ent']); y = d[d.date <= L].set_index(['date', 'ent'])
    miss = x.index.difference(y.index); more = y.index.difference(x.index); y = y.reindex(x.index); bad = {k: int((~(np.isclose(x[k], y[k], rtol=1e-9, atol=1e-9) | (x[k].isna() & y[k].isna()))).sum()) for k in x}
    lab = [i for i in mf if i != 'date']; mm = int((~(np.isclose(mf[lab], m[lab], rtol=1e-9) | (mf[lab].isna() & m[lab].isna()).values))[(mf.date <= L).values].sum()) if 1 else 0
    print(cut, 'rows', len(x), 'missing', len(miss), sorted({e for _, e in miss})[:8], 'extra', len(more), 'differences', {k: v for k, v in bad.items() if v}, 'market differences (1 = fear_greed of day cut+1, which is published at 00:00 of that day)', mm, flush=True)
