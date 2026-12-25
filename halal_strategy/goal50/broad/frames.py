# balance-sheet and annual income figures of every US filer from the SEC frames API (no file dates there, so the screen uses them 100 days after the period end)
import requests,pandas as pd,time,threading,os
from concurrent.futures import ThreadPoolExecutor
H={"User-Agent":"halal-backtest-research/1.0"}; L=threading.Lock(); T=[0.]
def g(a):
    (tax,tag,u),p=a
    for k in range(4):
        with L: w=max(0,T[0]+.13-time.time()); T[0]=time.time()+w
        time.sleep(w)
        try: r=requests.get(f"https://data.sec.gov/api/xbrl/frames/{tax}/{tag}/{u}/{p}.json",headers=H,timeout=60)
        except Exception: time.sleep(2**k); continue
        if r.status_code==200: d=pd.DataFrame(r.json()["data"])[["cik","entityName","end","val"]]; d["tag"]=tag; d["per"]=p; return d
        if r.status_code==404: return None
        time.sleep(2**k)
I=[("us-gaap",x,"USD") for x in "Assets LongTermDebt LongTermDebtNoncurrent LongTermDebtCurrent DebtCurrent ShortTermBorrowings ConvertibleNotesPayableNoncurrent CashAndCashEquivalentsAtCarryingValue CashCashEquivalentsAndShortTermInvestments ShortTermInvestments MarketableSecuritiesCurrent AvailableForSaleSecuritiesDebtSecuritiesCurrent MarketableSecuritiesNoncurrent LongTermInvestments Deposits".split()]+[("dei","EntityCommonStockSharesOutstanding","shares")]
Y=[("us-gaap",x,"USD") for x in "Revenues RevenueFromContractWithCustomerExcludingAssessedTax SalesRevenueNet InvestmentIncomeInterest InterestExpense PremiumsEarnedNet InterestAndDividendIncomeOperating".split()]
J=[(t,f"CY{y}Q{q}I") for t in I for y in range(2011,2027) for q in(1,2,3,4) if (y,q)<=(2026,3)]+[(t,f"CY{y}") for t in Y for y in range(2010,2026)]
if __name__=="__main__":
    with ThreadPoolExecutor(6) as ex: d=pd.concat([x for x in ex.map(g,J) if x is not None],ignore_index=True)
    d.to_parquet(os.environ["HALAL_DATA"]+"/broad/frames.parquet"); print(d.shape)
