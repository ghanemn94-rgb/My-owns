"""Posts of public Telegram relays -> rows for Upbit, Bithumb, Coinbase, Binance (one per post, a list of coins each). No price is used here.
shrimp_notice  : a bot that relays exchange notices within seconds since 2018-01 (Upbit, Bithumb, Coinbase, Binance ...)
bithumb_notice : Bithumb titles since 2022-01;  upbit_news : since 2025-05;  NewListingsFeed : since 2024-10 (what is left of it)
EquationNews (BWEnews), TreeNewsFeed, coin_listings, binance_announcements : several exchanges"""
import json, pathlib, re, sys
import pandas as pd
import parse_binance as PB
TG = pathlib.Path(__file__).resolve().parent.parent / "data" / "news" / "raw" / "tg"
NAME2SYM = {"TRON": "TRX", "Loopring": "LRC", "0X Protocol": "ZRX", "BLOCKv": "VEE", "TrueUSD": "TUSD", "왁스": "WAX"}
FIAT = {"KRW", "USD", "EUR", "GBP", "USDT", "BTC", "ETH", "API", "NFT", "VASP", "UTC", "KST", "ERC", "CODE", "BSC", "BEP", "APP", "PC", "IOS", "OS"}
TOK = re.compile(r"(?<![A-Za-z0-9])([A-Z0-9]{1,12})(?![A-Za-z0-9])")


def posts(ch):
    f = TG / f"{ch}.jsonl"
    if not f.exists(): return []
    P = {}
    for l in open(f, encoding="utf8"):
        p = json.loads(l)
        if p["t"]: P[p["id"]] = p
    return [P[i] for i in sorted(P)]


def ts(p): return pd.Timestamp(p["t"]).tz_convert("UTC").tz_localize(None)


def par_coins(t):
    """tickers inside brackets: (IOST, XNK)  (쎄타토큰 THETA)  코스모스(ATOM)"""
    out = []
    for g in re.findall(r"[\(（]([^()（）]*)[\)）]", t):
        if re.search(r"마켓|부터|예정|안내|완료|업데이트|\d+/\d+|\d+:\d+|시 |오픈|연기|종료|재개|변경|KRW,|구 |기존", g): continue
        for k, v in NAME2SYM.items(): g = g.replace(k, v)
        for w in TOK.findall(g):
            if (re.search(r"[A-Z]", w)) and w not in out: out.append(w)
    return out


def markets(t):
    s = re.sub(r"[\(（][^()（）]*[\)）]", " ", t) + " " + " ".join(g for g in re.findall(r"[\(（]([^()（）]*)[\)）]", t) if "마켓" in g)
    return ",".join(m for m, r in (("KRW", r"원화|KRW"), ("BTC", r"BTC"), ("ETH", r"ETH"), ("USDT", r"USDT")) if re.search(r + r"[^가-힣]{0,14}\s*마켓|" + r + r".{0,12}마켓", s))


LIST = re.compile(r"(마켓|원화|KRW|BTC).{0,40}(추가|상장|오픈 ?예[고정]|신규)|신규 ?상장|신규 ?거래 ?지원|코인 추가|디지털 자산 추가|상장 ?안내|\[상장\]|\[마켓 ?추가\]|상장 준비|거래 ?지원 예정|거래지원 안내|거래 지원 안내")
NOT = re.compile(r"이벤트|에어드랍|스테이킹|점검|사칭|유언비어|루머|사기|허위|상장피|상장 비용|우회 상장|예치|드롭스|\[안내\] BTC, USDT 마켓|BTC 오픈|API 변경|입출금 서비스 오픈|NFT|호가|매수 주문 제한|자산통합|VASP|트래블룰|거래소 추가|연동 마켓|개선|헌터봇|API")
END = re.compile(r"거래 ?지원 ?종료|상장 ?폐지|거래지원종료")


