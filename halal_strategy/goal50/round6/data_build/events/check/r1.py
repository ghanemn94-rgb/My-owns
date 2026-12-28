import sys,re,pandas as pd,os
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'; sys.path.insert(0,D)
from bodytext import text
T=pd.read_parquet(D+'titles.parquet')
c=T[T.title.str.contains('Binance Will Delist UTK')].code.iloc[0]
for l in text(c).split('\n'):
    if re.search(r'20\d\d-',l): print('UTK',l[:250])
print(os.popen(f"grep -E '^(UTK|BCN#0|CLOAK|MOD|SUB|WINGS|BCHSV|BTTC|PUNDIX|AGIX|T#|MULTI|PHB|XEC|BTT)' {D}lives.csv").read())
q=T[T.title.str.contains(r'NuCypher \(NU\)|Anyswap \(ANY\)|Pundi X \(NPXS\)|BitTorrent \(BTT\) Token Migration|SingularityNET \(AGI\)|Red Pulse Phoenix \(PHX\)|Aave \(LEND\)')&T.classes.str.contains('swap')]
for r in q.itertuples():
    b=text(r.code)
    print('\n##',r.release_time_utc,r.code,r.title)
    if b: print(b[:900])
