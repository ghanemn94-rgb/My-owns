"""Step 4: identity check of the mapping by same-day price level (panel close of day d vs the price of the mapped project at 00:00 UTC of d+1, DefiLlama coins API; CoinMetrics PriceUSD of the same day). Only to prove that the ticker is the right coin; nothing is compared with later prices. Output id_check.csv"""
import numpy as np, pandas as pd, csv, gzip, json
from fetch_cm import *
z = np.load(B + '/../../sealed/coins.npz'); cal = pd.DatetimeIndex(z['cal']); ent = z['ent'].astype(str); C = z['c']
CG = {'AERO': 'aero', 'STG': 'stargate-finance', 'VELODROME': 'velodrome-finance', 'SRM': 'serum', 'WNXM': 'wrapped-nxm', 'HOLO': 'holoworld-ai', 'EOS': 'eos', 'MATIC': 'matic-network', 'KLAY': 'klay-token', 'TOMO': 'tomochain', 'ERD': 'elrond-erd', 'BTT': 'bittorrent-old', 'ANY': 'anyswap', 'BOT': 'bounce-token',
      'LUNA#0': 'terra-luna', 'LUNA#1': 'terra-luna-2', 'QUICK#0': 'quick', 'QUICK#1': 'quickswap', 'GAS': 'gas', 'ONG': 'ong', 'VTHO': 'vethor-token', 'TFUEL': 'theta-fuel', 'AGLD': 'adventure-gold', 'AIGENSYN': 'gensyn', 'AR': 'arweave', 'BAND': 'band-protocol', 'DOT': 'polkadot', 'DUSK': 'dusk-network', 'FOGO': 'fogo', 'ICX': 'icon', 'KITE': 'kite-2',
      'KSM': 'kusama', 'NULS': 'nuls', 'SCRT': 'secret', 'SKL': 'skale', 'TAO': 'bittensor', 'TIA': 'celestia', 'XMR': 'monero', 'VIC': 'tomochain', 'ORN': 'orion-protocol', 'GO': 'gochain', 'RNDR': 'render-token', 'ZRX': '0x', 'RED': 'redstone-oracles', 'STRK': 'starknet', 'ELF': 'aelf', 'IOTA': 'iota', 'CLV': 'clover-finance', 'CHR': 'chromaway'}
par = {p['id']: p for p in cfg['parentProtocols']}; chn = {c['name']: c['gecko_id'] for c in J('chains')}
def gecko(e):
    s = e.split('#')[0]
    for k in (e, s):
        if k in CG: return CG[k]
    if s in APPS:
        for i in APPS[s]['ids']:
            g = (par.get(IDS[i].get('parentProtocol')) or {}).get('gecko_id') or IDS[i].get('gecko_id')
            if g: return g
    for k in (e, s):
        if k in CHAINS: return next((chn.get(c) for c in CHAINS[k]['chains'] if chn.get(c)), None)
if __name__ == '__main__':
    rows = []; want = {}
    for j, e in enumerate(ent):
        g = gecko(e); d = np.flatnonzero(np.isfinite(C[:, j]))
        if g and len(d) > 3: want[e] = (g, [d[int(len(d) * q)] for q in (.1, .5, .9)])
    es = list(want)
    def day(x): return int(cal[x].timestamp()) + 86400
    late = [e for e in es if e == 'AMP#0']; es = [e for e in es if e not in late]                      # added in the audit: own request, so that the saved batches stay valid
    for k, part in [(k, es[k:k + 12]) for k in range(0, len(es), 12)] + ([('late', late)] if late else []):
        q = {}
        for e in part: q.setdefault('coingecko:' + want[e][0], []).extend(day(x) for x in want[e][1])
        get('https://coins.llama.fi/batchHistorical?searchWidth=6h&coins=' + urllib.parse.quote(json.dumps(q, separators=(',', ':'))), f'idcheck_{k}', .5)
        r = json.load(gzip.open(fn(f'idcheck_{k}'))).get('coins', {})
        for e in part:
            g, ds = want[e]; P = r.get('coingecko:' + g, {}).get('prices', []); j = list(ent).index(e); ra = []
            for x in ds:
                p = [v['price'] for v in P if abs(v['timestamp'] - day(x)) < 6.5 * 3600]
                ra.append(p[0] / C[x, j] if p else np.nan)
            rows.append([e, g] + [round(v, 3) for v in ra])
    pd.DataFrame(rows, columns=['ent', 'gecko', 'r10', 'r50', 'r90']).to_csv(B + '/id_check_llama.csv', index=False)
