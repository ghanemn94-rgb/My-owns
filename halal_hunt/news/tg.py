"""Polite scraper of public Telegram previews (t.me/s/<channel>). Raw posts go to data/news/raw/tg/<channel>[__q].jsonl
Usage: python tg.py CHANNEL [min_id] [query]     (walks back from the newest post with ?before=N; resumable)
       python tg.py all CHANNEL CHANNEL ...     (whole channels, side by side, at most 4.5 requests a second in total)"""
import html, json, pathlib, re, sys, time, urllib.parse, urllib.request
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "news" / "raw" / "tg"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) research-script"}


def get(url, tries=6):
    for k in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read().decode("utf8", "replace")
        except Exception as e: err = e; time.sleep(3 * (k + 1))
    raise err


def parse(page):
    out = []
    for blk in re.split(r'<div class="tgme_widget_message_wrap', page)[1:]:
        m = re.search(r'data-post="([^"/]+)/(\d+)"', blk)
        if not m: continue
        t = re.findall(r'<time datetime="([^"]+)" class="time"', blk) or re.findall(r'<time datetime="([^"]+)"', blk)
        x = re.search(r'<div class="tgme_widget_message_text[^>]*>(.*?)</div>', blk, re.S)
        s = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "\n", x.group(1)))) if x else ""
        links = re.findall(r'href="(https?://[^"]+)"', x.group(1)) if x else []
        fwd = re.search(r'tgme_widget_message_forwarded_from_name"[^>]*>(.*?)</', blk, re.S)
        prev = re.search(r'link_preview_title"[^>]*>(.*?)</div>', blk, re.S)
        out.append(dict(ch=m.group(1), id=int(m.group(2)), t=t[-1] if t else None, edited=bool(re.search(r'tgme_widget_message_meta">\s*edited', blk)),
                        text=s, links=links[:6], fwd=html.unescape(re.sub("<[^>]+>", "", fwd.group(1))) if fwd else None,
                        prev=html.unescape(re.sub("<[^>]+>", "", prev.group(1))).strip() if prev else None))
    return out


def crawl(ch, min_id=1, q=None, pause=0.25, tag=None):
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / (ch + ("__" + (tag or re.sub(r"\W+", "_", q)) if q else "") + ".jsonl")
    seen = {json.loads(l)["id"] for l in open(f, encoding="utf8")} if f.exists() else set()
    done = f.with_suffix(".done"); before = None if (not seen or done.exists()) else min(seen)
    n0 = len(seen); empty = 0
    with open(f, "a", encoding="utf8") as fh:
        while True:
            p = {}
            if before: p["before"] = before
            if q: p["q"] = q
            P = parse(get(f"https://t.me/s/{ch}" + ("?" + urllib.parse.urlencode(p) if p else "")))
            new = [x for x in P if x["id"] not in seen]
            for x in new: fh.write(json.dumps(x, ensure_ascii=False) + "\n"); seen.add(x["id"])
            fh.flush()
            if not P: break
            lo = min(x["id"] for x in P)
            if (before and lo >= before) or lo <= min_id or (done.exists() and not new): break
            before = lo; time.sleep(pause)
    done.touch(); print(ch, q, "posts", len(seen), "new", len(seen) - n0, "min id", min(seen) if seen else None, flush=True)


def crawl_parallel(chs, rate=4.5, workers=8, ranges=None):
    """Random access: ?before=N returns the (up to) 20 posts below N, so pages can be fetched side by side at a fixed total rate."""
    import threading
    from concurrent.futures import ThreadPoolExecutor
    OUT.mkdir(parents=True, exist_ok=True); L = threading.Lock(); nxt = [time.time()]
    def slot():
        with L:
            w = max(nxt[0], time.time()); nxt[0] = w + 1 / rate
        time.sleep(max(0, w - time.time()))
    for ch in chs:
        f = OUT / (ch + ".jsonl"); seen = {json.loads(l)["id"] for l in open(f, encoding="utf8")} if f.exists() else set()
        top = max(x["id"] for x in parse(get(f"https://t.me/s/{ch}"))); fh = open(f, "a", encoding="utf8"); bad = []
        cov = OUT / (ch + ".cov"); done = set(map(int, cov.read_text().split())) if cov.exists() else set(); cf = open(cov, "a")
        def one(b):
            slot()
            try: P = parse(get(f"https://t.me/s/{ch}?before={b}"))
            except Exception as e: bad.append((b, repr(e))); return
            with L:
                for x in P:
                    if x["id"] not in seen: fh.write(json.dumps(x, ensure_ascii=False) + "\n"); seen.add(x["id"])
                fh.flush(); cf.write(f"{b}\n"); cf.flush()
        B = [b for b in range(top + 1, 1, -20) if b not in done] if not done else [b for b in range(max(done), 1, -20) if b not in done] + list(range(top + 1, max(done), -20))
        if ranges: B = [b for lo, hi in ranges for b in range(hi, lo, -20) if b not in done]
        t0 = time.time()
        with ThreadPoolExecutor(workers) as ex: list(ex.map(one, B))
        print(ch, "top", top, "posts", len(seen), "pages", len(B), "failed", bad[:5], len(bad), f"{time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "all": crawl_parallel(sys.argv[2:])
    else: crawl(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1, sys.argv[3] if len(sys.argv) > 3 else None, tag=sys.argv[4] if len(sys.argv) > 4 else None)