def korean(ex, title):
    """-> kind, subkind, coins, markets"""
    t = title
    if END.search(t): return "delisting", ("market_only" if re.search(r"마켓 거래 ?지원 ?종료|마켓 종료", t) and "종 디지털" not in t else "delist"), par_coins(t) or re.findall(r"\b([A-Z]{2,6})\b(?=.{0,20}종료)", t)[:3], markets(t)
    if re.search(r"유의 ?종목|투자 ?유의", t) and not LIST.search(t): return "other", "caution", par_coins(t), ""
    if NOT.search(t) or not LIST.search(t): return None
    if re.search(r"일시 ?중단|스왑에 따른|심볼 변경|리브랜딩|명칭 변경|액면", t) and not re.search(r"신규|마켓 디지털 자산 추가", t): return None
    c = par_coins(t)
    if not c:
        m = re.match(r"\s*(?:\[[^\]]*\]\s*)*([A-Z0-9]{2,10})\s*상장 ?안내", t); c = [m.group(1)] if m else []
    if not c: return None
    sub = "postponed" if re.search(r"연기|연장", t) else "list"
    if ex == "Bithumb" and len(c) > 1 and len(re.findall(r"마켓", t)) > 1:                              # "A(AA) BTC 마켓, B(BB) 원화 마켓 추가"
        mk, cur = {}, []
        for seg in re.finditer(r"[\(（]([A-Z0-9]{1,12})[\)）]|((?:원화|KRW|BTC|/|,|\s|및)+)마켓", t):
            if seg.group(1): cur.append(seg.group(1))
            elif re.search(r"원화|KRW|BTC", seg.group(2)):
                m = ",".join(x for x, r in (("KRW", "원화|KRW"), ("BTC", "BTC")) if re.search(r, seg.group(2)))
                for x in cur: mk[x] = m
                cur = []
        return "listing", sub, c, mk
    return "listing", sub, c, markets(t)


def clean(s): return re.sub(r"\s*20\d\d-\d\d-\d\d \d\d:\d\d:\d\d.*$", "", s.replace("\n", " ")).strip()


def coinbase(t):
    c = [x for x in re.findall(r"\(\$?([A-Z0-9]{2,10})\)", t) if x not in FIAT | {"UK", "US", "DEX", "TIPS", "RFC", "CCO", "PT", "ERC20"}]
    d = re.findall(r"\$([A-Z0-9]{2,10})\b", t)
    if re.search(r"roadmap", t, re.I): return "roadmap", c or d or re.findall(r"\b([A-Z][A-Z0-9]{1,9})\b(?= added)", t)
    if re.search(r"launching on|is live on|are live on|will launch on|launches on|listed on coinbase spot|added to coinbase spot", t, re.I): return "launch", c or d
    if re.search(r"will add support|adds support|will support|adding support|support for .* (is|are) coming|will be available|will begin trading|trading .*will begin|will list|listing", t, re.I): return "will_add", c or d
    if re.search(r"(now|are|is) available (on|at|in|for)|now live|now trading|available on", t, re.I): return "available", c or d
    m = re.match(r"([A-Z0-9, &]+?)\s+Markets? (?:Open|to|in)", t)
    if m: return "markets_open", [x for x in TOK.findall(m.group(1)) if x not in FIAT]
    return None, []


HEAD = re.compile(r"(?:긴급)?\s*\[?\s*(업비트|Upbit|빗썸|Bithumb|코인베이스|Coinbase|바이낸스|Binance)([^\-]{0,30}?)\]?\s*(공지변경|공지|신규 ?마켓|신규 ?지갑|거래 ?대기|신규 상장|상장 준비|다음글 감지|트윗|API 리스트 추가)(?:\([^)]*\))?\s*(?:\([^)]*단계\))?\s*-?\s*(.*)")


