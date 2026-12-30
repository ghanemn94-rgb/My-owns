"""فحوص الجودة: التكرار، الناقص، الترجمة، الأرقام بدون دراسة، الرخص، والروابط. تنبه وما تغير شي."""

from __future__ import annotations

import ipaddress
import json
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

from .search import norm
from . import KINDS
from .store import STATES, VERIFIED, Store, state

TARGET = dict(technique=25, mistake=250, cause=250, correction=250, drill=150, scenario=100, study=50, video=100, term=30, movement=15, indicator=100, choice=30, rule=None)
LICENCE = {"A": "commercial", "B": "commercial with credit", "C": "research only", "D": "reference and link only", "E": "unknown or restricted"}
AR = re.compile(r"[ء-ي]")


def _pairs(x):
    if isinstance(x, dict):
        if set(x) == {"en", "ar"}:
            yield x
        else:
            for v in x.values():
                yield from _pairs(v)
    elif isinstance(x, list):
        for v in x:
            yield from _pairs(v)


def _grams(s: str) -> set:
    w = norm(s).split()
    return set(zip(w, w[1:])) | {(a,) for a in w}


def same(items: list[dict], most: float = 0.8) -> list[tuple[str, str, float]]:
    """عنصرين من نفس النوع كلامهم شبه واحد."""
    out = []
    for kind in {x["kind"] for x in items} - {"metric", "plan", "dataset", "term", "zone", "indicator", "rule"}:
        G = [(x["id"], _grams(x["name"]["en"] + " " + " ".join(p["en"] for p in _pairs(x["body"]) if kind != "mistake" or p["en"] != "")[:600])) for x in items if x["kind"] == kind]
        for i, (a, ga) in enumerate(G):
            for b, gb in G[i + 1:]:
                if ga and gb and min(len(ga), len(gb)) / max(len(ga), len(gb)) >= most and (v := len(ga & gb) / len(ga | gb)) >= most:
                    out.append((a, b, round(v, 2)))
    return sorted(out)


def conflicts(live: list[dict], links: list[dict]) -> list[dict]:
    """قاعدتين ممكن تنطبق مع بعض، وحدة تفضل ضربة والثانية تتركها. وما كتبه شخص إنه متعارض. القرار ينعرض معه السببين، وما نخفي واحد."""
    ids = {x["id"]: x for x in live}
    out = [dict(a=l["src"], b=l["dst"], over="", how="said") for l in links if l["rel"] == "contradicts" and l["src"] in ids and l["dst"] in ids]
    P = {(l["src"], l["rel"], l["dst"]) for l in links if l["rel"] in ("prefers", "avoids") and l["src"] in ids}
    for a, r, x in sorted(P):
        for b, r2, y in sorted(P):
            if r == "prefers" and r2 == "avoids" and x == y:
                A, B = ids[a]["body"]["when"], ids[b]["body"]["when"]
                if all(set(A[k]) & set(B[k]) for k in A.keys() & B.keys()):
                    out.append(dict(a=a, b=b, over=x, how="found"))
    return out


def holes(live: list[dict]) -> dict:
    """وش ينقص المعرفة نفسها، مو الروابط."""
    by = lambda k: [x for x in live if x["kind"] == k]
    return dict(rule_number=[x["id"] for x in by("rule") if "not confirmed" in x["body"].get("ref", "")], rule_old=[x["id"] for x in by("rule") if x["evidence"] == "official_older"],
                not_measured=[x["id"] for x in by("indicator") if (x["body"].get("method") or {}).get("app") == "no"], no_effect=[x["id"] for x in by("mistake") if not x["body"].get("effect")], own_words=[x["id"] for x in live if state(x) == "ai_unverified"])


