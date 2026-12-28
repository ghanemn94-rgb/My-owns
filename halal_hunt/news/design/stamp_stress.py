from common import *
from news import candidates as C
Tn=C.n1(); E=load_events().set_index('event_id'); o=simulate(Tn); t=o['trades'].merge(Tn[['event_id','exit_time']],on='event_id').set_index('event_id'); x=E.loc[t.index,['ts','ts_site','ts_relay','lag_relay_s','source','flags','trade_start','ts_market_live','venue']].join(t[['spent','filled','ret','pnl','exit_decided','last_sale','exit_time']]); pd.set_option('display.max_colwidth',30)
x['open_diff_min']=(x.ts_market_live-x.trade_start).dt.total_seconds()/60
print(x[['lag_relay_s','source','flags','open_diff_min','filled','ret','pnl','exit_decided','last_sale']].round(2).to_string())
# stress: use the relay stamp when it is later
T2=Tn.copy(); rl=E.loc[T2.event_id,'ts_relay'].values; T2['ts']=np.where((pd.Series(rl)>T2.ts.values)&((pd.Series(rl)-T2.ts.values)<pd.Timedelta('60min')),rl,T2.ts.values); T2['ts']=pd.to_datetime(T2.ts); T2=T2[T2.exit_time>T2.ts+pd.Timedelta('2min')]
line('base',o); line('later of site and relay stamp',simulate(T2)); line(' no cap',simulate(T2,part=1e9))
F=C.n2(); rl=E.loc[F.event_id]; print('lag leg2',rl.lag_relay_s.describe(), rl.source.value_counts().to_dict())
print('broken skipped:',[i for i in E[(E.exchange=='Binance')&(E.kind=='new_spot')].index if looks_broken(i,E.ts[i])])
for d in (60,120,180,300): 
    for nm,f in C.CANDIDATES.items(): line(f'{nm} delay {d}',simulate(f(),delay_s=d)) ; line(f'{nm} delay {d} nocap',simulate(f(),delay_s=d,part=1e9))