def shrimp():
    out = []
    for p in posts("shrimp_notice"):
        full = p["text"]; x = clean(full); m = HEAD.match(x)
        if not m:
            m2 = re.match(r'title":"(\[.*?\].*?)",?"?$', x)                                          # first format, Upbit only, 2017-12 to 2018-01
            if m2:
                k = korean("Upbit", m2.group(1))
                if k: out.append(dict(exchange="Upbit", ts=ts(p), kind=k[0], subkind=k[1], coins=k[2], markets=k[3], title=m2.group(1), ch="shrimp_notice", id=p["id"], edited=p["edited"], change=False))
            continue
        ex = {"업비트": "Upbit", "빗썸": "Bithumb", "코인베이스": "Coinbase", "바이낸스": "Binance"}.get(m.group(1), m.group(1)); typ = m.group(3).replace(" ", ""); body = m.group(4).strip()
        if "선물" in m.group(2): continue
        r = dict(exchange=ex, ts=ts(p), ch="shrimp_notice", id=p["id"], edited=p["edited"], change=typ == "공지변경", title=body[:300], markets="")
        if typ in ("신규마켓", "API리스트추가"):
            b = re.sub(r"^.*?신규 ?마켓", "", x) if typ == "신규마켓" else body; P = re.findall(r"\b([A-Z0-9]{1,12})[/\-](KRW|BTC|USDT|ETH|USD|EUR|GBP|USDC|BUSD|BNB|TRY|FDUSD)\b", b)
            if typ == "API리스트추가": P = [(c, q) for q, c in re.findall(r"\b(KRW|BTC|USDT|ETH)-([A-Z0-9]{1,12})\b", b)]
            d = {}
            for c, q in P: d.setdefault(c, []).append(q)
            if d and "선물" not in x[:30] and "Futures" not in x[:40]: out.append({**r, "kind": "other", "subkind": "market_live", "coins": list(d), "markets": {c: ",".join(q) for c, q in d.items()}, "title": x[:200]})
            continue
        if typ == "신규지갑":
            c = [w for w in re.findall(r"\(([A-Z0-9]{1,12})\)", x) or TOK.findall(re.sub(r"^.*?신규 ?지갑", "", x).replace("ID ", "ID "))][:6]
            if c: out.append({**r, "kind": "other", "subkind": "wallet_added", "coins": c, "title": x[:200]})
            continue
        if ex in ("Upbit", "Bithumb"):
            b = ("신규 상장 " + body) if typ in ("신규상장", "상장준비") else body
            k = korean(ex, b)
            if typ in ("신규상장", "상장준비"): k = ("listing", "list", par_coins(body), "KRW")
            if k and k[2]: out.append({**r, "kind": k[0], "subkind": k[1], "coins": k[2], "markets": k[3]})
        elif ex == "Coinbase":
            if typ not in ("공지", "공지변경", "트윗"): continue
            k, c = coinbase(p["prev"] if p.get("prev") and "…" in body else body)
            if k and c: out.append({**r, "kind": "listing" if k != "roadmap" else "roadmap", "subkind": k, "coins": c})
        elif ex == "Binance" and typ == "공지" and body: out += _binance(p, body, "shrimp_notice")
    return out


def bithumb_notice():
    out = []
    for p in posts("bithumb_notice"):
        t = p["text"].split("\n")[0].strip(); k = korean("Bithumb", t)
        if k and k[2]: out.append(dict(exchange="Bithumb", ts=ts(p), kind=k[0], subkind=k[1], coins=k[2], markets=k[3], title=t, ch="bithumb_notice", id=p["id"], edited=p["edited"], change=False))
    return out


def upbit_news():
    out = []
    for ch in ("upbit_news", "upbit_listings"):
        for p in posts(ch):
            t = p["text"].split("\n")[0].strip(); k = korean("Upbit", t)
            if k and k[2]: out.append(dict(exchange="Upbit", ts=ts(p), kind=k[0], subkind=k[1], coins=k[2], markets=k[3], title=t, ch=ch, id=p["id"], edited=p["edited"], change=False))
    return out


