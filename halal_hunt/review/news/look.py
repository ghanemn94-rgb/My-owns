import sys; sys.path.insert(0,'.')
from base import *; import ast
E,O1,O2=orders(SR); D=pd.read_pickle(TMP/'N2_f1.pkl').set_index('event_id'); X=E.set_index('event_id')
pd.set_option("display.width",250)
for i in D.sort_values('pnl').index:
    e=X.loc[i]; d=D.loc[i]
    print(f"--- {i} pnl {d.pnl:.0f} ret {100*d.ret:.1f}% filled {d.spent/d.asked:.2f} venue {e.venue}:{e.symbol} | {e.exchange} {e.kind}/{e.subkind} first={e.is_first} cat={e.category} | {e['title'][:110]}")
    print(f"    ts {e.ts} site {e.ts_site} relay {e.ts_relay} ({e.relay}) lag {e.lag_relay_s} src {e.source} start {e.trade_start} live {e.ts_market_live} flags '{e.flags}' same {e.same_ratio:.3f} [{e.same_ref}] url {e.url} rel {e.relay_url}")
    print(f"    vol by venue {e.pre_vol_by_venue} alt {e['alt']} approx {e.approx_qv} seconds {e.has_seconds} usd24h {e.pre_usd_24h:.0f} min24 {e.pre_min_24h} n_foll {e.n_followups} foll {[ (str(f[0]),)+tuple(str(z)[:60] for z in f[1:]) for f in e.followups[:3]]}")
