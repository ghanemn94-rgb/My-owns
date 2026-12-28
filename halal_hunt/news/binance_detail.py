"""Full text of the Binance articles that name a listing, launch, futures launch, new pair or delisting -> data/news/raw/binance_detail.jsonl (resumable)"""
import json, pathlib, re, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
RAW = pathlib.Path(__file__).resolve().parent.parent / "data" / "news" / "raw"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) research-script"}
WANT = re.compile(r"\blists?\b|listing|launchpool|launchpad|hodler|megadrop|introducing|delist|removal|cease|\badds?\b|will add|open trading|opens trading|perpetual|trading pair", re.I)


def text(node):
    if isinstance(node, list): return "".join(map(text, node))
    if node.get("node") == "text": return node.get("text", "")
    s = text(node.get("child") or []); return s + ("\n" if node.get("tag") in ("p", "li", "h1", "h2", "h3", "tr", "br", "td") else "")


def one(a):
    u = "https://www.binance.com/bapi/composite/v1/public/cms/article/detail/query?articleCode=" + a["code"]
    for k in range(4):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40))["data"]
            if d is None: return dict(id=a["id"], code=a["code"], text=None)
            b = d.get("body") or ""
            try: b = text(json.loads(b))
            except Exception: b = re.sub(r"<[^>]+>", " ", b)
            time.sleep(.45)
            return dict(id=a["id"], code=a["code"], publishDate=d.get("publishDate"), pairs=d.get("pairs"), text=re.sub(r"[ \xa0]+", " ", b.replace("&nbsp;", " "))[:6000])
        except Exception as e: err = repr(e); time.sleep(3 * (k + 1))
    return dict(id=a["id"], code=a["code"], error=err)


if __name__ == "__main__":
    f = RAW / "binance_detail.jsonl"; have = {json.loads(l)["code"] for l in open(f, encoding="utf8")} if f.exists() else set(); todo = {}
    for c in (48, 161, 49, 93, 128):
        for l in open(RAW / f"binance_cms_{c}.jsonl", encoding="utf8"):
            a = json.loads(l)
            if a["code"] not in have and (c in (48, 161) or WANT.search(a["title"])): todo[a["code"]] = a
    print("todo", len(todo), flush=True)
    with open(f, "a", encoding="utf8") as fh, ThreadPoolExecutor(3) as ex:
        for i, d in enumerate(ex.map(one, todo.values())):
            if "error" in d: print(d); continue
            fh.write(json.dumps(d, ensure_ascii=False) + "\n")
            if i % 500 == 0: fh.flush(); print(i, flush=True)
    print("done")
