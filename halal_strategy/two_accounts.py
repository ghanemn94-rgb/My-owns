"""Two separate accounts of $25,000, never mixed: CRYPTO = the user's D1 rule unchanged; STOCKS = half 12-stock halal momentum (exit rank 24), half SPUS, reset every 6 months.
usage: HALAL_DATA=<dir> python3 two_accounts.py  -> results/two_accounts.json   (test window 2021-01-01 .. 2026-12-18; coins incl. dead ones to 2026-11-30)"""
from plan import *
A, B, CAP = "2021-01-01", "2026-12-18", 25000.; MOM = ES.SP(K=12, rank_out=24)
def crypto(x=1, delay=0, D=None, b=B, **k): return EC.run(D or EC.CryptoData(**k), A, b, EC.replace(EC.D1, fee=FC * x, delay=delay), cap=CAP)
def stocks(x=1, delay=0, **k):
    DS = ES.StockData(**k); m = ES.run(DS, A, B, ES.replace(MOM, fee=FS * x, delay=delay), cap=CAP / 2); return mix([m, etf(DS, "SPUS", A, B)], (.5, .5), 6, [FS * x] * 2) * CAP
def full(n): n = n / n.iloc[0] * CAP; q = lambda z: {k: round(float(v), 4) for k, v in row(z, 365).items() if k != "Final"}; return dict(q(n), Final=round(float(n.iloc[-1])), Yearly={int(y): round(float(v), 4) for y, v in yearly(n).items() if y >= 2021}, from_2022=q(sub(n, "2022-01-01")))
JOBS = {"CRYPTO": crypto, "STOCKS": stocks, "CRYPTO 2x costs": lambda: crypto(2), "STOCKS 2x costs": lambda: stocks(2), "CRYPTO +1 day": lambda: crypto(delay=1), "STOCKS +1 day": lambda: stocks(delay=1), "CRYPTO incl. dead coins": lambda: crypto(D=R_.pit_data(), b="2026-11-30")}
def one(k): return k, JOBS[k]()
if __name__ == "__main__":
    with Pool(4) as p: N = dict(p.map(one, JOBS, chunksize=1))
    cal = pd.date_range(A, B); both = sum((N[k] / N[k].iloc[0] * CAP).reindex(cal, method="ffill").fillna(CAP) for k in ("CRYPTO", "STOCKS")); J = {k: full(n) for k, n in N.items()}; J["BOTH, not mixed ($50,000)"] = dict(full(both), Final=round(float(both.iloc[-1])))
    json.dump(J, open(RESULTS / "two_accounts.json", "w"), indent=1); [print(k, json.dumps(v)) for k, v in J.items()]
