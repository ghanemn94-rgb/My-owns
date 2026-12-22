"""Point-in-time AAOIFI screen (Shariah Standard 21) for every entity in the panel.
 1. business activity (SIC + explicit list)   2. interest-bearing debt / market cap  <= 30%
 3. interest-bearing cash+securities / mcap <= 30%   4. interest income / revenue <= 5%
Every accounting number is used only from the day AFTER it was filed with the SEC. Market cap = trailing 252d mean of
split-adjusted price x latest reported share count (mcap_mode='spot' for the alternative)."""
import json, numpy as np, pandas as pd, sys
from common import DATA
from sec_facts import ciks
PRED = {1841666: [6769], 4281: [], 1730168: [1649338, 1441634], 1996862: [1144519], 2115436: [34088], 1636023: [1732845], 108772: [1770450], 1699150: []}
FIN = lambda s: 6000 <= s < 6500
EX_SIC = {1040, 2082, 2111, 2011, 2015, 3760, 3812, 3721, 3730, 3480, 4833, 4841, 7841, 7900, 7990, 7011, 4400, 5812, 5810, 6141, 6162, 6199, 7311}
EX_TICK = set("""BF.B STZ TAP KHC RTX UTX LLL COL TXT AXON LDOS CSRA FLIR HRS LHX TDY NWS NWSA FOX FOXA ECHO SATS VICI HST CASY V MA PYPL FIS FI FISV BR
GPN WU CPAY FLT TSS XYZ SQ JKHY MTCH SPGI MCO MSCI EFX DNB YHOO HRB TPR_ TTWO EA ATVI NAVI""".split())
KEEP_TICK = {"GRMN"}
# Stricter activity list, aligned with the AAOIFI classification published in the user's broker app (46 names checked 2026-12):
# groceries/variety/drug stores (alcohol, tobacco, pork), airlines and travel booking, REIT tenants, ad-funded and mixed platforms.
STRICT_SIC = {5411, 5331, 5912, 4512, 4700, 5140, 6798}
STRICT_TICK = set("AMZN META FB GOOG GOOGL MSFT APP TTD TWTR RDDT PLTR UBER EBAY ABNB HON HONA SYY DPZ ABBV AGN".split())

def asof_table(cik, preds):
    fr = [pd.read_parquet(DATA / f"sec/{c}.parquet") for c in [cik] + preds if (DATA / f"sec/{c}.parquet").exists()]
    f = pd.concat(fr); f["end"] = pd.to_datetime(f.end); f["filed"] = pd.to_datetime(f.filed); f["start"] = pd.to_datetime(f.start)
    f = f[(f.filed >= f.end) & (f.filed <= f.end + pd.Timedelta(days=800))].sort_values(["filed", "end"]); return f

DEBT_TOTAL = ["LongTermDebt", "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities", "DebtLongtermAndShorttermCombinedAmount"]
DEBT_NC = ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations", "ConvertibleNotesPayableNoncurrent", "ConvertibleDebtNoncurrent", "SeniorLongTermNotes", "SeniorNotes", "LongTermNotesPayable", "ConvertibleLongTermNotesPayable", "UnsecuredDebt", "LongTermLineOfCredit", "ConvertibleNotesPayable", "OtherLongTermDebtNoncurrent", "LongTermLoansPayable", "SecuredDebt", "NotesPayable", "LoansPayable"]
DEBT_C = ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent", "NotesPayableCurrent", "LoansPayableCurrent"]
ST = ["ShortTermBorrowings", "CommercialPaper", "OtherShortTermBorrowings"]
CASH = ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "Cash"]
STI = ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent", "AvailableForSaleSecuritiesCurrent"]
LTI = ["MarketableSecuritiesNoncurrent", "AvailableForSaleSecuritiesDebtSecuritiesNoncurrent", "AvailableForSaleSecuritiesNoncurrent", "LongTermInvestments"]
REV = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueGoodsNet"]
INC = ["InvestmentIncomeInterest", "InterestIncomeOther", "InvestmentIncomeInterestAndDividend", "InterestIncomeNonoperating"]

