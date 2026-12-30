"""حزمة القرار الأسبوعي: كل ما كان معروفاً لحظة إغلاق جلسة الإشارة، ولا شيء بعدها."""
import datetime as dt
import html
import math
import re
import statistics as st
import urllib.parse

from ..arms import rotation
from ..core import NY, UTC, DeskError, cfg, close_at, day, shift
from . import net

SERIES = {"^VIX": "VIX equity volatility index", "^TNX": "US 10-year Treasury yield, percent", "DX-Y.NYB": "US dollar index", "CL=F": "WTI crude oil, USD"}
FED = "https://www.federalreserve.gov/newsevents/pressreleases/"
WANTED = ("Business and economy", "International relations", "Politics and elections", "Armed conflicts and attacks")


class Sources:
    """المصادر العامة بلا مفتاح. كل واحد يعيد القيم بتواريخها، والقص يتم في packet."""

    def series(self, sym):
        now = dt.datetime.now(UTC)
        q = f"{urllib.parse.quote(sym)}?period1={int((now - dt.timedelta(700)).timestamp())}&period2={int(now.timestamp())}&interval=1d"
        r = net.get_json(f"https://query2.finance.yahoo.com/v8/finance/chart/{q}")["chart"]["result"][0]
        return {dt.datetime.fromtimestamp(t, NY).date(): c for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c}

    def mvrv(self):
        a = (dt.datetime.now(UTC) - dt.timedelta(400)).date()
        r = net.get_json(f"https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics=CapMVRVCur&frequency=1d&page_size=1000&start_time={a}")
        return {day(x["time"]): float(x["CapMVRVCur"]) for x in r["data"]}

    def fed(self):
        """[(وقت النشر، النص)] لبيانات لجنة السوق المفتوحة."""
        out = []
        for y in (2025, 2026):
            page = net.get(f"{FED}{y}-press-fomc.htm").decode("utf-8", "ignore")
            links = sorted(set(re.findall(rf"monetary({y}\d{{4}}[a-z])\.htm[^>]*>(?:\s|<[^>]+>)*Federal Reserve issues FOMC statement", page)))
            if not links:
                raise DeskError(f"لا بيانات للفيدرالي في {y}")
            out += [statement(k, net.get(f"{FED}monetary{k}.htm").decode("utf-8", "ignore")) for k in links]
        return sorted(out)

    def events(self, d, asof):
        """(وقت النسخة، النص) لصفحة أحداث يوم d كما كانت محفوظة عند asof."""
        q = urllib.parse.urlencode({"action": "query", "format": "json", "prop": "revisions", "titles": f"Portal:Current events/{d.year} {d:%B} {d.day}", "rvprop": "timestamp|content",
                                    "rvslots": "main", "rvlimit": 1, "rvstart": asof.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "rvdir": "older"})
        page = next(iter(net.get_json("https://en.wikipedia.org/w/api.php?" + q, gap=0.4, tries=60)["query"]["pages"].values()))
        if not page.get("revisions"):
            return None
        r = page["revisions"][0]
        return dt.datetime.fromisoformat(r["timestamp"]), r["slots"]["main"]["*"]


def statement(k, page):
    """(وقت النشر، النص) من صفحة بيان. صيغة غير معروفة توقف العمل، ولا يُسقط البيان بصمت."""
    t = html.unescape(re.sub(r"\s+", " ", re.sub(r"<!--.*?-->|<[^>]+>", " ", page, flags=re.S)))
    m = re.search(r"Federal Reserve issues FOMC statement For release at (\d+):(\d\d) p\.m\. E[SD]T(.*?)For media inquiries", t)
    text = re.sub(r"^\s*Share[\s>-]*", "", m[3]).strip() if m else ""
    if len(text) < 300:
        raise DeskError(f"بيان الفيدرالي {k} بصيغة غير معروفة")
    return dt.datetime.combine(dt.datetime.strptime(k[:8], "%Y%m%d"), dt.time(int(m[1]) % 12 + 12, int(m[2])), NY), text


