"""Form 4 rows -> small_{mode}/insider.parquet. design = filed up to 2020-12-31 only. usage: insider.py design|oos"""
import sys, os, kit as K, duckdb, numpy as np, pandas as pd, pickle
mode = sys.argv[1]; R = f'{K.S}/dl/ins/zl/'; a, b = (2013, 2020) if mode == 'design' else (2020, 2026)
if mode != 'design' and not os.path.exists(f'{os.path.dirname(K.HERE)}/FROZEN_DEEP.json'): raise SystemExit('locked')
f = [f'{R}{x}' for x in os.listdir(R) if x.startswith('data__transactions') and a <= int(x.split('knowledge_year=')[1][:4]) <= b]
q = duckdb.connect().execute(f"""select accession_number acc, try_cast(issuer_cik as bigint) cik, ticker, filing_date::date filed, accepted_at, transaction_date::date tx_date, transaction_code code, acquired_disposed ad, shares, price, transaction_value val, shares_owned_after own_after, insider_cik, insider_name, is_director, is_officer, is_ten_percent_owner ten, officer_title title, ownership_type own, form_type, is_10b5_1, reporting_owner_count n_owner
 from read_parquet({f}, union_by_name=true) where transaction_code in ('P','S') and not coalesce(is_derivative,false)""").df()
q['filed'] = pd.to_datetime(q.filed); q = q[q.filed.notna() & (q.form_type.astype(str) == '4')]
D = K.load(mode); d = D['dates']; q = q[(q.filed <= d[-1])]; q['t_known'] = d.searchsorted(q.filed); q = q[q.t_known < len(d)]; m = D['meta']; c = D['c']; q['j'] = -1; cols = {}
for j, k in enumerate(m.cik.values): cols.setdefault(int(k), []).append(j)
cik = q.cik.values; t = q.t_known.values; J = np.full(len(q), -1)
for i in range(len(q)):
    for j in cols.get(int(cik[i]) if cik[i] == cik[i] else -1, ()):
        if np.isfinite(c[t[i], j]): J[i] = j; break
q['j'] = J; print(mode, len(q), 'mapped', (J >= 0).mean()); q = q[J >= 0].sort_values(['t_known', 'acc']).reset_index(drop=True); q.to_parquet(f'{K.path(mode)}/insider.parquet'); p = q[q.code == 'P']; print(p.groupby(p.filed.dt.year).agg(rows=('j', 'size'), firms=('j', 'nunique'), med=('val', 'median')))