def new_listings_feed():
    out = []
    for p in posts("NewListingsFeed"):
        t = p["text"].replace("\u200b", "").split("\n")[0]; c = re.findall(r"\$([A-Z0-9]{1,14})\b", t)
        r = dict(ts=ts(p), coins=c, markets="", title=t[:200], ch="NewListingsFeed", id=p["id"], edited=p["edited"], change=False)
        if not c: continue
        m = re.search(r"(listed on|added to|soon on) (Upbit|Bithumb|Coinbase|Binance)( International)?\s*(.*)", t)
        if not m: continue
        ex, rest = m.group(2), m.group(4).lower()
        if m.group(3): out.append({**r, "exchange": "Coinbase", "kind": "futures", "subkind": "intl_perp"}); continue
        if ex in ("Upbit", "Bithumb") and "spot" in rest:
            q = re.search(r"\(([^)]*)\)", m.group(4)); out.append({**r, "exchange": ex, "kind": "listing", "subkind": "list", "markets": q.group(1).replace(" ", "") if q else ""})
        elif ex == "Coinbase": out.append({**r, "exchange": ex, "kind": "roadmap" if "roadmap" in rest else "futures" if "future" in rest else "listing", "subkind": "roadmap" if "roadmap" in rest else "perp" if "future" in rest else "launch"})
        elif ex == "Binance":
            k = "futures" if "future" in rest else "new_spot" if re.search(r"spot|launchpool|hodler|megadrop", rest) else None
            if k: out.append({**r, "exchange": ex, "kind": k, "subkind": "usd_m" if k == "futures" else "hodler" if "hodler" in rest else "launchpool" if "launchpool" in rest else "list"})
    return out


def _row(p, ex, k, sub, c, mk, t, ch, change=False): return dict(exchange=ex, ts=ts(p), kind=k, subkind=sub, coins=c, markets=mk, title=t[:300], ch=ch, id=p["id"], edited=p["edited"], change=change)


def _binance(p, t, ch):
    """one Binance title from any relay -> rows: a stamp row for the matching with the CMS list, and the parsed event itself"""
    t = t.strip().strip('"“”'); r = _row(p, "Binance", "mirror", "", [], "", t, ch)
    m = CODE.search(p["text"] + " " + " ".join(p["links"])); r["code"] = m.group(1) if m else None
    return [r]


def equation_news():
    out = []
    for p in posts("EquationNews"):
        x = p["text"]; L = [l.strip() for l in x.split("\n") if l.strip()]
        if not L: continue
        h = L[0]; body = L[1] if len(L) > 1 else ""
        if h.startswith("[Upbit上新]") or h.upper().startswith("UPBIT LISTING:"):
            t = body if h.startswith("[") else h.split(":", 1)[1].strip()
            m = re.search(r"Market Support for (.*?) ?\(((?:[A-Z]+[, ]*)+) ?Markets?\)", t)
            if m: out.append(_row(p, "Upbit", "listing", "list", par_coins(m.group(1)), m.group(2).replace(" ", ""), t, "EquationNews")); continue
            k = korean("Upbit", t)
            if k and k[2]: out.append(_row(p, "Upbit", k[0], k[1], k[2], k[3], t, "EquationNews"))
        elif h.startswith("Bithumb Listing:"):
            t = h.split(":", 1)[1].strip(); k = korean("Bithumb", t)
            if k and k[2]: out.append(_row(p, "Bithumb", k[0], k[1], k[2], k[3], t, "EquationNews"))
        elif h.startswith("[Coinbase上新]") or h.startswith("COINBASE LISTING:"):
            t = body if h.startswith("[") else h.split(":", 1)[1].strip()
            if re.search(r"custody|removed from|delist|will suspend|will disable", t, re.I): continue
            k, c = coinbase(t)
            if not c and k: c = [w for w in re.findall(r"support for ([A-Z0-9]{2,10})\b", t) if w not in FIAT]
            if k and c: out.append(_row(p, "Coinbase", "roadmap" if k == "roadmap" else "listing", k, c, "", t, "EquationNews"))
        elif h.startswith("[币安重要公告]") or h.startswith("Binance EN:"): out += _binance(p, body if h.startswith("[") else h.split(":", 1)[1], "EquationNews")
    return out


