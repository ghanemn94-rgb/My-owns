"""SEC Financial Statement Data Sets (public record; hosted copy) -> tidy parquet of filings + selected facts, keyed by acceptance time."""
import requests, sys, os, io, time, zipfile, pandas as pd, numpy as np
from concurrent.futures import ProcessPoolExecutor
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
R = 'dragonlimited/Dragon-Finance-Equities'; B = f'https://huggingface.co/datasets/{R}/resolve/main/'
TAGS = set("""LongTermDebt LongTermDebtNoncurrent LongTermDebtCurrent DebtCurrent ShortTermBorrowings CommercialPaper LongTermDebtAndCapitalLeaseObligations
LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities LongTermDebtAndCapitalLeaseObligationsCurrent ConvertibleNotesPayable ConvertibleNotesPayableNoncurrent ConvertibleNotesPayableCurrent
ConvertibleDebt ConvertibleDebtNoncurrent ConvertibleDebtCurrent ConvertibleLongTermNotesPayable SeniorNotes SeniorNotesNoncurrent SeniorLongTermNotes NotesPayable NotesPayableCurrent LongTermNotesPayable LongTermLineOfCredit LineOfCredit
LinesOfCreditCurrent SecuredDebt UnsecuredDebt OtherLongTermDebt OtherLongTermDebtNoncurrent DebtAndCapitalLeaseObligations DebtLongtermAndShorttermCombinedAmount DebtInstrumentCarryingAmount LoansPayable LoansPayableCurrent OtherShortTermBorrowings
CashAndCashEquivalentsAtCarryingValue CashCashEquivalentsAndShortTermInvestments ShortTermInvestments MarketableSecuritiesCurrent MarketableSecuritiesNoncurrent MarketableSecurities Cash
AvailableForSaleSecuritiesCurrent AvailableForSaleSecuritiesNoncurrent AvailableForSaleSecuritiesDebtSecuritiesCurrent AvailableForSaleSecuritiesDebtSecuritiesNoncurrent AvailableForSaleSecuritiesDebtSecurities AvailableForSaleSecurities HeldToMaturitySecuritiesCurrent
CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents DebtSecuritiesHeldToMaturityAmortizedCostAfterAllowanceForCreditLossCurrent LongTermInvestments OtherShortTermInvestments DebtSecuritiesCurrent
Assets AssetsCurrent Liabilities StockholdersEquity Revenues RevenueFromContractWithCustomerExcludingAssessedTax RevenueFromContractWithCustomerIncludingAssessedTax SalesRevenueNet SalesRevenueGoodsNet SalesRevenueServicesNet
InvestmentIncomeInterest InvestmentIncomeInterestAndDividend InterestAndOtherIncome OtherInterestAndDividendIncome InvestmentIncomeNet InterestAndDividendIncomeOperating InterestIncomeOther InterestIncomeOperating InterestExpense InterestIncomeExpenseNet
NetIncomeLoss EarningsPerShareDiluted EarningsPerShareBasic EarningsPerShareBasicAndDiluted GrossProfit OperatingIncomeLoss NetCashProvidedByUsedInOperatingActivities
WeightedAverageNumberOfDilutedSharesOutstanding WeightedAverageNumberOfSharesOutstandingBasic WeightedAverageNumberOfShareOutstandingBasicAndDiluted EntityCommonStockSharesOutstanding CommonStockSharesOutstanding""".split())
FORMS = {'10-K','10-Q','10-K/A','10-Q/A','10-KT','10-QT','20-F','40-F','6-K','20-F/A','8-K','S-1','S-1/A','10-K405','424B3','S-4'}

def index():
    want = {f"{y}q{q}" for y in range(2013, 2027) for q in range(1, 5)}; found = {}
    s = requests.Session()
    for p in [f'financial-statement-data-sets/{i:04d}.tar' for i in range(3, 9)] + [f'data/sec_financial_statement_sets/{i:04d}.tar' for i in (1, 2, 3)]:
        h = s.head(B + p, allow_redirects=True); u, size, off = h.url, int(h.headers['Content-Length']), 0
        while off < size - 1024:
            b = s.get(u, headers={'Range': f'bytes={off}-{off+511}'}, timeout=30).content
            n = b[:100].rstrip(b'\0').decode('utf8', 'replace')
            if not n: break
            sz = int(b[124:136].rstrip(b'\0 ') or b'0', 8); q = n.replace('./', '').replace('.zip', '')
            if n.endswith('.zip') and q in want and q not in found: found[q] = (p, off + 512, sz)
            off += 512 + ((sz + 511) // 512) * 512
    return found

def job(a):
    q, (p, off, sz) = a; o1, o2 = f'{OUT}/sub_{q}.parquet', f'{OUT}/num_{q}.parquet'
    if os.path.exists(o2): return q, 'cached'
    for k in range(5):
        r = requests.get(B + p, headers={'Range': f'bytes={off}-{off+sz-1}'}, timeout=300)
        if r.status_code == 206 and len(r.content) == sz: break
        time.sleep(4 * (k + 1))
    try: z = zipfile.ZipFile(io.BytesIO(r.content))
    except zipfile.BadZipFile: return q, 'BAD', r.status_code, len(r.content), sz, r.content[:60]
    sub = pd.read_csv(z.open('sub.txt'), sep='\t', dtype=str, usecols=['adsh','cik','name','sic','countryba','form','period','fy','fp','filed','accepted','instance'], encoding='utf-8', encoding_errors='replace', quoting=3)
    sub = sub[sub.form.isin(FORMS)]; keep = set(sub.adsh); parts = []
    for ch in pd.read_csv(z.open('num.txt'), sep='\t', dtype=str, chunksize=400_000, encoding='utf-8', encoding_errors='replace', quoting=3, on_bad_lines='warn'):
        ok = ch.tag.isin(TAGS) & ch.adsh.isin(keep)
        for c in ('coreg', 'segments'):
            if c in ch: ok &= ch[c].isna()
        ch = ch[ok]; parts.append(ch[['adsh','tag','ddate','qtrs','uom','value']])
    n = pd.concat(parts); n['value'] = pd.to_numeric(n.value, errors='coerce'); n['qtrs'] = n.qtrs.astype(int)
    sub.to_parquet(o1); n.dropna(subset=['value']).drop_duplicates(['adsh','tag','ddate','qtrs','uom']).to_parquet(o2)
    return q, len(sub), len(n)

if __name__ == '__main__':
    ix = index(); print(len(ix), 'quarters', sorted(ix)[0], sorted(ix)[-1], flush=True)
    with ProcessPoolExecutor(1) as ex:
        for r in ex.map(job, sorted(ix.items())): print(*r, flush=True)
