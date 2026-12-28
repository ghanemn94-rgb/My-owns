"""Step 3: since when can DefiLlama have published a series live? Output adapter_dates.csv (public git history of DefiLlama/dimension-adapters and DefiLlama-Adapters, bare clones in ./git).
Fees, revenue, holders revenue, DEX volume: date of the first commit in which the adapter's OWN code reports exactly that measure (the text dailyRevenue etc. in one of its files). An older file of the same name in another
folder does not count: dexs/orca of 2022 reported volume, its fees came in 2024. A file whose first version names no measure at all (it hands over to shared code) counts from its first day. basis =
  code          measure named in the adapter's own file
  shared code   adapter file that hands over to shared code
  earliest possible   only a shared factory file, or a file without that measure, is known: the true date is this one or later
TVL: first commit of the module (or of an older file with the same name)."""
import re, csv, subprocess, collections, os, gzip
from fetch_fundamentals import *
R = B + '/git/dimension-adapters.git'
def added(f):
    d = None; out = {}
    for l in open(f'{IDX}/{f}'):
        l = l.strip()
        if l.startswith('@'): d = l[1:]
        elif l: out[l] = min(d, out.get(l, d))
    return out
DA, TA = added('dim_added.txt'), added('tvl_added.txt')
norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
bare = lambda n: norm(re.sub(r'[ -]?v\d+(\.\d+)?$', '', n.lower()))                     # uniswap-v3 -> uniswap: versions were split off a common file
GEN = {'index', 'utils', 'helper', 'helpers', 'fees', 'dexs'}
TS = {}
for p, d in TA.items():
    q = p.split('/')
    if q[0] == 'projects' and len(q) > 1: k = norm(re.sub(r'\.(ts|js|json)$', '', q[1])); TS[k] = min(TS.get(k, (d, p)), (d, p))
FOLD = {'fees', 'dexs', 'adapters', 'protocols', 'aggregators', 'options', 'dead', 'bridge-aggregators', 'aggregator-derivatives', 'derivatives'}
PAT = {'fees': r'dailyFees|totalFees|dailyUserFees', 'rev': r'dailyRevenue|totalRevenue|dailyProtocolRevenue', 'hold': r'[hH]olders?Rev', 'dex': r'dailyVolume|totalVolume'}
ANY = '|'.join(PAT.values()); HOME = {'fees': ('fees', 'adapters'), 'rev': ('fees', 'adapters'), 'hold': ('fees', 'adapters'), 'dex': ('dexs', 'aggregators', 'options')}
def history():
    """file -> [(date, commit)] of every version (git log --name-status --format='@%H %cs')"""
    f = IDX + '/dim_touch.txt.gz'
    if not os.path.exists(f):
        with gzip.open(f, 'wb') as o: o.write(subprocess.run(['git', '-C', R, 'log', '--name-status', '--format=@%H %cs'], capture_output=True, check=True).stdout)
    H = collections.defaultdict(list); h = None
    for l in gzip.open(f, 'rt'):
        l = l.rstrip('\n')
        if l.startswith('@'): h = l[1:].split()
        elif l:
            p = l.split('\t')[-1]
            if l[0] != 'D' and p.split('/')[0] in FOLD and re.search(r'\.(ts|js)$', p): H[p].append((h[1], h[0]))
    return {p: sorted(v) for p, v in H.items()}
def git_in(args, lines): return subprocess.run(['git', '-C', R] + args, input='\n'.join(lines).encode() + b'\n', capture_output=True).stdout
def contents(V):
    """(commit, file) -> text; the clone has no file contents at first, the needed ones are fetched in batches"""
    ids = []
    for k in range(0, len(V), 400): ids += subprocess.run(['git', '-C', R, 'rev-parse'] + [f'{c}:{p}' for c, p in V[k:k + 400]], capture_output=True, text=True, check=True).stdout.split()
    U = sorted(set(ids)); have = subprocess.run(['git', '-C', R, 'cat-file', '--batch-check'], input='\n'.join(U), capture_output=True, text=True, env=dict(os.environ, GIT_NO_LAZY_FETCH='1')).stdout.splitlines(); miss = [l.split()[0] for l in have if l.endswith('missing')]
    for k in range(0, len(miss), 700): git_in(['-c', 'fetch.negotiationAlgorithm=noop', 'fetch', 'origin', '--no-tags', '--no-write-fetch-head', '--filter=blob:none', '--stdin'], miss[k:k + 700]); time.sleep(1)
    raw = git_in(['cat-file', '--batch'], U); T = {}; i = 0
    while i < len(raw):
        j = raw.index(b'\n', i); h, _, n = raw[i:j].decode().split(); n = int(n); T[h] = re.sub(r'(?m)//.*$', '', raw[j + 1:j + 1 + n].decode('utf8', 'replace')); i = j + n + 2
    return {v: T[o] for v, o in zip(V, ids)}
