"""الأخبار بتوقيتاتها، وتحويلها إلى حزمة واحدة لكل سهم في كل جلسة."""
import datetime as dt
import email.utils
import hashlib
import html
import re
import urllib.error
import urllib.parse
import xml.etree.ElementTree as ET

from ..core import NY, UTC, DeskError, cfg, close_at, open_at, shift
from . import net

EARNINGS = re.compile(r"\b(first|second|third|fourth|1st|2nd|3rd|4th)[- ]quarter\b.*\b(results?|earnings)|\bQ[1-4]\b.*\b(results?|earnings|EPS)\b|\b(quarterly|full[- ]year|fiscal)\b.*\bresults\b", re.I)
iso = lambda t: t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
clean = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def alpaca(start, end, symbols, content=False):
    out = []
    for i in range(0, len(symbols), 40):
        token = ""
        while token is not None:
            q = {"start": iso(start), "end": iso(end), "limit": 50, "sort": "asc", "symbols": ",".join(symbols[i:i + 40]), "include_content": str(content).lower()}
            r = net.get_json("https://data.alpaca.markets/v1beta1/news?" + urllib.parse.urlencode(q | ({"page_token": token} if token else {})))
            out += [{"id": str(x["id"]), "at": x["created_at"], "edited": x["updated_at"], "symbols": x["symbols"], "head": clean(x["headline"]),
                     "body": clean(x.get("content") or x.get("summary"))} for x in r["news"]]
            token = r.get("next_page_token")
    return list({x["id"]: x for x in out}.values())


def polygon(start, end, symbols, content=False):
    out, want = [], set(symbols)
    url = "https://api.polygon.io/v2/reference/news?" + urllib.parse.urlencode({"published_utc.gte": iso(start), "published_utc.lte": iso(end), "order": "asc", "limit": 1000})
    while url:
        r = net.get_json(url, gap=12.5)               # الحد المجاني خمسة طلبات في الدقيقة
        out += [{"id": x["id"], "at": x["published_utc"], "edited": x["published_utc"], "symbols": x["tickers"], "head": clean(x["title"]),
                 "body": clean(x.get("description"))} for x in r.get("results", []) if want & set(x["tickers"])]
        url = r.get("next_url")
    return out


def rss(start, end, symbols, content=False):
    """بلا مفتاح: آخر 20 عنواناً فقط لكل سهم، فالأسهم المزدحمة تفقد أخبار أول الليل."""
    out, bad = [], 0
    for s in symbols:
        try:
            root = ET.fromstring(net.get(f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={urllib.parse.quote(s)}&region=US&lang=en-US", gap=1.0, tries=3))
        except (OSError, ET.ParseError):
            bad += 1
            if bad > max(5, len(symbols) * 0.2):
                raise DeskError("مصدر العناوين متعطل، وهذا ليس يوماً بلا أخبار") from None
            continue
        for x in root.iter("item"):
            t = email.utils.parsedate_to_datetime(x.findtext("pubDate"))
            if start < t <= end:
                k = hashlib.sha256((x.findtext("link") or x.findtext("title")).encode()).hexdigest()[:16]
                out.append({"id": f"{s}-{k}", "at": iso(t), "edited": iso(t), "symbols": [s], "head": clean(x.findtext("title")), "body": clean(x.findtext("description"))})
    return out


PROVIDERS = {"alpaca": alpaca, "polygon": polygon, "rss": rss}


def provider():
    """أول مصدر يعمل فعلاً."""
    now = dt.datetime.now(UTC)
    for name in ("alpaca", "polygon"):
        try:
            if name == "alpaca":
                alpaca(now - dt.timedelta(hours=3), now, ["AAPL"])
            else:
                net.get_json("https://api.polygon.io/v2/reference/news?limit=1")
            return name
        except (urllib.error.HTTPError, OSError, KeyError):
            continue
    return "rss"


def window(session):
    """من إغلاق الجلسة السابقة إلى ما قبل الافتتاح بتسعين دقيقة."""
    return close_at(shift(session, -1)), open_at(session) - dt.timedelta(minutes=cfg("readers")["news"]["cutoff_minutes_before_open"])


def packets(items, symbols, start, end, max_chars, only=None):
    """حزمة لكل سهم. تُسقط الأخبار المعدّلة بعد القطع، والنشرات المجمّعة، والمكرر."""
    parse = lambda t: dt.datetime.fromisoformat(t.replace("Z", "+00:00"))
    c, by = cfg("readers")["news"], {}
    for x in sorted(items, key=lambda x: x["at"]):
        if not start < parse(x["at"]) <= end or parse(x["edited"]) > end or len(x["symbols"]) > c["max_symbols_per_item"]:
            continue
        if only and not only.search(x["head"]):
            continue
        for s in set(x["symbols"]) & set(symbols):
            by.setdefault(s, []).append(x)
    out = []
    for s in sorted(by):
        seen, lines = set(), [f"Ticker: {s}"]
        for x in by[s]:
            key = re.sub(r"\W+", "", x["head"].lower())[:80]
            if key in seen:
                continue
            seen.add(key)
            lines.append(f"[{parse(x['at']).astimezone(NY):%Y-%m-%d %H:%M} New York] {x['head']}\n{x['body']}".strip())
        out.append({"symbol": s, "ids": sorted(x["id"] for x in by[s]), "text": "\n\n".join(lines)[:max_chars]})
    return out
