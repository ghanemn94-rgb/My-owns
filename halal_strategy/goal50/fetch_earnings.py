"""Earnings announcement times (8-K item 2.02, acceptance time) and reported quarterly EPS / net income / operating income from the SEC. Free, no key.
usage: HALAL_DATA=<dir> python3 fetch_earnings.py   -> $HALAL_DATA/earn/ann.parquet (cik, accepted_utc, filed), $HALAL_DATA/earn/eps.parquet (cik, tag, start, end, val, form, filed)"""
import os, time, glob, threading, pathlib, requests, pandas as pd
from concurrent.futures import ThreadPoolExecutor
D = pathlib.Path(os.environ["HALAL_DATA"]); (D / "earn").mkdir(exist_ok=True); UA = {"User-Agent": "halal-backtest-research/1.0"}; L = threading.Lock(); T = [0.]
def get(u):
    for k in range(6):
        with L: w = max(0, T[0] + .125 - time.time()); T[0] = time.time() + w                  # at most 8 requests a second
        time.sleep(w)
        try: r = requests.get(u, headers=UA, timeout=60)
        except requests.RequestException: time.sleep(2 ** k); continue
        if r.status_code == 200: return r.json()
        if r.status_code == 404: return None
        time.sleep(2 ** k)
    raise RuntimeError(u)
def pick(c, b): return [(c, a, f) for a, f, fo, it in zip(b["acceptanceDateTime"], b["filingDate"], b["form"], b["items"]) if fo == "8-K" and "2.02" in it]
def one(c):
    j = get(f"https://data.sec.gov/submissions/CIK{c:010d}.json"); A, E = [], []
    if j:
        A += pick(c, j["filings"]["recent"])
        for f in j["filings"]["files"]:
            if f["filingTo"] >= "2014-01-01": A += pick(c, get("https://data.sec.gov/submissions/" + f["name"]))
    for t in ("EarningsPerShareDiluted", "NetIncomeLoss", "OperatingIncomeLoss"):
        k = get(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{c:010d}/us-gaap/{t}.json")
        for u in (k or {}).get("units", {}).values(): E += [(c, t, x.get("start"), x["end"], x["val"], x["form"], x["filed"]) for x in u]
    return A, E
if __name__ == "__main__":
    C = sorted(int(pathlib.Path(f).stem) for f in glob.glob(str(D / "sec/*.parquet")) if pathlib.Path(f).stem.isdigit())
    with ThreadPoolExecutor(8) as ex: R = list(ex.map(one, C))
    a = pd.DataFrame([x for r in R for x in r[0]], columns=["cik", "accepted_utc", "filed"]).drop_duplicates(); e = pd.DataFrame([x for r in R for x in r[1]], columns="cik tag start end val form filed".split()).drop_duplicates()
    a["accepted_utc"] = pd.to_datetime(a.accepted_utc, utc=True); a.to_parquet(D / "earn/ann.parquet"); e.to_parquet(D / "earn/eps.parquet"); print(len(C), "companies", len(a), "announcements", a.filed.min(), a.filed.max(), len(e), "facts")