def tree_news():
    out = []
    for p in posts("TreeNewsFeed"):
        L = [l.strip() for l in p["text"].split("\n") if l.strip()]
        if not L: continue
        h = L[0].replace("&amp;", "&").replace("&#39;", "'")
        m = re.match(r"\[(Upbit|Bithumb|Coinbase|Binance)\]\s*(.*)", h)
        if h.startswith(("Binance posted", "Coinbase posted")) and len(L) > 1: ex, t = h.split()[0], L[1].strip('"')
        elif m: ex, t = m.groups()
        elif h.startswith('"'): ex, t = ("Coinbase" if "#Coinbase" in h else "Binance"), h.strip('"').replace("#", "")
        else: continue
        if ex == "Binance": out += _binance(p, t, "TreeNewsFeed"); continue
        if ex == "Coinbase":
            if re.search(r"custody|card|removed|earn|appeared on|coin\(s\)", t, re.I) and not re.search(r"launching on", t): continue
            k, c = coinbase(t)
            if k and c: out.append(_row(p, ex, "roadmap" if k == "roadmap" else "listing", k, c, "", t, "TreeNewsFeed"))
            continue
        if re.search(r"end of|termination|terminated|terminating|ending", t, re.I) and re.search(r"support", t, re.I): continue             # delistings: other sources
        if re.search(r"event|deposit|withdraw|inspection|airdrop|suspen|caution|impersonat|nft|staking|warning|significant|fraud", t, re.I): continue
        if not (re.search(r"market", t, re.I) and re.search(r"\badd|added|addition|listing", t, re.I)): continue
        c = [w for g in re.findall(r"\(([^()]*)\)", t) if not re.search(r"to be|scheduled|\d:\d", g) for w in TOK.findall(g) if re.search(r"[A-Z]", w)]
        if ex == "Bithumb": c += [w for w in re.findall(r"\b([A-Z]{3,6})\b", re.sub(r"\([^()]*\)", " ", t)) if w not in FIAT and w not in c]
        if c: out.append(_row(p, ex, "listing", "list", list(dict.fromkeys(c)), ",".join(q for q, r in (("KRW", r"KRW|Won"), ("BTC", r"BTC"), ("USDT", r"USDT")) if re.search(r + r"[^()]*[Mm]arket", t)), t, "TreeNewsFeed"))
    return out


def coin_listings():
    out = []
    for p in posts("coin_listings"):
        L = [l.strip() for l in p["text"].split("\n") if l.strip()]
        if not L: continue
        h = L[0]; art = L[1].replace("Article:", "").strip() if len(L) > 1 else ""
        if "Bithumb listing" in h or "Bithumb coin listing" in h:
            t = re.sub(r"^상장/?\S*\s*", "[상장] ", art)
            if re.search(r"이벤트 지급|지급 안내|당첨", t): continue
            k = korean("Bithumb", t.replace("이벤트", "").replace("에어드랍", ""))
            if k and k[2] and k[0] == "listing": out.append(_row(p, "Bithumb", k[0], k[1], k[2], k[3], art, "coin_listings"))
        elif "Coinbase" in h:
            t = re.sub(r"^[^A-Za-z]*(Coinbase (article|will list)[^A-Za-z]*(\([A-Z0-9, ]+\))?)", "", h + " " + art).strip(" |🔥"); k, c = coinbase(t)
            if k and c and not re.search("custody|card|earn", t, re.I): out.append(_row(p, "Coinbase", "roadmap" if k == "roadmap" else "listing", k, c, "", t, "coin_listings"))
        elif "Binance" in h:
            t = re.sub(r"^[^A-Za-z]*(Binance (article|listing|support upgrade)[^A-Za-z]*(\([A-Z0-9, ]+\))?)?", "", h) or art.strip(" 🔥")
            if t: out += _binance(p, t, "coin_listings")
    return out


