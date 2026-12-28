"""Step 1: download everything to ./http/*.json.gz (skips files that exist; delete the folder for a fresh run). Two threads, polite pauses, honours 429."""
import os, sys, json, gzip, time, threading, queue, urllib.parse, requests
B = os.path.dirname(os.path.abspath(__file__)); H = B + '/http'; os.makedirs(H, exist_ok=True); IDX = B + '/idx'
sys.path.insert(0, B); from spec import *
UA = {'User-Agent': 'research-client/1.0', 'Accept-Encoding': 'gzip'}
LL = 'https://api.llama.fi'; ST = 'https://stablecoins.llama.fi'; CM = 'https://community-api.coinmetrics.io/v4'
J = lambda f: json.load(open(f'{IDX}/{f}.json'))
def fn(name): return f"{H}/{urllib.parse.quote(name, safe='')}.json.gz"
LOG = open(B + '/fetch.log', 'a'); LK = threading.Lock()
def get(url, name, pause=.35):
    p = fn(name)
    if os.path.exists(p): return
    for k in range(7):
        try: r = requests.get(url, headers=UA, timeout=300)
        except Exception as e: time.sleep(5 * (k + 1)); err = type(e).__name__; continue
        err = r.status_code
        if r.status_code == 429: time.sleep(float(r.headers.get('Retry-After') or 0) or 15 * (k + 1)); continue
        if r.status_code >= 500 and k < 2: time.sleep(4 * (k + 1)); continue
        body = r.content if r.ok else json.dumps({'_http': r.status_code}).encode()
        with gzip.open(p + '.tmp', 'wb', 5) as f: f.write(body)
        os.replace(p + '.tmp', p); break
    else:
        with gzip.open(p, 'wb') as f: f.write(json.dumps({'_http': str(err)}).encode())
    with LK: LOG.write(f"{time.strftime('%H:%M:%S')} {err} {os.path.getsize(p)} {name}\n"); LOG.flush()
    time.sleep(pause)
cfg = J('config'); IDS = {p['id']: p for p in cfg['protocols']}; KIDS = {}
for p in cfg['protocols']: KIDS.setdefault(p.get('parentProtocol'), []).append(p['id'])
SLUG = {p['id']: p['slug'] for p in J('protocols')}
DT = {'fees': 'dailyFees', 'rev': 'dailyRevenue', 'hold': 'dailyHoldersRevenue', 'dex': 'dexs'}
DIM = {k: {str(o['defillamaId']): o for o in J('ov_' + v)['protocols']} for k, v in DT.items()}
CHF = {k: {o['name']: o for o in v.values() if str(o['defillamaId']).startswith('chain#')} for k, v in DIM.items()}
def ids_of(s):
    out = []
    for x in s.split():
        if x.startswith('P:'): out += KIDS['parent#' + x[2:]]
        elif x[0] == '-': out.remove(x[1:])
        else: out.append(x.lstrip('+'))
    return list(dict.fromkeys(out))
APPS = {a[0]: dict(ids=ids_of(a[1]), own=[a[0]] + [x for x in a[2].split(',') if x], note=a[3], src=a[1]) for a in (l.split('|') for l in APP.strip().split('\n'))}
CHAINS = {c[0]: dict(chains=c[1].split(';'), ids=c[2].split(), note=c[3]) for c in (l.split('|') for l in CHAIN.strip().split('\n'))}
STN = {'REI': ['Reinetwork'], 'EDU Chain': ['EDU Chain', 'Edu_chain'], 'Oasis Sapphire': [], 'OntologyEVM': []}
def jobs():
    q = urllib.parse.quote
    yield f'{LL}/overview/fees?excludeTotalDataChartBreakdown=true&dataType=dailyFees', 'mkt_fees'
    yield f'{LL}/overview/fees?excludeTotalDataChartBreakdown=true&dataType=dailyRevenue', 'mkt_rev'
    yield f'{LL}/overview/dexs?excludeTotalDataChartBreakdown=true', 'mkt_dex'
    yield f'{ST}/stablecoincharts/all', 'mkt_stables'
    yield f'{LL}/v2/historicalChainTvl', 'mkt_tvl'
    yield 'https://api.alternative.me/fng/?limit=0&format=json', 'mkt_fng'
    allids = list(dict.fromkeys([i for a in APPS.values() for i in a['ids']] + [i for c in CHAINS.values() for i in c['ids']]))
    for i in allids:
        for k in DT:
            o = DIM[k].get(i)
            if o: yield (f"{LL}/summary/dexs/{q(o['slug'])}" if k == 'dex' else f"{LL}/summary/fees/{q(o['slug'])}?dataType={DT[k]}"), f'{k}_p{i}'
        if i in SLUG: yield f'{LL}/protocol/{q(SLUG[i])}', f'tvl_p{i}'
    for c in dict.fromkeys(c for v in CHAINS.values() for c in v['chains']):
        for k in ('fees', 'rev', 'hold'):
            o = CHF[k].get(c)
            if o: yield f"{LL}/summary/fees/{q(o['slug'])}?dataType={DT[k]}", f'{k}_c{c}'
        yield f'{LL}/overview/fees/{q(c)}?excludeTotalDataChartBreakdown=true&dataType=dailyFees', f'ecofees_c{c}'
        yield f'{LL}/overview/fees/{q(c)}?excludeTotalDataChartBreakdown=true&dataType=dailyRevenue', f'ecorev_c{c}'
        yield f'{LL}/overview/dexs/{q(c)}?excludeTotalDataChartBreakdown=true', f'dex_c{c}'
        yield f'{LL}/v2/historicalChainTvl/{q(c)}', f'tvl_c{c}'
        for s in STN.get(c, [c]): yield f'{ST}/stablecoincharts/{q(s)}', f'stab_c{s}'
if __name__ == '__main__':
    L = list(jobs()); print(len(L), 'files'); Q = queue.Queue(); [Q.put(x) for x in L]
    def w():
        while True:
            try: u, n = Q.get_nowait()
            except queue.Empty: return
            get(u, n)
    T = [threading.Thread(target=w) for _ in range(2)]; [t.start() for t in T]; [t.join() for t in T]
