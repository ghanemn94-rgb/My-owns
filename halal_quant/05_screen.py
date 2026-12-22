"""Point-in-time AAOIFI (Std. 21) screen. Every ratio uses only filings accepted by 16:00 ET of day t.
 debt/mcap <= 30% | (cash + interest-bearing securities)/mcap <= 30% | interest income/(revenue+interest income) <= 5% | halal business activity.
usage: 05_screen.py PANELDIR YHDIR"""
import sys, json, numpy as np, pandas as pd
PD, YH = sys.argv[1:3]
C, DV, F = [np.load(f'{PD}/px_{k}.npy') for k in ('c', 'dv', 'F')]; dates = pd.DatetimeIndex(pd.read_parquet(f'{PD}/dates.parquet').d); meta = pd.read_parquet(f'{PD}/meta.parquet')
T, NS = C.shape; uc = np.array(sorted(meta.cik.unique())); N = len(uc); ci = pd.Series(range(N), uc); col = ci.reindex(meta.cik).values
fac = pd.read_parquet(f'{PD}/facts.parquet'); fil = pd.read_parquet(f'{PD}/filings.parquet')

# ---- business screen: SIC ranges + named companies whose *business* fails (not performance-related, applied to all dates) ----
BAD = [(1040,1049),(2010,2015),(2082,2085),(2100,2199),(3480,3489),(3720,3732),(3760,3769),(3795,3795),(3812,3812),(4400,4481),(4830,4841),(5140,5141),(5180,5182),(5300,5412),(5810,5813),(5912,5912),(6000,6799),(7000,7011),(7320,7323),(7810,7841),(7900,7999)]
NAMED = set("""META FB GOOGL GOOG AMZN NFLX ROKU APP PLTR AXON UBER ABNB BKNG PCLN EXPE TRIP CVNA RKLB MSTR MTCH IACI IAC SNAP PINS TWTR RBLX EA TTWO ATVI ZNGA GLUU SCPL U PLTK SKLZ PLYA DKNG PENN RSI GENI LNW SGMS IGT EVRI AGS ACEL
V MA PYPL SQ XYZ AXP GPN FIS FISV FI FLT CPAY WU MGI WEX EEFT AFRM SOFI UPST COIN HOOD TOST LC GDOT EVTC BILL MQ PAYO RPAY FOUR TSS VNTV WP HPY DLO NCNO TREE ENVA CURO OPRT MCO SPGI MHFI MSCI FICO MORN TRU EFX
LMT NOC GD RTN LHX HRS LLL HII LDOS SAIC CACI BAH MANT KTOS AVAV SWBI AOBC RGR OLN VSTO KBR PSN PRSP DRS MRCY BWXT CW HEI TDG TDY HON GE TXT BA SPR HXL PLTR BBAI AI OSK
MO PM RAI LO VGR UVV TPB CRON TLRY CGC ACB SNDL MJ GRWG SMG STZ TAP BF.B SAM DEO MGPI EPC NAPA
CCL RCL NCLH LIND LYV MSG MSGS MSGE SPHR EDR TKO WWE DIS CMCSA CMCS.A FOX FOXA TWX VIAB VIAC PARA WBD DISCA DISCK DISC.A LGF.A LGF.B AMCX SIRI SPOT WMG CNK AMC IMAX NWSA NWS NYT
WYNN LVS MGM CZR ERI BYD RRR CHDN MCRI GDEN PNK ISLE MPEL FLL HLT MAR H IHG WYN WH CHH PLNT RICK
TSN HRL PPC SFM KR SWY WFM SYY USFD PFGC CORE UNFI CHEF SPTN BYND SAFM CALM JBS SEB HSH LW BGS CAG CPB KHC KRFT GIS POST PF
WMT COST TGT DG DLTR FIVE OLLI BIG PSMT BJ CVS WBA WAG RAD M JWN KSS DDS SHOP DASH_ GRUB WTRH
SEZL KPLT PRG AAN UPBD RCII KMX VRM EVOP CATM PAYS EVER ENV HQY LFIN FTFT Z ZG BID
GME FNKO BBIG GRND RDDT RUM GAN PLBY EB IPG OMC YHOO AOL ETSY GRPN EBAY
RCAT ONDS UMAC XLS POWW SPWH CAB ASO DKS BGFV
CASY MUSA CART TWNK K KLG TKAT MOXC
RIOT MARA CLSK HUT BITF CIFR WULF IREN CORZ BTBT SQM_ NEM RGLD GOLD KGC AEM HL CDE""".split())
sic = fil.sort_values('accepted').drop_duplicates('cik', keep='last').set_index('cik').sic.reindex(meta.cik).astype('float')
sich = fil.assign(s=pd.to_numeric(fil.sic, errors='coerce')).groupby('cik').s.agg(lambda s: s.dropna().unique().tolist())
isbad = lambda s: any(a <= s <= b for a, b in BAD)
th = pd.read_parquet(f'{PD}/ticker_hist.parquet').groupby('cik').ticker.agg(lambda s: set(s.astype(str)))
biz = np.array([not (np.isnan(s) or isbad(s)) for s in sic.values]) & np.array([not (th.get(c, set()) & NAMED) for c in meta.cik])
biz &= ~meta.name.fillna('').str.contains(r'\bBANK|BANC|INSURANCE|CASINO|BREW|DISTILL|WINER|TOBACCO|CANNABIS|ACQUISITION CORP|\bTRUST\b|\bFUND\b|ETF|GOLD\b|\bREIT\b|FINANCIAL|LENDING|MORTGAGE|\bLP\b|\bL\.?P\.?$|PARTNERS LP', regex=True).values
usinc = fil.sort_values('accepted').drop_duplicates('cik', keep='last').set_index('cik').countryba.reindex(meta.cik)
print('securities', NS, 'pass business', biz.sum())