def ratios(f):
    """dict per filing date -> debt, cash-like, revenue, interest income, shares: using only facts filed up to that date"""
    f = f.drop_duplicates(["tag", "start", "end", "val"], keep="first")          # a repeated comparative adds nothing new
    out = []; dates = sorted(f[f.tag == "Assets"].filed.unique()); inst = f[f.start.isna()]; dur = f[f.start.notna()].copy(); dur["d"] = (dur.end - dur.start).dt.days
    ann = dur[(dur.d > 340) & (dur.d < 385)]
    for d in dates:
        i = inst[inst.filed <= d]; bs = i[i.tag == "Assets"].end.max(); lim = bs - pd.Timedelta(days=380)
        i = i[(i.end <= bs) & (i.end > lim)]; pass
        # latest 'end' per tag, latest filing for that end; stale tags (not in latest balance sheet) only used if no fresher tag in the group
        i2 = i.sort_values(["end", "filed"]).drop_duplicates("tag", keep="last").set_index("tag")
        def grp(tags, how=max):
            x = i2[i2.index.isin(tags)]
            if x.empty: return np.nan
            x = x[x.end == x.end.max()]; return how(x.val)
        tot, nc, cur, st, dc = grp(DEBT_TOTAL), grp(DEBT_NC), grp(DEBT_C), grp(ST), grp(["DebtCurrent"])
        n0 = lambda v: 0.0 if v is None or np.isnan(v) else v
        debt = max(n0(tot) + n0(st), n0(nc) + max(n0(cur) + n0(st), n0(dc))); known = not all(np.isnan(v) for v in (tot, nc, cur, st, dc))
        cash = max(n0(grp(CASH)) + n0(grp(STI)), n0(grp(["CashCashEquivalentsAndShortTermInvestments"]))) + n0(grp(LTI))
        a = ann[(ann.filed <= d) & (ann.end > d - pd.Timedelta(days=560))].sort_values(["end", "filed"])
        def an(tags, how=max):
            x = a[a.tag.isin(tags)]
            if x.empty: return np.nan
            x = x[x.end == x.end.max()].drop_duplicates("tag", keep="last"); return how(x.val)
        rev, inc, ie = an(REV), an(INC), an(["InterestExpense", "InterestPaidNet", "InterestPaid"])
        if not known and ie and ie > 0: debt = ie / .045        # debt exists but is tagged with a custom element: infer it
        s = f[(f.filed <= d) & (f.end > d - pd.Timedelta(days=420))]; sh = np.nan; sd = pd.NaT
        for tag in ("EntityCommonStockSharesOutstanding", "WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic", "CommonStockSharesOutstanding"):
            x = s[s.tag == tag]
            if len(x) and x.end.max() > d - pd.Timedelta(days=200):
                x = x[x.end == x.end.max()]; x = x[x.filed == x.filed.max()]; sh, sd = x.val.max(), (x.end.max() if tag == "EntityCommonStockSharesOutstanding" else x.filed.max()); break
        out.append((d, bs, debt, known, cash, rev, inc, sh, sd))
    return pd.DataFrame(out, columns="filed bs debt known cash rev inc sh shdate".split())

def _job(c):
    try: return c, ratios(asof_table(c, PRED.get(c, [])))
    except Exception as e: return c, repr(e)