def report(store: Store) -> dict:
    d = store.dump()
    live = [x for x in d["items"] if x["active"] and x["status"] not in ("rejected", "deprecated", "draft")]
    ids = {x["id"]: x for x in live}
    src = {s["id"]: s for s in d["sources"]}
    rel = Counter((l["src"], l["rel"]) for l in d["links"] if l["src"] in ids and l["dst"] in ids)
    rel += Counter((l["dst"], "<" + l["rel"]) for l in d["links"] if l["src"] in ids and l["dst"] in ids)
    by = lambda k: [x for x in live if x["kind"] == k]
    need = {"mistake": ("affects", "caused_by", "fixed_by"), "correction": ("practised_by",), "drill": ("trains",), "scenario": ("involves", "exposes"), "study": ("informs",), "technique": ("<affects", "<trains", "shown_in")}
    gaps = {k: {r: [x["id"] for x in by(k) if not rel[x["id"], r] and not (k == "study" and x["body"].get("topic"))] for r in R} for k, R in need.items()}
    words = [x for x in live if x["kind"] not in ("video", "dataset")]
    lang = [x["id"] for x in words if not AR.search(x["name"]["ar"]) or any(not p["ar"].strip() or not p["en"].strip() or not AR.search(p["ar"]) and len(p["en"]) > 12 for p in _pairs(x["body"]))]
    # نسبة مئوية لازم وراها دراسة أو مصدر يقولها
    pct = [x["id"] for x in words if x["kind"] != "study" and re.search(r"\d+\s*%", json.dumps(x["body"])) and not x["sources"]]
    lic = [s["id"] for s in d["sources"] if s["class"] in "AB" and not s["licence"].startswith(("CC BY", "CC0", "MIT", "Public"))]
    copied = [x["id"] for x in by("dataset") if x["body"].get("got") == "yes" and x["body"]["class"] in "CDE"]
    T = {t["id"]: dict(name=t["name"], category=t["category"], level=t["level"], mistakes=rel[t["id"], "<affects"], drills=rel[t["id"], "<trains"], scenarios=rel[t["id"], "<involves"], studies=rel[t["id"], "<informs"], videos=rel[t["id"], "shown_in"], ok=t["evidence"] in VERIFIED) for t in by("technique")}
    kinds = {k: dict(n=len(by(k)), sourced=sum(x["evidence"] in VERIFIED or x["evidence"] == "study_full" for x in by(k)), states=dict(Counter(state(x) for x in d["items"] if x["active"] and x["kind"] == k)), reviewed=sum(x["status"] in ("coach_reviewed", "approved") for x in by(k)), target=TARGET.get(k)) for k in KINDS}
    return dict(
        kinds=kinds, techniques=T, states={k: sum(v["states"].get(k, 0) for v in kinds.values()) for k in STATES}, conflicts=conflicts(live, d["links"]), holes=holes(live), gaps=gaps, untranslated=lang, percent_without_source=pct, licence_mismatch=lic, restricted_downloaded=copied, duplicates=same(live),
        no_source=[x["id"] for x in live if not x["sources"] and x["kind"] in ("technique", "mistake", "correction", "scenario", "study", "video")], disagree=[x["id"] for x in live if x["evidence"] == "conflicting"],
        status=dict(Counter(x["status"] for x in d["items"] if x["active"])), category=dict(Counter(x["category"] for x in live)), licence=dict(sorted(Counter(s["class"] for s in d["sources"]).items())),
        sources=len(src), links=len(d["links"]), broken=[s["id"] for s in d["sources"] if s["http"] and s["http"] >= 400 and s["http"] not in (401, 403, 429)], blocked=sum(s["http"] in (401, 403, 429) for s in d["sources"]), checked=sum(s["http"] is not None for s in d["sources"]),
        updated=max((x["updated_at"] for x in d["items"]), default=0), bytes=store.db.path.stat().st_size, imports=store.imports(),
    )


def _public(host: str) -> bool:
    """ما نفتح عناوين داخلية من سيرفر التطبيق."""
    try:
        return all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(host, 443))
    except (OSError, ValueError):
        return False


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None      # التحويل نعتبره شغال، وما نتبعه


def probe(url: str, resolve: bool = True) -> int | None:
    """رقم رد الموقع. None يعني ما قدرنا نوصل، وهذا ما يعني إن الرابط خربان."""
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" or not u.hostname or resolve and not urllib.request.getproxies().get("https") and not _public(u.hostname):
        return None
    if u.hostname == "www.youtube.com" and u.path == "/watch":
        url = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url, safe="")
    try:
        with urllib.request.build_opener(_Stay).open(urllib.request.Request(url, headers={"User-Agent": "link-check/1.0"}), timeout=12) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return 200 if e.code in (301, 302, 303, 307, 308) else e.code
    except (OSError, ValueError):
        return None


def check_urls(store: Store, most: int = 40, pause: float = 1.0) -> dict:
    """الأقدم فحصاً أول. ثانية بين كل طلبين لنفس الموقع."""
    last: dict[str, float] = {}
    n = Counter()
    for s in sorted(store.sources(), key=lambda s: s["checked_at"] or 0)[:most]:
        host = urllib.parse.urlparse(s["url"]).hostname or ""
        time.sleep(max(0.0, last.get(host, 0) + pause - time.monotonic()))
        code = probe(s["url"])
        last[host] = time.monotonic()
        n["unreachable" if code is None else "ok" if code < 400 else "blocked" if code in (401, 403, 429) else "broken"] += 1
        if code is not None:
            store.set_http(s["id"], code)
    return dict(n)
