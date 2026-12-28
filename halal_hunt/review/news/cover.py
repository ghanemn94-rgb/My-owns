"""REVIEW news. Which allowed first listings on Binance fell out of the sealed list and why; do prints exist on KuCoin's trade archive (which keeps dead coins) where the price API found nothing?"""
from base import *; import urllib.request, urllib.error, time
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) research-script"}
def head(u):
    try: r = urllib.request.urlopen(urllib.request.Request(u, headers=UA, method="HEAD"), timeout=30); return int(r.headers.get("Content-Length") or 1)
    except urllib.error.HTTPError as e: return -e.code
    except Exception: return None
F = pd.read_pickle(SR / "events.pkl"); E, O1, O2 = orders(SR); q = F[(F.exchange == "Binance") & (F.kind == "new_spot") & F.halal]; ids = {o["id"] for o in O1}
for e in q.itertuples():
    if e.event_id in ids: continue
    d = str((e.ts - pd.Timedelta("1D")).date()); m = e.ts.strftime("%Y%m"); k = head(f"https://historical-data.kucoin.com/data/spot/daily/trades/{e.ticker}USDT/{e.ticker}USDT-trades-{d}.zip"); g = head(f"https://download.gatedata.org/spot/deals/{m}/{e.ticker}_USDT-{m}.csv.gz"); time.sleep(.3)
    print(f"{str(e.ts)[:16]} {e.coin:9s} usable {e.usable} venue '{e.venue}' first bar {e.first_bar} open {str(e.trade_start)[:16]} late {e.stamp_late} | KuCoin prints the day before: {k} bytes, Gate file of the month {g} | {e.title[:80]}")