def files_of(o, H, stem):
    path = re.sub(r'^https://github.com/DefiLlama/dimension-adapters/blob/[^/]+/', '', o.get('methodologyURL') or ''); F = set()
    if path and not path.startswith(('factory', 'helpers', 'ethereum-l2', 'liquity')): F |= {p for p in H if p == path or p.startswith(path.rstrip('/') + '/')}
    for n in (o.get('module') or '', o['slug']):
        for k in (norm(n.split('/')[0]), bare(n)):
            if k and k not in GEN: F |= set(stem.get(k, []))
    return path, sorted(F)
def measure_date(kd, F, H, T):
    c = []
    for f in F:
        g = f.split('/'); g = g[1] if g[0] == 'dead' else g[0]; L = H[f]
        d = next((d for d, h in L if re.search(PAT[kd], T[h, f])), None)
        if d: c.append((d, f, 'code'))
        if g in HOME[kd] and not re.search(ANY, T[L[0][1], f]): c.append((L[0][0], f, 'shared code'))
    return min(c) if c else None
def tvl_date(p):
    m = p.get('module') or ''; c = [(TA['projects/' + m], 'projects/' + m)] if m and 'projects/' + m in TA else []
    for k in (norm(re.sub(r'(/index)?\.js$', '', m).split('/')[0]), bare(p['name'])):
        if k and k not in GEN and k in TS: c.append(TS[k])
    return min(c) if c else ('', m)
if __name__ == '__main__':
    import datetime as dt
    H = history(); stem = collections.defaultdict(list)
    for p in H:
        q = p.split('/'); q = q[1:] if q[0] == 'dead' else q
        if len(q) > 1: stem[norm(re.sub(r'\.(ts|js)$', '', q[1]))].append(p)
    allids = list(dict.fromkeys([i for a in APPS.values() for i in a['ids']] + [i for c in CHAINS.values() for i in c['ids']])); K = []
    for i in allids: K += [(f'{k}_p{i}', k, DIM[k][i]) for k in DT if i in DIM[k]]
    for c in dict.fromkeys(c for v in CHAINS.values() for c in v['chains']): K += [(f'{k}_c{c}', k, CHF[k][c]) for k in ('fees', 'rev', 'hold') if c in CHF[k]]
    FO = {k: files_of(o, H, stem) for k, _, o in K}; T = contents(sorted({(h, f) for _, F in FO.values() for f in F for _, h in H[f]})); D = {}; out = []
    for k, kd, o in K:
        path, F = FO[k]; r = measure_date(kd, F, H, T)
        if not r:
            q = D.get('fees_' + k.split('_', 1)[1], ('',))[0] if kd in ('rev', 'hold') else ''; q = q or (min(H[f][0][0] for f in F) if F else DA.get(path, ''))
            r = (q, path, 'earliest possible' if q else 'unknown')
        D[k] = r; la = IDS.get(k.split('_p')[-1], {}).get('listedAt') if '_p' in k else None
        out.append([k, o['name'], kd, r[0], r[1], str(dt.datetime.fromtimestamp(la, dt.timezone.utc).date()) if la else '', r[2]])
    for i in allids: d, f = tvl_date(IDS[i]); out.append([f'tvl_p{i}', IDS[i]['name'], 'tvl', d, f, '', 'code' if d else 'unknown'])
    W = csv.writer(open(B + '/adapter_dates.csv', 'w')); W.writerow('key name kind first_commit file listedAt basis'.split()); W.writerows(out); print(len(out), collections.Counter((r[2], r[6]) for r in out))
