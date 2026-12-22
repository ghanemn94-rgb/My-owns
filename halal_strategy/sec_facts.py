"""Download SEC companyfacts per CIK, keep only the tags the AAOIFI screen needs (with filing dates)."""
import time, threading, requests, pandas as pd, concurrent.futures as cf, sys
from common import DATA
UA = {"User-Agent": "halal-backtest-research/1.0"}
TAGS = """Assets LongTermDebt LongTermDebtNoncurrent LongTermDebtCurrent DebtCurrent ShortTermBorrowings CommercialPaper
LongTermDebtAndCapitalLeaseObligations LongTermDebtAndCapitalLeaseObligationsCurrent LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities
DebtInstrumentCarryingAmount DebtLongtermAndShorttermCombinedAmount SeniorNotes SeniorLongTermNotes ConvertibleNotesPayable ConvertibleNotesPayableNoncurrent ConvertibleDebtNoncurrent NotesPayable NotesPayableCurrent
LongTermNotesPayable LongTermLineOfCredit LineOfCredit OtherLongTermDebtNoncurrent LoansPayable SecuredDebt UnsecuredDebt ConvertibleLongTermNotesPayable LoansPayableCurrent OtherShortTermBorrowings LongTermLoansPayable
CashAndCashEquivalentsAtCarryingValue CashCashEquivalentsAndShortTermInvestments ShortTermInvestments MarketableSecuritiesCurrent
AvailableForSaleSecuritiesDebtSecuritiesCurrent MarketableSecuritiesNoncurrent LongTermInvestments AvailableForSaleSecuritiesCurrent AvailableForSaleSecuritiesNoncurrent AvailableForSaleSecuritiesDebtSecuritiesNoncurrent
CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents Cash
Revenues RevenueFromContractWithCustomerExcludingAssessedTax RevenueFromContractWithCustomerIncludingAssessedTax SalesRevenueNet SalesRevenueGoodsNet
InvestmentIncomeInterest InvestmentIncomeInterestAndDividend InterestIncomeOther InterestAndOtherIncome InvestmentIncomeNet InterestIncomeNonoperating
WeightedAverageNumberOfDilutedSharesOutstanding WeightedAverageNumberOfSharesOutstandingBasic CommonStockSharesOutstanding InterestExpense InterestPaid InterestPaidNet""".split()
lock, last = threading.Lock(), [0.0]
def throttle():
    with lock:
        w = last[0] + .13 - time.time()
        if w > 0: time.sleep(w)
        last[0] = time.time()
def get(u):
    for k in range(5):
        throttle()
        try:
            r = requests.get(u, headers=UA, timeout=60)
            if r.status_code == 200: return r.json()
            if r.status_code == 404: return None
        except requests.RequestException: pass
        time.sleep(2 ** k)
def one(cik):
    f, g = DATA / f"sec/{cik}.parquet", DATA / f"sec/{cik}.sub.json"
    if f.exists() and g.exists(): return cik, "cached"
    j = get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"); s = get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    import json
    if s: g.write_text(json.dumps({k: s.get(k) for k in ("name", "sic", "sicDescription", "tickers", "formerNames")}))
    if not j: return cik, "nofacts"
    rows = []
    for tax, tags in (("us-gaap", TAGS), ("dei", ["EntityCommonStockSharesOutstanding"])):
        for t in tags:
            for unit, L in j["facts"].get(tax, {}).get(t, {}).get("units", {}).items():
                if unit in ("USD", "shares"): rows += [(t, x.get("start"), x["end"], float(x["val"]), x["form"], x["filed"]) for x in L if x["end"] >= "2014-06-01"]
    pd.DataFrame(rows, columns="tag start end val form filed".split()).to_parquet(f); return cik, "ok"
MANUAL = {"BBT":92230,"BCR":9892,"BHGE":1701605,"BHI":808362,"BK":1390777,"CA":356028,"CBG":1138118,"CBS":813828,"CDAY":1725057,"COG":858470,"COH":1116132,"CTL":18926,"DISCA":1437107,"DISCK":1437107,"DLPH":1521332,"DPS":1418135,"DWDP":1666700,"ENDP":1593034,"ETFC":1015780,"EVHC":1678531,"FB":1326801,"FTR":20520,"GAS":1004155,"GGP":1496048,"HCN":766704,"HCP":765880,"HOT":316206,"HRS":202058,"IPG":51644,"KORS":1530721,"LB":701985,"LM":704051,"LUK":96223,"LVLT":794323,"MMC":62709,"MXIM":743316,"MYL":1623613,"NAVI":1593538,"NOV":1021860,"PAYC":1590955,"PCG":1004980,"PCLN":1075531,"Q":1478242,"RIG":1451505,"SEDG":1419612,"SEE":1012100,"SYMC":849399,"TAP":24545,"TMK":320335,"TSO":50104,"TYC":833444,"UTX":101829,"VFC":103379,"VNO":899689,"WCG":1279363,"WRK":1636023,"WYN":1361658,"XL":875159,"XRAY":818479,"XRX":108772,"ZION":109380,"AIV":922864,"DD":30554}
def ciks():
    D = pd.read_csv(DATA / "sec/cik_auto.csv"); m = D.cik.isna() & D.ticker.isin(list(MANUAL)); D.loc[m, "cik"] = D[m].ticker.map(MANUAL); return D
if __name__ == "__main__":
    L = [int(x) for x in sys.argv[1:]] or sorted(set(ciks().cik.dropna().astype(int)))
    with cf.ThreadPoolExecutor(6) as ex: R = pd.Series(dict(ex.map(one, L)))
    print(R.value_counts()); print(R[R == "nofacts"].index.tolist())
