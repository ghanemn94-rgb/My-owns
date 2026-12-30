"""مكتبة البادل: كل شي في شكل واحد. عنصر (ضربة، غلط، سبب، تصحيح، تمرين، موقف، قياس، دراسة، فيديو، قالب، بيانات) + روابط + مصادر.

المحتوى من ملفات content/*.txt ومن kb.json وتمارين المباريات. هنا نجمعها ونتأكد منها، والتخزين في store.py.
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

import yaml

from .. import knowledge as K
from .text import read

HERE = Path(__file__).parent / "content"
VERSION = "1.0.0"
KINDS = ("technique", "mistake", "cause", "correction", "drill", "scenario", "metric", "study", "video", "plan", "dataset", "rule", "term", "movement", "indicator", "action", "choice", "zone", "phase")
PRE = dict(rule="l", term="n", movement="f", indicator="i", action="a", choice="h", zone="z", phase="o", technique="t", mistake="m", cause="r", correction="c", drill="d", scenario="s", metric="k", study="e", video="v", plan="p", dataset="b")
# الروابط المسموحة: (من، العلاقة، إلى). أي رابط غيرها غلط
RELS = {
    ("technique", "requires", "technique"), ("technique", "alternative", "technique"), ("technique", "shown_in", "video"),
    ("mistake", "affects", "technique"), ("mistake", "caused_by", "cause"), ("mistake", "fixed_by", "correction"), ("mistake", "measured_by", "metric"),
    ("correction", "practised_by", "drill"), ("drill", "trains", "technique"), ("drill", "measured_by", "metric"),
    ("scenario", "involves", "technique"), ("scenario", "exposes", "mistake"), ("study", "informs", "technique"),
    ("rule", "exception_to", "rule"), ("rule", "forbids", "action"), ("term", "part_of", "term"), ("term", "means", "technique"), ("movement", "supports", "technique"), ("movement", "alternative", "movement"), ("movement", "spoiled_by", "mistake"),
    ("indicator", "shows", "technique"), ("indicator", "reveals", "mistake"), ("action", "uses", "technique"), ("action", "needs", "movement"), ("choice", "prefers", "action"), ("choice", "avoids", "action"), ("choice", "based_on", "scenario"), ("choice", "based_on", "mistake"), ("choice", "based_on", "technique"), ("scenario", "suggests", "action"), ("phase", "covered_by", "movement"),
} | {(k, "contradicts", k) for k in ("rule", "technique", "mistake", "correction", "choice", "scenario")}
CATS = ("ground", "volley", "smash", "bandeja", "vibora", "overhead", "lob", "glass", "transition", "serve", "return", "movement", "position", "fitness", "general", "rules", "court")
OLD_CAT = {"gkb.t.flat_smash": "smash", "gkb.t.kick_smash": "smash", "gkb.t.forehand_volley": "volley", "gkb.t.backhand_volley": "volley", "gkb.t.bandeja": "bandeja"}
VIEW = {  # متى ما نقدر نحكم، حسب وش نحتاج نشوف
    "body": (["pose"], dict(en="The player's body is partly hidden, too small, or out of frame.", ar="جسم اللاعب مو ظاهر كامل أو صغير في الصورة.")),
    "ball": (["ball", "court"], dict(en="The ball or the court lines are not clear. The app does not track the ball in short clips yet, so this comes from a person or a full match.", ar="الكورة أو خطوط الملعب مو واضحة. التطبيق ما يتتبع الكورة في المقاطع القصيرة للحين، فهذا نعرفه من شخص أو من مباراة كاملة.")),
    "court": (["pose", "court"], dict(en="The court lines are not visible, so position is unknown.", ar="خطوط الملعب مو باينة، فما نعرف مكانك.")),
    "pair": (["pose", "court"], dict(en="Both partners must be in the picture.", ar="لازم تكون أنت وخويك في الصورة.")),
}
# كلمات وصف الموقف اللي يفهمها محرك القرار، ومعها قيمها المسموحة
STATE = {
    "phase": ("rally", "serve", "return"), "me": ("net", "mid", "back", "corner"), "opp": ("both_net", "both_back", "moving_in", "one_up"), "partner": ("level", "back", "up", "wide"),
    "bounced": ("no", "once", "twice"), "height": ("low", "mid", "high", "over"), "depth": ("short", "mid", "deep"), "lob": ("short", "mid", "deep"), "side": ("fh", "bh", "body"), "pace": ("slow", "normal", "fast"),
    "time": ("enough", "little"), "balance": ("set", "moving", "stretched"), "glass": ("none", "back", "side", "double"), "glass_ok": ("yes", "no"), "glass_near": ("yes", "no"), "landing": ("in", "out"), "ball_side": ("mine", "theirs"),
    "ball_out": ("yes", "no"), "outside_ok": ("yes", "no"), "opp_spot": ("tight", "normal", "far", "wide"), "opp_reads": ("nothing", "lob"), "serve_read": ("yes", "no"), "court": ("outdoor", "indoor"),
}
SITES = {"tps": ("The Padel School", "https://thepadelschool.com/resources/padel-tips/{}"), "lta": ("LTA Padel", "https://www.ltapadel.org.uk/play/padel-tips-and-techniques/{}/"),
         "tpb": ("The Padel School", "https://thepadelschool.com/resources/blog/{}"),
         "tpu": ("PadelUp", "https://www.trypadelup.com/learn/{}"), "pg": ("", "https://padelguru.app/padel-video/{}"),
         "pu": ("Padel Underground", "https://padelunderground.co.uk/{}/"), "pp": ("PadelPlay", "https://www.padelplay.ai/blogs/{}"), "pr": ("Padelradar", "https://padelradar.io/{}"), "pk": ("Padelkin", "https://padelkin.com/guides/{}"),
         "pb": ("The Padel Brief", "https://thepadelbrief.com/en/blog/{}"), "sp": ("Simple Padel", "https://simplepadel.com/{}/"), "oc": ("OnCourt AI", "https://www.oncourtai.co.uk/news/{}"), "ltat": ("LTA Padel", "https://www.ltapadel.org.uk/play/{}/")}
HOST = {url.split("/")[2].removeprefix("www."): who for who, url in SITES.values() if who}      # نفس الناشر له اسم واحد من أي طريق جا
NAME = {"danihoyo": "Dani Hoyo Padel Coach", "everythingpadel": "EverythingPadel", "hellopadel": "Hello Padel", "otronivel": "Otro Nivel Padel", "padeldrive": "Padel Drive", "padelstrength": "Marco Gallerani • PadelStrength", "rodriovide": "Rodri Ovide", "tps": "The Padel School", "Tasty - Play Hard | PADEL": "Tasty - Play Hard"}

SAME = {"sanchez_2020": "doi:10.3390/ijerph17197027"}      # نفس الدراسة من رابطين


def t(x) -> dict:
    return x if isinstance(x, dict) else dict(en=str(x), ar=str(x))


def full(i: str, kind: str) -> str:
    """'forehand' ← gkb.t.forehand. و'match.x' تمرين من تمارين المباريات، و'bandeja' موجودة من قبل."""
    return i if i.startswith("gkb.") else f"gkb.{PRE[kind]}.{i}"


def box(L: list[str]) -> dict[str, list[str]]:
    """'me=net/mid' ← {me: [net, mid]}. وصف موقف يقراه المحرك."""
    out = {}
    for p in L:
        k, v = p.split("=")
        out[k] = v.split("/")
        if k not in STATE or not set(out[k]) <= set(STATE[k]):
            raise ValueError(f"وصف موقف غير معروف: {p}")
    return out


def digest(x) -> str:
    return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


class Build:
    def __init__(self) -> None:
        self.items: dict[str, dict] = {}
        self.links: set[tuple[str, str, str]] = set()
        self.sources: dict[str, dict] = {}
        self.url: dict[str, str] = {}
        self.same: dict[str, str] = {}      # رابط قانون موجود من قبل برقم ثاني
        self.maker: dict[str, str] = {}      # صفحة الملخص ← صاحب الفيديو، عشان ما نحسب نفس المدرب مرتين

    # المصادر
    def source(self, i: str, **f) -> str:
        f["publisher"] = NAME.get(f["publisher"], f["publisher"])
        if i in self.sources:
            return i
        if f["url"] in self.url:
            return self.url[f["url"]]
        self.sources[i] = dict(id=i, **f)
        self.url[f["url"]] = i
        return i

    def src(self, i: str) -> str:
        if i.startswith("zen:"):
            d = next(x for x in read(HERE / "datasets.txt") if x["id"] == i[4:])
            return "doi:" + d["doi"]
        i = SAME.get(i, i)
        i = self.same.get(i, i)
        if ":" not in i or i in self.sources:
            return i
        site, slug = i.split(":", 1)
        who, url = SITES[site]
        who = who or self.maker.get(slug, "padelguru.app")
        kind = "video_summary" if site == "pg" else "coaching_article"
        return self.source(i, kind=kind, publisher=who.strip(), title=slug.split("/")[-1].replace("-", " ").capitalize(), url=url.format(slug), licence="copyright", cls="D", access="full_page")

    def add(self, kind: str, i: str, name: dict, body: dict, src=(), category="general", level=None, evidence=None, origin="ai_drafted", links=()) -> None:
        i = full(i, kind)
        if i in self.items:
            raise ValueError(f"رقم مكرر: {i}")
        s = list(dict.fromkeys(self.src(x) for x in src))
        if evidence is None:
            pubs = {self.sources[x]["publisher"] for x in s}
            sci = any(self.sources[x]["kind"] in ("research", "dataset") for x in s)
            evidence = "research_and_coach" if sci and len(pubs) > 1 else "multi_source" if len(pubs) > 1 else "single_source" if pubs else "app_design"
        self.items[i] = dict(id=i, kind=kind, category=category, level=level, name=t(name), body=body, sources=s, evidence=evidence, origin=origin)
        self.items[i]["hash"] = digest([kind, category, level, name, body, s, evidence])
        self.links |= {(i, r, full(d, k)) for r, k, d in links}

    # المرجع القديم: ثلاث ضربات
    def old(self) -> None:
        kb, causes = K.kb(), read(HERE / "causes.txt")
        cls = lambda s: "B" if s["licence"].startswith("CC BY") and "NC" not in s["licence"] and "ND" not in s["licence"] else "C" if "NC" in s["licence"] else "D"
        for s in kb["sources"]:
            if s["id"] in SAME:
                continue
            host = s["url"].split("/")[2].removeprefix("www.")
            who = self.maker.get(s["url"].rsplit("/", 1)[1], s.get("publisher", host)) if host == "padelguru.app" else "The Padel School" if "thepadelschool" in host else HOST.get(host, host)
            self.source(s["id"], kind=s["kind"], publisher=who if s["kind"] != "research" else s["title"][:60], title=s["title"], url=s["url"], licence=s["licence"], cls=cls(s), access=s["access"])
        why = {ref: c["id"] for c in causes for ref in c.get("from", [])}
        for c in causes:
            self.add("cause", c["id"], c["name"], dict(check=c["check"]), evidence="ai_linked", category="general")
        self.add_old(kb, why)

    def add_old(self, kb: dict, why: dict) -> None:
        drop = {"id", "category", "techniques", "name", "level", "sources", "evidence", "origin", "version", "content_hash", "review", "prerequisites"}
        rest = lambda x: {k: v for k, v in x.items() if k not in drop}
        for x in kb["metrics"]:
            self.add("metric", x["id"], x["name"], rest(x), evidence="app_design")
        for x in kb["techniques"]:
            self.add("technique", x["id"], x["name"], rest(x), x["sources"], OLD_CAT[x["id"]], x["level"], x["evidence"], links=[("requires", "technique", p) for p in x["prerequisites"]])
        for x in kb["drills"]:
            L = [("trains", "technique", i) for i in x["techniques"]] + [("measured_by", "metric", x["metric"])] * bool(x.get("metric"))
            more = self.more.pop(x["id"], [])
            self.add("drill", x["id"], x["name"], rest(x), x["sources"] + more, x["category"], x["level"], None if more else x["evidence"], links=L)
        for x in kb["mistakes"]:
            key = x["id"].removeprefix("gkb.m.")
            L = [("affects", "technique", i) for i in x["techniques"]] + [("caused_by", "cause", why[f"{key}#{n}"]) for n in range(len(x["likely_causes"]))] + [("fixed_by", "correction", key)]
            self.add("mistake", x["id"], x["name"], {k: v for k, v in rest(x).items() if k not in ("correction", "cue", "drills", "metric")}, x["sources"], x["category"], None, x["evidence"], links=L + [("measured_by", "metric", x["metric"])] * bool(x.get("metric")))
            self.add("correction", key, x["cue"], dict(fix=x["correction"], cue=x["cue"], alternative=x.get("alternative_decision")), x["sources"], x["category"], None, x["evidence"], links=[("practised_by", "drill", d) for d in x["drills"]])
        for x in kb["scenarios"]:
            tech = {i for m in x["related_mistakes"] for i in next(y for y in kb["mistakes"] if y["id"] == m)["techniques"]}
            self.add("scenario", x["id"], x["situation"], rest(x) | self.acts.get(x["id"].removeprefix("gkb.s."), {}), x["sources"], x["category"], None, x["evidence"], links=[("involves", "technique", i) for i in sorted(tech)] + [("exposes", "mistake", m) for m in x["related_mistakes"]])

    # الجديد
    def new(self) -> None:
        V = json.loads((HERE / "videos.json").read_text(encoding="utf-8"))
        self.maker = {p: x["by"] for x in read(HERE / "makers.txt") for p in x["pages"]} | {p.split(":", 1)[1]: v["by"].split(" | ")[0].strip() for v in V["videos"] for p in v["pages"] if p.startswith("pg:")}
        for v in V["videos"]:
            self.source("yt:" + v["yt"], kind="video", publisher=v["by"].split(" | ")[0].strip(), title=v["title"], url="https://www.youtube.com/watch?v=" + v["yt"], licence="Standard YouTube licence, not separately checked", cls="D", access="captions_read" if v.get("opened") == "captions" else "link_only")
        self.more = {full(x["id"], "drill"): x["src"] for x in read(HERE / "more_sources.txt")}
        for s in read(HERE / "studies.txt"):
            self.source("doi:" + s["doi"], kind="research", publisher=s["name"]["en"][:60], title=s["name"]["en"], url="https://doi.org/" + s["doi"], licence=s["licence"], cls="D" if not s["licence"].startswith("CC BY") else "C" if "-N" in s["licence"] else "B", access=dict(full="full_page", data="file").get(s["read"], "abstract"))
        self.acts = {x["id"]: dict(box=box(x["box"]), acts=[None if a == "-" else full(a, "action") for a in x["acts"]]) for x in read(HERE / "scenario_acts.txt")}
        self.old()
        cat = {}
        for x in read(HERE / "techniques.txt"):
            cat[full(x["id"], "technique")] = x["cat"]
            body = {k: v for k, v in x.items() if k not in ("id", "name", "cat", "level", "src", "needs", "alt")}
            self.add("technique", x["id"], x["name"], body, x["src"], x["cat"], x["level"], links=[("requires", "technique", i) for i in x.get("needs", [])] + [("alternative", "technique", i) for i in x.get("alt", [])])
        self.cat = {**OLD_CAT, **cat}
        first = lambda x: self.cat[full(x["of"][0], "technique")]
        for x in read(HERE / "drills.txt"):
            body = dict(players=int(x["people"]), duration_min=int(x["min"]), dosage=x["dose"], dosage_basis="source" if "dose_from" in x else "suggested_starting_point", place=x["where"], load=int(x["load"]), hurts=x.get("hurts", []),
                        equipment=x["equip"], objective=x["goal"], steps=x["steps"], common_mistakes=x["errors"], success_criteria=x["check"], easier=x.get("easier"), harder=x.get("harder"))
            self.add("drill", x["id"], x["name"], body, x["src"] + self.more.pop(full(x["id"], "drill"), []), first(x), x["level"], links=[("trains", "technique", i) for i in x["of"]] + [("measured_by", "metric", x["metric"])])
        self.match_drills()
        for x in read(HERE / "mistakes.txt"):
            needs, hide = VIEW[x["view"]]
            tech = self.items[full(x["of"][0], "technique")]
            see = dict(text=x["see"], camera=tech["body"].get("camera") or ["behind_court", "net_post_open_side"], needs=needs, do_not_judge_when=hide)
            L = [("affects", "technique", i) for i in x["of"]] + [("caused_by", "cause", i) for i in x["causes"]] + [("fixed_by", "correction", x["id"]), ("measured_by", "metric", x["metric"])]
            self.add("mistake", x["id"], x["name"], dict(phase=x["phase"], indicator=see, indicators=[]), x["src"], first(x), links=L)
            self.add("correction", x["id"], x["cue"], dict(fix=x["fix"], cue=x["cue"], alternative=x["instead"]), x["src"], first(x), links=[("practised_by", "drill", i) for i in x["drills"]])
        for x in read(HERE / "scenarios.txt"):
            opt = [dict(id=f"{full(x['id'], 'scenario')}.{n}", recommended=n == 1, name=x[f"o{n}"][0], why=x[f"o{n}"][1], trade_off=x[f"o{n}"][2]) for n in (1, 2, 3) if f"o{n}" in x]
            self.add("scenario", x["id"], x["name"], dict(state=dict(p.split("=") for p in x["state"]), options=opt, **self.acts.get(x["id"], {})), x["src"], first(x), evidence="conflicting" if x.get("agree") == "no" else None, links=[("involves", "technique", i) for i in x["of"]] + [("exposes", "mistake", i) for i in x["mistakes"]])
        for x in read(HERE / "studies.txt"):
            body = {k: v for k, v in x.items() if k not in ("id", "name", "of")}
            self.add("study", x["id"], x["name"], body, ["doi:" + x["doi"]], first(x) if x.get("of") else dict(body="fitness").get(x["topic"], "general"), evidence="study_" + x["read"], origin="summarised", links=[("informs", "technique", i) for i in x.get("of", [])])
        for v in V["videos"]:
            body = dict(url="https://www.youtube.com/watch?v=" + v["yt"], creator=v["by"].strip(), platform="YouTube", licence="Standard YouTube licence, not separately checked", cls="D", use="link", embed_ok=True, checked_on=V["checked"], pages=[self.src(p) for p in v["pages"]], watched=False, opened=v.get("opened", "no"), matched_by=v["read"])
            here = "yt:" + v["yt"]
            self.add("video", v["yt"], dict(en=v["title"], ar=v["title"]), body, [here, *v["pages"]], self.cat[full(v["of"][0], "technique")] if v["of"] else "general", evidence="captions_read" if v.get("opened") == "captions" else "title_match" if v["read"] == "title" else "summary_match", origin="link")
            self.links |= {(full(i, "technique"), "shown_in", full(v["yt"], "video")) for i in v["of"]}
        for x in read(HERE / "plans.txt"):
            body = {k: v for k, v in x.items() if k not in ("id", "name")}
            for k in ("min", "days"):
                if k in body:
                    body[k] = int(body[k])
            if "parts" in body:
                body["parts"] = {p.split("=")[0]: int(p.split("=")[1]) for p in body["parts"]}
            self.add("plan", x["id"], x["name"], body, evidence="app_design")
        for x in read(HERE / "datasets.txt"):
            self.add("dataset", x["id"], x["name"], {k: v for k, v in x.items() if k not in ("id", "name")}, evidence="checked_at_source" if x["got"] == "yes" else "listing_only", origin="registry")

        self.engine()

    # القوانين والأسماء والحركات والقرار
    def engine(self) -> None:
        ed = {}
        for x in read(HERE / "rule_sources.txt"):
            self.same["fip:" + x["id"]] = self.source("fip:" + x["id"], kind="official_rules", publisher=x["by"], title=x["title"], url=x["url"], licence="copyright", cls="D", access=x["read"])
            ed["fip:" + x["id"]] = dict(edition=x["edition"], effective=x["from"])
        keep = lambda x, *no: {k: v for k, v in x.items() if k not in ("id", "name", "src", *no)}
        L = lambda x, *R: [(rel, kind, i) for f, rel, kind in R for i in x.get(f, [])]
        for x in read(HERE / "rules.txt"):
            body = keep(x, "when", "forbids", "exc") | dict(when=box(x.get("when", []))) | ed[x["src"][0]] | dict(url=self.sources[self.src(x["src"][0])]["url"])
            self.add("rule", x["id"], x["name"], body, x["src"], "rules", evidence="official_" + x["seen"], origin="summarised", links=L(x, ("exc", "exception_to", "rule"), ("forbids", "forbids", "action")))
        for x in read(HERE / "terms.txt"):
            means = [full(i, "technique") for i in x.get("means", [])]
            self.add("term", x["id"], x["name"], keep(x, "parent", "means"), list(dict.fromkeys(s for i in means for s in self.items[i]["sources"])), self.items[means[0]]["category"] if means else "general", evidence="adapted" if means else "app_design", links=L(x, ("parent", "part_of", "term"), ("means", "means", "technique")))
        for x in read(HERE / "movements.txt"):
            self.add("movement", x["id"], x["name"], keep(x, "for", "alt", "spoil") | dict(motion=None), x["src"], "movement", links=L(x, ("for", "supports", "technique"), ("alt", "alternative", "movement"), ("spoil", "spoiled_by", "mistake")))
        M = {x["id"]: keep(x) | dict(name=x["name"]) for x in read(HERE / "methods.txt")}
        how = {k: [p.strip() for p in v.split(",")] for k, v in read(HERE / "look_methods.txt")[0].items() if k != "id"}
        for i, x in [(i, x) for i, x in self.items.items() if x["kind"] == "technique"]:
            looks, key = x["body"].get("looks", []), i.removeprefix("gkb.t.")
            if len(looks) != len(how.get(key, [])):
                raise ValueError(f"علامة بدون طريقة قياس: {key}")
            for n, (see, m) in enumerate(zip(looks, how.get(key, [])), 1):
                self.add("indicator", f"look.{key}.{n}", see, dict(see=see, method=M[m] | dict(key=m), camera=x["body"].get("camera", [])), x["sources"], x["category"], x["level"], x["evidence"], links=[("shows", "technique", i)])
        for x in read(HERE / "indicators.txt"):
            of = [full(i, "technique") for i in x["of"]]
            self.add("indicator", x["id"], x["name"], keep(x, "of", "method") | dict(method=M[x["method"]] | dict(key=x["method"])), [], self.items[of[0]]["category"], evidence="app_design", origin="app", links=L(x, ("of", "shows", "technique")))
        for x in read(HERE / "actions.txt"):
            src = list(dict.fromkeys(s for i in x["uses"] for s in self.items[full(i, "technique")]["sources"]))
            self.add("action", x["id"], x["name"], keep(x, "box", "uses", "moves") | dict(needs=box(x["box"])), src, self.items[full(x["uses"][0], "technique")]["category"], evidence="adapted", links=L(x, ("uses", "uses", "technique"), ("moves", "needs", "movement")))
        kind = {v: k for k, v in PRE.items()}
        for x in read(HERE / "choices.txt"):
            base = ["gkb." + i for i in x["basis"]]
            src = [*(s for i in base for s in self.items[i]["sources"]), *x.get("src", [])]
            self.add("choice", x["id"], x["name"], keep(x, "when", "prefers", "avoids", "basis") | dict(when=box(x["when"])), src, "general", links=L(x, ("prefers", "prefers", "action"), ("avoids", "avoids", "action")) + [("based_on", kind[i.split(".")[1]], i) for i in base])
        for x in read(HERE / "phases.txt"):
            self.add("phase", x["id"], x["name"], keep(x, "moves", "method") | dict(method=M[x["method"]] | dict(key=x["method"])), x["src"], "general", links=L(x, ("moves", "covered_by", "movement")))
        for x in read(HERE / "zones.txt"):
            body = dict(text=x["text"], basis=x["basis"][0]) | {k: [float(v) for v in x[k].split(",")] for k in ("x", "y") if k in x}
            self.add("zone", x["id"], x["name"], body, ["fip:rules2026"] if x["basis"] == ["rules"] else [], "court", evidence="official_full" if x["basis"] == ["rules"] else "app_design")
        self.links |= {(i, "suggests", a) for i, x in self.items.items() if x["kind"] == "scenario" for a in x["body"].get("acts", []) if a}

    def match_drills(self) -> None:
        D = {d["id"]: d for d in yaml.safe_load((Path(K.__file__).parents[1] / "coach" / "drills.yaml").read_text(encoding="utf-8"))}
        for x in read(HERE / "match_drills.txt"):
            d, en = D.pop(x["id"]), [p if isinstance(p, str) else p["en"] for p in x["en"]]
            two = lambda n, k: dict(en=en[n], ar=d[k])
            fit = not d.get("hit") and d["id"] in ("chair_touch", "intervals", "bike_intervals", "core_antirot", "cuff_band", "calf_raise", "forearm_slow", "ladder_feet")
            body = dict(players=d["people"], duration_min=d["minutes"], dosage=two(2, "dose"), dosage_basis="suggested_starting_point", place="home" if fit else "court", load=d["load"], hurts=d["avoid"], equipment=[], objective=two(3, "check"), steps=[two(1, "how")], common_mistakes=[], success_criteria=two(3, "check"), targets=d["targets"])
            self.add("drill", "match." + d["id"], two(0, "name"), body, self.more.pop("gkb.d.match." + d["id"], []), "fitness" if fit else self.cat[full(x["of"][0], "technique")], origin="app", links=[("trains", "technique", i) for i in x["of"]])
        if self.more:
            raise ValueError(f"مصدر ثاني لتمرين مو موجود: {sorted(self.more)}")
        if D:
            raise ValueError(f"تمارين مباريات بدون ترجمة: {sorted(D)}")


@lru_cache
def library() -> Build:
    b = Build()
    b.new()
    if bad := check(b):
        raise ValueError("المكتبة فيها غلط:\n" + "\n".join(bad[:20]))
    return b


def check(b: Build) -> list[str]:
    """اللي يمنع التشغيل. فحوص الجودة اللي تنبه بس في quality.py."""
    bad = []
    for i, x in b.items.items():
        if x["kind"] not in KINDS or x["category"] not in CATS:
            bad.append(f"{i}: نوع أو قسم غير معروف {x['category']}")
        if not x["name"].get("ar") or not x["name"].get("en"):
            bad.append(f"{i}: ناقص لغة")
        bad += [f"{i}: مصدر مو موجود {s}" for s in x["sources"] if s not in b.sources]
        if x["kind"] in ("mistake", "correction", "scenario", "technique", "rule", "movement", "choice", "phase") and not x["sources"]:
            bad.append(f"{i}: بدون مصدر")
        if x["kind"] == "scenario" and sum(o["recommended"] for o in x["body"]["options"]) != 1:
            bad.append(f"{i}: لازم خيار واحد مقترح")
        bad += [f"{i}: {p}" for p in shape(x["kind"], x["body"])]
    for a, r, d in sorted(b.links):
        if a not in b.items or d not in b.items:
            bad.append(f"رابط مكسور {a} {r} {d}")
        elif (b.items[a]["kind"], r, b.items[d]["kind"]) not in RELS:
            bad.append(f"علاقة غلط {a} {r} {d}")
    return bad


def shape(kind: str, b: dict) -> list[str]:
    """اللي يحتاجه المحرك من العنصر. يمنع حفظ قاعدة تكسر القرار."""
    two = lambda x: isinstance(x, dict) and all(isinstance(x.get(k), str) and x[k].strip() for k in ("en", "ar"))
    def situation(k: str) -> list[str]:
        x = b.get(k)
        good = isinstance(x, dict) and all(f in STATE and isinstance(v, list) and v and set(v) <= set(STATE[f]) for f, v in x.items())
        return [] if good else [f"body.{k}"]
    need = {"rule": ("text",), "action": ("goal", "aim", "after"), "choice": ("why", "unless"), "movement": ("goal", "cue"), "term": ("def",), "indicator": ("see",), "zone": ("text",), "phase": ("goal", "see")}.get(kind, ())
    bad = [f"body.{k}" for k in need if not two(b.get(k))]
    if kind == "rule":
        bad += situation("when") + ["body.scope"] * (b.get("scope") not in ("universal", "format", "venue"))
    if kind == "action":
        bad += situation("needs") + ["body.risk"] * (b.get("risk") not in ("low", "medium", "high")) + ["body.net"] * (b.get("net") not in ("keeps", "gives", "none"))
    if kind == "choice":
        bad += situation("when") + ["body.weight"] * (b.get("weight") not in ("strong", "normal")) + ["body.when"] * (b.get("when") == {})
    if kind == "phase":
        bad += ["body.order"] * (not str(b.get("order", "")).isdigit())
    return bad


def fingerprint() -> str:
    b = library()
    return digest([VERSION, sorted((i, x["hash"]) for i, x in b.items.items()), sorted(b.links), sorted(b.sources.values(), key=lambda s: s["id"])])
