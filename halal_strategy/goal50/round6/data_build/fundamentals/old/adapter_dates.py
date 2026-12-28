"""Step 3: first commit date of every DefiLlama adapter we use (public git history of DefiLlama/dimension-adapters and DefiLlama-Adapters, bare clones in ./git). Output adapter_dates.csv"""
import re, csv, subprocess, collections, os
from fetch_fundamentals import *
def added(f):
    d = None; out = {}
    for l in open(f'{IDX}/{f}'):
        l = l.strip()
        if l.startswith('@'): d = l[1:]
        elif l: out[l] = min(d, out.get(l, d))
    return out
DA, TA = added('dim_added.txt'), added('tvl_added.txt')
norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
def stems(A, tops):
    S = collections.defaultdict(list)
    for p, d in A.items():
        q = p.split('/')
        if len(q) < 2 or q[0] not in tops: continue
        S[norm(re.sub(r'\.(ts|js|json)$', '', q[1]))].append((d, p))
    return {k: min(v) for k, v in S.items()}
DS = stems(DA, {'fees', 'dexs', 'adapters', 'protocols', 'aggregators', 'options', 'dead'}); TS = stems(TA, {'projects'})
for p, d in DA.items():                                      # dead/fees/x.ts
    q = p.split('/')
    if q[0] == 'dead' and len(q) > 2: k = norm(re.sub(r'\.(ts|js)$', '', q[2])); DS[k] = min(DS.get(k, (d, p)), (d, p))
GEN = {'index', 'utils', 'helper', 'helpers', 'fees', 'dexs'}
def dim_date(o):
    """earliest of: the adapter's own file, and any older file with the same module or slug name (files get moved between folders)"""
    path = re.sub(r'^https://github.com/DefiLlama/dimension-adapters/blob/[^/]+/', '', o.get('methodologyURL') or ''); c = []
    for p, d in DA.items():
        if path and (p == path or p.startswith(path.rstrip('/') + '/')) and not path.startswith(('factory', 'helpers', 'ethereum-l2')): c.append((d, p))
    for n in (o.get('module') or '', o['slug']):
        k = norm(n.split('/')[0])
        if k and k not in GEN and k in DS: c.append(DS[k])
    return min(c) if c else ('', path + ' (shared factory file, date unknown)')
def tvl_date(p):
    m = p.get('module') or ''; c = []
    for q, d in TA.items():
        if m and (q == 'projects/' + m): c.append((d, q))
    k = norm(re.sub(r'(/index)?\.js$', '', m).split('/')[0])
    if k and k in TS: c.append(TS[k])
    return min(c) if c else ('', m)
if __name__ == '__main__':
    W = csv.writer(open(B + '/adapter_dates.csv', 'w')); W.writerow('key name kind first_commit file listedAt'.split()); miss = []
    allids = list(dict.fromkeys([i for a in APPS.values() for i in a['ids']] + [i for c in CHAINS.values() for i in c['ids']]))
    import datetime as dt
    for i in allids:
        la = IDS[i].get('listedAt'); la = str(dt.datetime.fromtimestamp(la, dt.timezone.utc).date()) if la else ''
        for k in DT:
            if i in DIM[k]: d, f = dim_date(DIM[k][i]); W.writerow([f'{k}_p{i}', IDS[i]['name'], k, d, f, la]); miss += [] if d else [(k, IDS[i]['name'], f)]
        d, f = tvl_date(IDS[i]); W.writerow([f'tvl_p{i}', IDS[i]['name'], 'tvl', d, f, la]); miss += [] if d else [('tvl', IDS[i]['name'], f)]
    for c in dict.fromkeys(c for v in CHAINS.values() for c in v['chains']):
        for k in ('fees', 'rev', 'hold'):
            if c in CHF[k]: d, f = dim_date(CHF[k][c]); W.writerow([f'{k}_c{c}', c, k, d, f, '']); miss += [] if d else [(k, c, f)]
    print(len(miss), miss)
