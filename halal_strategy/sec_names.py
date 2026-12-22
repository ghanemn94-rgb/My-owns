"""CIK for every historical member: current list has CIKs; the rest by company-name match on SEC XBRL frames."""
import re, time, requests, pandas as pd, concurrent.futures as cf
from common import DATA, SP500
from fetch_yahoo import intervals
UA = {"User-Agent": "halal-backtest-research/1.0"}
def frame(p):
    r = requests.get(f"https://data.sec.gov/api/xbrl/frames/us-gaap/Assets/USD/{p}.json", headers=UA, timeout=60)
    return pd.DataFrame(r.json()["data"])[["cik", "entityName"]] if r.status_code == 200 else pd.DataFrame()
STOP = r"\b(INC|CORP|CORPORATION|CO|COMPANY|COMPANIES|PLC|LTD|LIMITED|THE|HOLDINGS?|GROUP|NV|SA|LLC|LP|DE|NEW|CLASS [AB]|TRUST|INCORPORATED|INTERNATIONAL|INTL|MD|PA|NY|OH|AG|SE)\b"
def norm(s):
    s = re.sub(r"\(.*?\)|/.*?/", " ", str(s).upper()).replace("&", " AND ").replace("’", "'")
    s = re.sub(r"[^A-Z0-9 ]", "", s.replace("-", " ").replace(".COM", "COM")); return re.sub(r"\s+", " ", re.sub(STOP, " ", s)).strip()
if __name__ == "__main__":
    ps = [f"CY{y}Q{q}I" for y in range(2015, 2026) for q in (4, 2)]
    with cf.ThreadPoolExecutor(4) as ex: F = pd.concat(ex.map(frame, ps)).drop_duplicates()
    F.to_parquet(DATA / "sec/names.parquet"); F["n"] = F.entityName.map(norm)
    cur = pd.read_csv(SP500 / "S&P 500 Current Components.csv"); ck = dict(zip(cur.Symbol, cur.CIK))
    iv = intervals(); rows = []
    byn = F.groupby("n").cik.agg(lambda x: sorted(set(x)))
    for t, co, s, e in zip(iv.ticker, iv.company, iv.start_date, iv.end_date):
        if t in ck and pd.isna(e): rows.append((t, co, s, e, ck[t], "current")); continue
        n = norm(co); c = byn.get(n)
        rows.append((t, co, s, e, c[0] if c and len(c) == 1 else None, "name" if c and len(c) == 1 else ("multi:" + str(c) if c else "none")))
    D = pd.DataFrame(rows, columns="ticker company start end cik how".split()); D.to_csv(DATA / "sec/cik_auto.csv", index=False)
    print(D.how.str[:5].value_counts()); b = D[D.cik.isna()]
    for _, r in b.iterrows():
        k = norm(r.company).split(); h = F[F.n.str.startswith(k[0] if k else "~")].drop_duplicates("cik")
        print(r.ticker, "|", r.company, "|", r.how if r.how != "none" else "", "|", "; ".join(f"{a}={b_}" for a, b_ in zip(h.cik, h.entityName))[:230])
