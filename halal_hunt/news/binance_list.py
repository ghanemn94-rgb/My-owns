"""Download the full article list of Binance's announcement catalogues (public JSON) to data/news/raw/binance_cms_<catalog>.jsonl
48 = New Cryptocurrency Listing, 161 = Delisting, 49 = Latest Binance News, 93 = Latest Activities, 128 = Crypto Airdrop"""
import json, pathlib, sys, time, urllib.request
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "news" / "raw"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) research-script"}


def get(cat, page, size=50):
    u = f"https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&pageNo={page}&pageSize={size}&catalogId={cat}"
    for k in range(5):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40))["data"]["catalogs"]
            return d[0] if d else {"articles": [], "total": 0}
        except Exception as e: err = e; time.sleep(3 * (k + 1))
    raise err


for cat in sys.argv[1:]:
    seen, p, tot = {}, 1, None
    while True:
        d = get(cat, p); A = d.get("articles") or []; tot = d.get("total")
        for a in A: seen[a["id"]] = a
        if not A or p > 400: break
        p += 1; time.sleep(0.25)
    with open(OUT / f"binance_cms_{cat}.jsonl", "w", encoding="utf8") as f:
        for a in sorted(seen.values(), key=lambda a: a["releaseDate"]): f.write(json.dumps(a, ensure_ascii=False) + "\n")
    print(cat, d.get("catalogName"), "total", tot, "got", len(seen), "pages", p, flush=True)