def build_ratios():
    from multiprocessing import Pool
    L = sorted(set(ciks().cik.dropna().astype(int)) | {4281, 1466258, 1039101, 1681459})
    keep = [c for c in L if not FIN(int(json.load(open(DATA / f"sec/{c}.sub.json"))["sic"] or 0))]
    with Pool(4) as p: R = dict(p.imap_unordered(_job, keep, chunksize=4))
    bad = {c: r for c, r in R.items() if isinstance(r, str)}; print("ratio tables:", len(R), "errors:", bad)
    pd.to_pickle({c: r for c, r in R.items() if not isinstance(r, str)}, DATA / "ratios.pkl")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "ratios": build_ratios(); sys.exit()
    P = pd.read_pickle(DATA / "panel.pkl"); T, px = P["T"], P["px"].ffill(limit=5); cal = px.index
    from build_prices import load_yahoo, rename_map
    D = ciks(); D["start"] = pd.to_datetime(D.start); key = {(r.ticker, r.start): r.cik for r in D.itertuples()}
    irx = load_yahoo("^IRX").c.reindex(cal).ffill() / 100
    cik_of = {}; yh = {}; fcache = pd.read_pickle(DATA / "ratios.pkl")
    MANUAL_CIK = {("ARNC", "2016-11-01"): 4281, ("IR", "OLD"): 1466258, ("LLL", "2004-12-01"): 1039101, ("FTI", "TechnipFMC"): 1681459}
    ent_ok = pd.DataFrame(False, index=cal, columns=px.columns); act = pd.Series("", index=px.columns)
    R_d, R_c, R_i = (pd.DataFrame(np.nan, index=cal, columns=px.columns) for _ in range(3))
    arg = sys.argv[1] if len(sys.argv) > 1 else "strict"; spot = arg == "spot"; loose = arg == "base"
    for r in T.itertuples():
        a = r.start; b = r.end if pd.notna(r.end) else cal[-1] + pd.Timedelta(days=1)
        if b < pd.Timestamp("2016-12-01"): continue
        cik = key.get((r.ticker, a), key.get((r.ticker, T[(T.ticker == r.ticker)].start.min()), np.nan))
        if r.ticker == "ARNC" and a < pd.Timestamp("2020-01-01"): cik = 4281
        if r.ticker == "IR" and r.entity == "TT": cik = 1466258
        if r.ticker == "LLL": cik = 1039101
        if r.ticker == "FTI" and pd.Timestamp(a) >= pd.Timestamp("2017-01-01"): cik = 1681459
        if np.isnan(cik): act[r.entity] = "no SEC filings"; continue
        cik = int(cik); cik_of[r.entity] = cik; s = json.load(open(DATA / f"sec/{cik}.sub.json")); sic = int(s["sic"] or 0)
        if r.ticker not in KEEP_TICK and (FIN(sic) or sic in EX_SIC or r.ticker in EX_TICK or sic == 0 or (not loose and (sic in STRICT_SIC or r.ticker in STRICT_TICK))): act[r.entity] = f"activity:{sic} {s['sicDescription']}"; continue
        q = fcache.get(cik, pd.DataFrame())
        if q.empty: act[r.entity] = "no facts"; continue
        # share counts -> split-adjusted units so they match the split-adjusted price
        if r.entity not in yh: yh[r.entity] = load_yahoo(r.entity) if r.src.startswith("Y") else None
        y = yh[r.entity]; sf = (y.sf if y is not None else pd.Series(1.0, index=cal))
        adj = np.array([sf.asof(x) if pd.notna(x) and x >= sf.index[0] else (sf.iloc[0] if pd.notna(x) else np.nan) for x in q.shdate]); q = q.assign(sha=q.sh * adj)
        if r.entity.startswith("TECH~"): q["sha"] = np.where(q.shdate < pd.Timestamp("2022-11-30"), q.sh * 4, q.sh)
        z = q.drop_duplicates("filed", keep="last").set_index("filed"); z.index = z.index + pd.Timedelta(days=1)      # usable the day after filing
        z = z.reindex(z.index.union(cal)).ffill().reindex(cal); age = pd.Series(cal, index=cal) - pd.to_datetime(z.bs)
        p = px[r.entity] if spot else px[r.entity].rolling(252, min_periods=60).mean(); mc = p * z.sha.astype(float)
        inc = z.inc.astype(float).fillna(z.cash.astype(float) * irx); m = (cal >= a - pd.Timedelta(days=0)) & (cal < b)
        d1, c1, i1 = z.debt.astype(float) / mc, z.cash.astype(float) / mc, inc / z.rev.astype(float)
        good = (d1 <= .30) & (c1 <= .30) & (i1 <= .05) & (age.dt.days < 300)
        ent_ok.loc[m, r.entity] = good.values[m]; act[r.entity] = act[r.entity] or "screened"
        R_d[r.entity], R_c[r.entity], R_i[r.entity] = d1, c1, i1
    pd.to_pickle(dict(ok=ent_ok, act=act, debt=R_d, cash=R_c, inc=R_i, cik=pd.Series(cik_of)), DATA / {"spot": "sharia_spot.pkl", "base": "sharia_base.pkl"}.get(arg, "sharia.pkl"))
    n = (ent_ok & P["member"]).sum(axis=1); print("mode", arg, "compliant members/yr:", n["2017":].groupby(n["2017":].index.year).mean().round(0).to_dict())
    print("activity excluded:", act.str.startswith("activity").sum(), "no data:", act[act.isin(["no facts", "no SEC filings", ""])].index.tolist())
    t = pd.Timestamp("2026-12-18"); mem = P["member"].loc[t]; L = [e for e in mem.index[mem] if act[e] == "screened"]
    big = "NVDA AAPL MSFT GOOG GOOGL AMZN META AVGO TSLA LLY JNJ XOM PG HD KO MRK ABBV CSCO ORCL AMD ADBE CRM TMO ABT QCOM TXN INTU ISRG MU LRCX KLAC AMAT PANW CRWD ANET PLTR APP SMCI NEM FCX VRT GEV WDC STX".split()
    print(pd.DataFrame({k: v.loc[t, [b for b in big if b in v.columns]] for k, v in dict(debt=R_d, cash=R_c, inc=R_i, ok=ent_ok).items()}).T.astype(float).round(2).to_string())