def plain(wiki, limit):
    """الأقسام المطلوبة من صفحة الأحداث، بلا روابط ولا مصادر. الحد لكل قسم، فلا يأكل قسم طويل ما بعده."""
    x = re.sub(r"<!--.*?-->|<ref.*?(?:/>|</ref>)", "", wiki, flags=re.S)
    x = re.sub(r"\[https?://[^\]]*\]", "", x)
    x = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", x)
    parts = re.split(r"^\s*(?:;|''')\s*([A-Z][^'\n]*?)\s*(?:''')?\s*$", x, flags=re.M)
    by = dict(zip(parts[1::2], parts[2::2]))
    out = []
    for name in WANTED:
        lines = [re.sub(r"\s+", " ", re.sub(r"^\*+|'{2,}|\{\{.*?\}\}|\}\}", "", s)).strip() for s in by.get(name, "").splitlines()]
        if lines := [s for s in lines if s]:
            text = html.unescape(" / ".join(lines))
            out.append(f"{name}: " + (text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + " …"))
    return "\n".join(out)


def week_after(d):
    """آخر جلسة في الأسبوع التالي لجلسة الإشارة d."""
    d = shift(d, 1)
    while shift(d, 1).isocalendar()[:2] == d.isocalendar()[:2]:
        d = shift(d, 1)
    return d


pct = lambda x: f"{x * 100:+.1f}%"


def packet(view, src, signal, events=True):
    """نص الحزمة. المؤشرات تتوقف عند الجلسة السابقة، لأن بعضها يغلق بعد إغلاق الأسهم."""
    a, now = cfg("readers")["allocator"], close_at(signal)
    if view.asof != now.astimezone(UTC):
        raise DeskError("نافذة السوق ليست عند وقت القرار")
    lag = cfg("arms")["R1"]["delay_sessions"]
    out = [f"Decision date: {signal} (US market close)", f"Holding week: close of {shift(signal, lag)} to close of {shift(week_after(signal), lag)}", "", "PAST TOTAL RETURNS (trading sessions)"]
    for s, c in rotation.prices(view, signal, 253, cfg("arms")["R1"]["funds"]).items():
        vol = st.stdev([math.log(y / x) for x, y in zip(c[-22:], c[-21:])]) * math.sqrt(252)
        out.append(f"{s}: " + ", ".join(f"{n}d {pct(c[-1] / c[-1 - n] - 1)}" for n in (1, 5, 10, 21, 63, 126, 252)) + f"; vs 50d average {pct(c[-1] / st.fmean(c[-50:]) - 1)}, vs 200d average {pct(c[-1] / st.fmean(c[-200:]) - 1)}"
                   f"; below 252d high {pct(c[-1] / max(c) - 1)}; 21d volatility {vol * 100:.0f}% a year")
    out += ["", "MACRO (previous session)"]
    for sym, name in SERIES.items():
        c = [v for d, v in sorted(src.series(sym).items()) if d < signal]
        if len(c) < 64:
            raise DeskError(f"تاريخ {sym} ناقص")
        out.append(f"{name}: {c[-1]:.2f}; 5 sessions ago {c[-6]:.2f}, 21 ago {c[-22]:.2f}, 63 ago {c[-64]:.2f}")
    m = [v for d, v in sorted(src.mvrv().items()) if d < signal]
    if len(m) < 91:
        raise DeskError("تاريخ MVRV ناقص")
    out.append(f"Bitcoin market value to realized value: {m[-1]:.2f}; 30 days ago {m[-31]:.2f}, 90 days ago {m[-91]:.2f}")
    said = [(t, x) for t, x in src.fed() if t <= now][-2:]
    if len(said) < 2:
        raise DeskError("بيانات الفيدرالي ناقصة")
    out += ["", "LAST TWO FEDERAL RESERVE STATEMENTS"] + [f"{t:%Y-%m-%d}: {x[:2500]}" for t, x in said]
    if events:
        out += ["", "WORLD EVENTS, BY DAY"]
        for i in range(a["event_days"] - 1, -1, -1):
            d = signal - dt.timedelta(i)
            if r := src.events(d, now):
                if r[0] > now:
                    raise DeskError(f"نسخة أحداث {d} أحدث من وقت القرار")
                out.append(f"[{d}] {plain(r[1], a['max_chars_per_section']) or 'none listed'}")
            elif i:
                raise DeskError(f"لا صفحة أحداث ليوم {d}")
    return "\n".join(out)
