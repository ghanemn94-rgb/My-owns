# reads every removal notice that names no coin in the title: head of the body without the coins the parser took
import pandas as pd,re,sys
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'; sys.path.insert(0,D)
from bodytext import text
import classify as K
src=open(D+'build_events.py').read(); ns={'re':re,'K':K}
i=src.index('PAIR=r'); j=src.index('def margin_or_perp'); exec(src[i:j],ns)
T=pd.read_parquet(D+'titles.parquet')
q=T[(T.tickers.str.len()==0)&(T.subclass=='deriv_margin_loan_delist')&(T.day>='2023')&~T.title.str.contains('Vote')].sort_values('day')
for r in q.itertuples():
    b=text(r.code); fut=bool(re.search('Futures|Contract',r.title)); s=ns['perp_removed' if fut else 'margin_removed'](b)
    h=ns['head'](b); h=h[h.find('Fellow Binancians')+18:].strip()
    # leftover capitals not taken
    left=set(re.findall(r'(?<![A-Za-z0-9])[A-Z0-9]*[A-Z][A-Z0-9]+(?![A-Za-z0-9])',h))
    left={x for x in left if K.norm(re.sub('(USDT|USDC|BUSD|USD)(_PERP)?$','',x)) not in s and x not in K.FIAT_STABLE and x not in('BTC','ETH','BNB','UTC','COIN','FAQ','TUSD','FDUSD')}
    print(r.day.date(),'F' if fut else 'M',len(s),' '.join(sorted(s)),'|| left:',' '.join(sorted(left)))
    if fut or not re.search('Pairs?:|pair',h): print('      ',re.sub(r'\s+',' ',h)[:700])