def binance_tg():
    """the official English channel, 2017-07 to now: one post often holds one title and a link"""
    out = []
    for ch in ("binance_announcements",):
        for p in posts(ch):
            for l in p["text"].split("\n")[:3]:
                l = re.sub(r"https?://\S+", "", l).strip(" -–*#")
                if len(l) > 8: out += _binance(p, l, ch); break
    return out


CODE = re.compile(r"binance\.com/[^\s?]*?/(?:announcement|articles)/(?:[a-z0-9\-]*-)?([0-9a-f]{32}|\d{12})")


CN_BAD = re.compile(r"폐지|종료|커스터디|코인베이스 언|월렛|카드|입출금|유의|에어드랍|스테이킹|선물|재단|완료|루머|검토|논의|이체|거래량|상승|하락|급등|이벤트|퀴즈|투자|지수|펀드|ETF|벤처|주식|나스닥|직상장|표준|로드맵|옵션|프리마켓|주문|수수료|의혹|방법|↑|급등|재개|UX|개선|이용자|수첩|밀어|연기|중단|독일|뉴욕|사용자|추정|가능성|촉구|소송|대출|NFT|네트워크 지원|업그레이드")


def coinness():
    """coinnesskr, a Korean news desk that writes one line about most exchange notices one to three minutes later (used to fill the gaps of the bots)"""
    out = []
    for p in posts("coinnesskr"):
        x = p["text"].replace("\n", " ").strip(); m = re.match(r"\[(빗썸|업비트|코인베이스(?: 프로)?)\s*[,，]\s*([^\]]*)\](.*)", x)
        if not m or CN_BAD.search(m.group(2)) or not re.search(r"상장|추가|거래 ?지원", m.group(2)): continue
        ex = {"빗썸": "Bithumb", "업비트": "Upbit"}.get(m.group(1), "Coinbase"); h, b = m.group(2), m.group(3)
        c = [w for w in TOK.findall(h) if re.search(r"[A-Z]", w) and w not in FIAT] or [w for w in par_coins(b[:220])][:4]
        c = [w for w in c if w not in ("BTC", "PRO", "ETF", "SEC", "PT", "USD", "TRC", "ERC", "ERC20", "UX", "PC", "MAU", "PD", "MBC") or f"({w})" in b[:200]]
        if not c or not re.search(r"공지|밝혔|예정|상장", b[:300]): continue
        mk = ",".join(q for q, r in (("KRW", r"원화|KRW"), ("BTC", r"BTC ?마켓|BTC, ?USDT ?마켓"), ("USDT", r"USDT ?마켓")) if re.search(r, h)) or ("KRW" if ex == "Bithumb" else "")
        plan = ex == "Coinbase" and re.search(r"지원 계획|상장 계획|계획", h); out.append(_row(p, ex, "roadmap" if plan else "listing", "roadmap" if plan else "launch" if ex == "Coinbase" else "list", list(dict.fromkeys(c)), mk, x[:200], "coinnesskr"))
    return out


def all_rows(): return pd.DataFrame(coinness() + shrimp() + bithumb_notice() + upbit_news() + new_listings_feed() + equation_news() + tree_news() + coin_listings() + binance_tg())


if __name__ == "__main__":
    R = all_rows(); R.to_pickle(TG / "rows_tmp.pkl")
    P = R[R.ts < "2025"]; print(P.groupby(["ch", "exchange", "kind", "subkind"]).size().to_string())