# ---- facts per filing ----
fac['ddate'] = pd.to_datetime(fac.ddate); fac['period'] = pd.to_datetime(fac.period)
B = fac[(fac.qtrs == 0) & (fac.ddate == fac.period)].sort_values('value').drop_duplicates(['adsh', 'tag'], keep='last').pivot(index='adsh', columns='tag', values='value')
mx = lambda *t: B.reindex(columns=t).max(axis=1); z = lambda s: s.fillna(0)
tot = mx('LongTermDebt', 'LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities', 'DebtLongtermAndShorttermCombinedAmount', 'DebtAndCapitalLeaseObligations')
non = mx('LongTermDebtNoncurrent', 'LongTermDebtAndCapitalLeaseObligations', 'ConvertibleNotesPayableNoncurrent', 'ConvertibleDebtNoncurrent', 'ConvertibleLongTermNotesPayable', 'SeniorNotesNoncurrent', 'SeniorLongTermNotes', 'LongTermNotesPayable', 'LongTermLineOfCredit', 'OtherLongTermDebtNoncurrent')
cur = mx('DebtCurrent'); lcur = mx('LongTermDebtCurrent', 'LongTermDebtAndCapitalLeaseObligationsCurrent', 'ConvertibleNotesPayableCurrent', 'ConvertibleDebtCurrent', 'NotesPayableCurrent', 'LoansPayableCurrent'); st = mx('ShortTermBorrowings', 'CommercialPaper', 'OtherShortTermBorrowings', 'LinesOfCreditCurrent')
gen = mx('SeniorNotes', 'NotesPayable', 'SecuredDebt', 'UnsecuredDebt', 'LineOfCredit', 'ConvertibleNotesPayable', 'ConvertibleDebt', 'LoansPayable', 'OtherLongTermDebt', 'DebtInstrumentCarryingAmount')
debt = pd.concat([z(tot) + z(st), z(non) + z(cur), z(non) + z(lcur) + z(st), z(gen)], axis=1).max(axis=1); nodebt = tot.isna() & non.isna() & cur.isna() & lcur.isna() & st.isna() & gen.isna()
c0 = mx('CashAndCashEquivalentsAtCarryingValue', 'Cash'); c0 = c0.fillna(mx('CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents')); sti = mx('ShortTermInvestments', 'MarketableSecuritiesCurrent', 'AvailableForSaleSecuritiesCurrent', 'AvailableForSaleSecuritiesDebtSecuritiesCurrent', 'HeldToMaturitySecuritiesCurrent', 'DebtSecuritiesHeldToMaturityAmortizedCostAfterAllowanceForCreditLossCurrent', 'OtherShortTermInvestments', 'DebtSecuritiesCurrent')
lti = mx('MarketableSecuritiesNoncurrent', 'AvailableForSaleSecuritiesNoncurrent', 'AvailableForSaleSecuritiesDebtSecuritiesNoncurrent'); alls = mx('MarketableSecurities', 'AvailableForSaleSecuritiesDebtSecurities', 'AvailableForSaleSecurities')
cash = pd.concat([z(mx('CashCashEquivalentsAndShortTermInvestments')) + z(lti), z(c0) + z(sti) + z(lti), z(c0) + z(alls)], axis=1).max(axis=1)
FL = fac[(fac.qtrs > 0) & (fac.ddate == fac.period)]
REV = ['Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'RevenueFromContractWithCustomerIncludingAssessedTax', 'SalesRevenueNet', 'SalesRevenueGoodsNet', 'SalesRevenueServicesNet']; INT = ['InvestmentIncomeInterest', 'InterestIncomeOther', 'InvestmentIncomeInterestAndDividend', 'OtherInterestAndDividendIncome', 'InterestIncomeOperating', 'InterestAndDividendIncomeOperating']
rev = FL[FL.tag.isin(REV)].groupby(['adsh', 'qtrs']).value.max().rename('rev').reset_index().sort_values('qtrs').drop_duplicates('adsh', keep='last').set_index('adsh')      # longest window = YTD / annual
ii = FL[FL.tag.isin(INT)].groupby(['adsh', 'qtrs']).value.max().rename('ii').reset_index(); ii = rev.reset_index()[['adsh', 'qtrs']].merge(ii, on=['adsh', 'qtrs']).set_index('adsh').ii
ie = FL[FL.tag == 'InterestExpense'].assign(a=lambda d: d.value * 4 / d.qtrs).groupby('adsh').a.last()
sh = FL[FL.tag.isin(['WeightedAverageNumberOfDilutedSharesOutstanding', 'WeightedAverageNumberOfSharesOutstandingBasic', 'WeightedAverageNumberOfShareOutstandingBasicAndDiluted'])].sort_values(['adsh', 'qtrs']).groupby('adsh').value.max()
f = fil[['adsh', 'cik', 'form', 'period', 'accepted']].set_index('adsh'); f = f[f.cik.isin(set(ci.index))]
f = f.assign(debt=debt, nodebt=nodebt, cash=cash, rev_a=rev.rev * 4 / rev.qtrs, qtrs=rev.qtrs, ii_a=ii * 4 / rev.qtrs, ie=ie, sh=sh, assets=mx('Assets')).dropna(subset=['assets'])
f['debt'] = np.where(f.nodebt.astype(bool) & (f.ie > 0), f.ie / 0.06, f.debt)                       # no debt tag but interest expense -> imply debt at 6%
irx = json.load(open(f'{YH}/irx.json'))['chart']['result'][0]; tb = pd.Series(irx['indicators']['quote'][0]['close'], pd.to_datetime(irx['timestamp'], unit='s').normalize()).dropna() / 100
f['accepted'] = f.accepted.astype('datetime64[ns]'); tb.index = tb.index.astype('datetime64[ns]'); f = f.sort_values('accepted'); f['tb'] = pd.merge_asof(f[['accepted']], tb.rename('tb').rename_axis('d').reset_index(), left_on='accepted', right_on='d').tb.values
f['ii_e'] = f.ii_a.fillna(f.cash * f.tb)                                                              # undisclosed -> estimate cash x T-bill yield (conservative)
f['ii_ratio'] = f.ii_e / (f.rev_a.clip(lower=0) + f.ii_e + 1.0); f.loc[~(f.rev_a > 0), 'ii_ratio'] = 1.0
f['shm'] = f.groupby('cik').sh.transform(lambda s: s.ffill())
# ---- to daily matrices ----
eff = f.accepted.where(f.accepted.dt.hour < 16, f.accepted + pd.Timedelta('1D')).dt.normalize(); f['t'] = dates.searchsorted(eff); f['j'] = f.cik.map(ci); f = f[(f.t < T)]
def daily(v, tol=140):
    m = np.full((T, N), np.nan); m[f.t.values, f.j.values] = v; return pd.DataFrame(m).ffill(limit=tol).values
Fs = pd.DataFrame(F).ffill().bfill().fillna(1.0).values; Fff = np.ones((T, N))
alive = ~np.isnan(C)
for k in np.argsort(alive.sum(0)): Fff[:, col[k]] = Fs[:, k]                                             # longest-lived line sets the share basis
shares_adj = f.shm.values * Fff[f.t.values, f.j.values]
SH = daily(shares_adj)[:, col]; c20 = pd.DataFrame(C).ffill(limit=5).rolling(20, min_periods=5).mean().values; MC = SH * c20
dr, cr, ir = daily(f.debt.values)[:, col] / MC, daily(f.cash.values)[:, col] / MC, daily(f.ii_ratio.values)[:, col]
adv = pd.DataFrame(DV).rolling(20, min_periods=15).median().values
sane = (MC > 5e7) & (adv / MC < 0.5) & (adv / MC > 1e-5)
fin = (dr <= .30) & (cr <= .30) & (ir <= .05) & sane
halal = fin & biz[None, :]
np.savez(f'{PD}/screen.npz', halal=halal, biz=biz, dr=dr.astype('f4'), cr=cr.astype('f4'), ir=ir.astype('f4'), mc=MC.astype('f4'), adv=adv.astype('f4'))
f.reset_index()[['adsh', 'cik', 'form', 'period', 'accepted', 't', 'j', 'debt', 'cash', 'rev_a', 'qtrs', 'ii_ratio', 'sh', 'assets']].to_parquet(f'{PD}/fund.parquet')
liq = adv > 1e7
for y in range(2014, 2027):
    k = dates.year == y
    if k.any(): print(y, 'liquid', int((liq & ~np.isnan(C))[k].sum(1).mean()), '| biz ok', int((liq & biz)[k].sum(1).mean()), '| +debt', int((liq & biz & (dr <= .3))[k].sum(1).mean()), '| halal', int((halal & liq)[k].sum(1).mean()))
