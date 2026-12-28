"""Step 2: CoinMetrics community daily series, one file per asset in ./http/cm_<asset>.json.gz"""
import csv, json, sys, gzip, os
from fetch_fundamentals import *
nm = {a['asset']: a['full_name'] for a in J('cm_assets')['data']}
cat = {x['asset']: {m['metric'] for m in x['metrics']} for x in J('cm_cat2')['data']}
LIVES = [r['ent'] for r in csv.DictReader(open(IDX + '/panel_lives.csv'))]
def est_asset(ent):
    s = ent.split('#')[0]
    a = CM_EST[ent] if ent in CM_EST else CM_EST[s] if s in CM_EST else s.lower()
    return a if a in cat and 'CapMrktEstUSD' in cat[a] else None
def act_asset(ent):
    s = ent.split('#')[0]; return CM_ACT.get(s)
if __name__ == '__main__':
    A = sorted({x for e in LIVES for x in (est_asset(e), act_asset(e)) if x}); print(len(A), 'assets')
    M = 'AdrActCnt,TxCnt,FeeTotNtv,CapMrktCurUSD,CapMVRVCur,SplyCur,CapMrktEstUSD,PriceUSD,FlowInExUSD,FlowOutExUSD,SplyExNtv'
    for a in A: get(f'{CM}/timeseries/asset-metrics?assets={a}&metrics={M}&frequency=1d&start_time=2017-01-01&page_size=10000&ignore_unsupported_errors=true&ignore_forbidden_errors=true', 'cm_' + a, .7)
