"""own reader of the raw downloads (shares no code with the build script)"""
import gzip, json, os, re, urllib.parse, warnings, numpy as np, pandas as pd, datetime as dt
warnings.filterwarnings('ignore')
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); S = B + '/../../sealed'
def rd(n):
    p = f"{B}/http/{urllib.parse.quote(n, safe='')}.json.gz"
    if not os.path.exists(p): return None
    d = json.load(gzip.open(p)); return None if isinstance(d, dict) and '_http' in d else d
def day(ts): return dt.datetime.fromtimestamp(int(ts), dt.timezone.utc).strftime('%Y-%m-%d')
def ch(n):
    d = rd(n); return [(int(a), b) for a, b in d['totalDataChart']] if d and d.get('totalDataChart') else None
def S_(pairs):
    o = {}
    for a, b in pairs: o.setdefault(day(a), b)
    s = pd.Series(o, dtype=float); s.index = pd.to_datetime(s.index); return s.sort_index()
def cm(a): x = pd.DataFrame(rd('cm_' + a)['data']); x.index = pd.to_datetime(x.time.str[:10]); return x.drop(columns=['asset', 'time']).apply(pd.to_numeric, errors='coerce')
