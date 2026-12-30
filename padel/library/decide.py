"""وش ألعب؟ موقف ← ضربات ممكنة مرتبة، ومع كل وحدة سببها ومصدرها.

الخطوات: القانون، ثم هل تصير فعلًا، ثم الوقت، ثم التوازن، ثم التكتيك، ثم الخطورة، ثم الرجوع لمكانك، ثم اللاعب نفسه.
كل القواعد من المكتبة (rule وaction وchoice وscenario)، فاللي تضيفه من لوحة الإدارة يشتغل بدون تغيير كود.
possible: ضربات تصير وما عندنا سبب يفضل وحدة منها. الترتيب داخلي وما يطلع رقم: ما عندنا قياس لنسبة نجاح أي ضربة. واللي ما نعرفه نقوله في missing.
"""

from __future__ import annotations

from ..training import LEVEL, level
from . import STATE
from .geometry import impossible
from .store import Store, state

CORE = ("me", "opp", "height", "time", "balance")       # بدونها الجواب ناقص
STEP = {"legality": ("phase", "ball_side", "bounced"), "physical": ("height", "me", "side", "glass", "glass_ok", "glass_near", "depth", "landing", "ball_out", "outside_ok"), "time": ("time", "pace"), "balance": ("balance",)}
RISK = {"low": 0.0, "medium": 0.4, "high": 0.8}
WEIGHT = {"strong": 2.0, "normal": 1.0}
KEYS = {
    "phase": dict(en="serve, return or rally", ar="إرسال أو رد أو لعب"), "me": dict(en="where you stood", ar="مكانك"), "opp": dict(en="where the opponents stood", ar="مكان الخصمين"), "partner": dict(en="where your partner stood", ar="مكان خويك"), "bounced": dict(en="whether the ball had bounced", ar="هل نطت الكورة"),
    "height": dict(en="the height of the ball", ar="ارتفاع الكورة"), "depth": dict(en="the depth of the ball", ar="عمق الكورة"), "lob": dict(en="the depth of the lob", ar="عمق اللوب"), "side": dict(en="which side the ball came to", ar="الكورة على أي جهة منك"), "pace": dict(en="the pace of the ball", ar="سرعة الكورة"),
    "time": dict(en="how much time you had", ar="كم وقت عندك"), "balance": dict(en="your balance", ar="توازنك"), "glass": dict(en="whether it touched the glass", ar="هل لمست الزجاج"), "glass_ok": dict(en="whether it would come back off the glass", ar="هل بترجع من الزجاج كورة تنلعب"), "glass_near": dict(en="how close you were to the glass", ar="قربك من الزجاج"), "landing": dict(en="whether it was going out", ar="هل كانت طالعة برا"),
    "ball_side": dict(en="which side of the net the ball was on", ar="الكورة في أي جهة من الشبكة"), "ball_out": dict(en="whether the ball left the court", ar="هل طلعت الكورة من الملعب"), "outside_ok": dict(en="whether play outside the court is allowed", ar="هل اللعب من برا مسموح"), "opp_spot": dict(en="how close they were to the net", ar="قربهم من الشبكة"), "opp_reads": dict(en="what they were waiting for", ar="وش كانوا ينتظرون"),
    "serve_read": dict(en="whether they read your serve", ar="هل صاروا يقرون إرسالك"), "court": dict(en="the court", ar="الملعب"),
}


def clean(s: dict) -> dict[str, str]:
    """بس الكلمات المعروفة. غيرها ما يدخل."""
    out = {k: v for k, v in s.items() if k in STATE and v in STATE[k]}
    out.setdefault("phase", "rally")
    if out.get("height") == "over":
        for a, b in (("lob", "depth"), ("depth", "lob")):
            if a in out:
                out.setdefault(b, out[a])
    if out.get("bounced") == "no":
        out.setdefault("glass", "none")
    if out["phase"] == "serve":
        out = {k: v for k, v in out.items() if k in ("phase", "partner", "serve_read", "court", "opp")}
    return out


def fit(need: dict, s: dict) -> tuple[list[str], list[str]]:
    """(شروط ما انطبقت، شروط ما نعرفها)"""
    return [k for k, v in need.items() if k in s and s[k] not in v], [k for k in need if k not in s]


class Rules:
    """نسخة من قواعد المكتبة في الذاكرة، تتجدد إذا تغير شي."""

    def __init__(self, store: Store):
        self.store, self.key = store, None

    def load(self) -> "Rules":
        with self.store.db._conn() as c:
            key = tuple(c.execute("SELECT (SELECT COUNT(*) FROM kb_item),(SELECT MAX(updated_at) FROM kb_item),(SELECT COUNT(*) FROM kb_link),(SELECT COUNT(*) FROM kb_revision)").fetchone())
            if key == self.key:
                return self
            L = c.execute("SELECT src,rel,dst FROM kb_link WHERE rel IN ('forbids','uses','needs','prefers','avoids','suggests','affects','involves')").fetchall()
        G = {k: {x["id"]: x for x in self.store.all(k)} for k in ("rule", "action", "choice", "scenario", "technique", "movement")}
        self.out: dict[tuple[str, str], list[str]] = {}
        for a, r, b in L:
            self.out.setdefault((a, r), []).append(b)
        self.spoils: dict[str, set[str]] = {}
        for a, r, b in L:
            if r == "affects":
                self.spoils.setdefault(b, set()).add(a)
        self.rules, self.actions, self.choices, self.scenes, self.tech, self.moves = (G[k] for k in ("rule", "action", "choice", "scenario", "technique", "movement"))
        self.key = key
        return self

    def to(self, i: str, rel: str) -> list[str]:
        return self.out.get((i, rel), [])


def _ref(x: dict, says: dict | str = "") -> dict:
    return dict(id=x["id"], kind=x["kind"], name=x["name"], says=says, state=state(x), sources=len(x.get("sources", [])))


def decide(R: Rules, situation: dict, profile: dict | None = None, weak: list[str] = (), allow: set[str] | None = None, most: int = 3) -> dict:
    """{v: ok|point_over|impossible|insufficient|none (ما عندنا ضربة لهالموقف)، sure، best، also، cannot، unless، missing، situation}. allow: ضربات قاسها تحليل المقطع إنها توصل."""
    R.load()
    s, p = clean(situation), profile or {}
    base = dict(situation=s, best=None, also=[], cannot=[], maybe=[], possible=[], missing=[], pair=[], sure="insufficient", why="")
    if why := impossible(s):
        return base | dict(v="impossible", why=why)
    # 1. القانون
    banned: dict[str, dict] = {}
    for r in R.rules.values():
        w = r["body"].get("when") or {}
        if not w or any(fit(w, s)):
            continue
        if r["body"].get("what") == "stop":
            return base | dict(v="point_over", sure="supported", law=_ref(r, r["body"]["text"]))
        if r["body"].get("what") == "rare":      # مسموحة بالقانون، بس ما عندنا لها ضربة موثقة
            return base | dict(v="none", law=_ref(r, r["body"]["text"]))
        banned |= {a: r for a in R.to(r["id"], "forbids")}
    if s["phase"] != "serve" and (gone := [k for k in ("bounced", "height", "me") if k not in s]):
        return base | dict(v="insufficient", missing=gone)
    mine = level(p) if p else None
    hurt = set(p.get("injuries") or [])
    out, cannot, maybe = [], [], []
    for a in R.actions.values():
        b, i = a["body"], a["id"]
        no, unknown = fit(b["needs"], s)
        step = next((k for k, v in STEP.items() if set(no) & set(v)), None)
        if i in banned:
            cannot.append(dict(_ref(a), step="legality", keys=[], law=_ref(banned[i], banned[i]["body"]["text"])))
        elif step:
            if set(no) & {"phase"} or a["body"]["needs"].get("bounced") and "bounced" in no:
                continue                    # مرحلة ثانية أصلًا، ما نعددها
            cannot.append(dict(_ref(a), step=step, keys=no))
        elif allow is not None and i not in allow:
            cannot.append(dict(_ref(a), step="time", keys=["time"]))
        elif unknown:
            maybe.append(dict(_ref(a), needs=unknown))
        elif hurt & set(b.get("hurts") or []) and (p.get("pain_now") or b["risk"] != "low"):
            cannot.append(dict(_ref(a), step="player", keys=sorted(hurt & set(b["hurts"]))))
        else:
            out.append(dict(a=a, score=-RISK[b["risk"]], plus=[], minus=[], notes=[]))
    by = {x["a"]["id"]: x for x in out}
    # 5. التكتيك: قواعد الاختيار، ومواقف المكتبة اللي تشبه موقفك
    for c in R.choices.values():
        no, unknown = fit(c["body"]["when"], s)
        if no or unknown:
            continue
        w = WEIGHT[c["body"]["weight"]]
        for rel, k, sign in (("prefers", "plus", 1), ("avoids", "minus", -1)):
            for i in R.to(c["id"], rel):
                if i in by:
                    by[i]["score"] += sign * w
                    by[i][k].append(_ref(c, c["body"]["why"]) | dict(unless=c["body"]["unless"]))
    near = []
    for x in R.scenes.values():
        need = {k: [v] for k, v in (x["body"].get("state") or {}).items()} | (x["body"].get("box") or {})
        if need.get("height") == ["high"] and x["body"].get("box", {}).get("height"):
            need["height"] = x["body"]["box"]["height"]
        no, unknown = fit(need, s)
        if no or not need or len(unknown) > 1 or any(k in unknown for k in ("me", "opp", "height", "glass", "opp_spot", "pace", "opp_reads", "serve_read", "landing")):
            continue
        near.append(x)
        for n, i in enumerate(x["body"].get("acts") or []):
            if i in by:
                o = x["body"]["options"][n]
                by[i]["score"] += 1.0 if o["recommended"] else 0.3
                by[i]["plus"].append(_ref(x, o.get("why") or o["name"]) | dict(cost=o.get("trade_off"), first=o["recommended"]))
    # 7. الرجوع. 8. اللاعب
    for i, x in by.items():
        b = x["a"]["body"]
        x["score"] += 0.3 * (b["net"] == "gives" and s.get("me") in ("back", "mid", "corner") and s.get("balance") != "stretched")
        T = [R.tech[t] for t in R.to(i, "uses") if t in R.tech]
        hard = min((LEVEL.get(t["level"] or "beginner", 0) for t in T), default=0)
        if p.get("app_level") is not None and hard > mine:
            x["score"] -= 1.0 * (hard - mine)
            x["notes"].append(dict(kind="player", says=dict(en="This shot is above the level you entered. Train it before you use it in a match.", ar="هالضربة أعلى من مستواك اللي كتبته. تدرب عليها قبل ما تستخدمها في مباراة.")))
        if bad := [m for m in weak if any(m in R.spoils.get(t["id"], ()) for t in T)]:
            x["score"] -= 0.4
            x["notes"].append(dict(kind="player", id=bad[0], says=dict(en="A mistake seen more than once in your clips affects this shot.", ar="فيه غلط تكرر في مقاطعك يأثر على هالضربة.")))
        if hurt & set(b.get("hurts") or []):
            x["score"] -= 1.5
            x["notes"].append(dict(kind="player", says=dict(en="You told us about an injury that this shot loads. Choose an easier one.", ar="كتبت لنا إصابة، وهالضربة تحمّل عليها. اختر أسهل منها.")))
    out.sort(key=lambda x: (-x["score"], RISK[x["a"]["body"]["risk"]], x["a"]["id"]))
    backed = [x for x in out if x["plus"]]       # البديل لازم له سبب من المكتبة
    good = [x for x in backed if x["score"] > -1.2] or backed[:1]
    bare = [] if good else [_ref(x["a"], x["a"]["body"]["goal"]) for x in out]      # تصير، بس ما عندنا سبب يفضلها، فما نقترحها
    show = [_answer(R, x, s) for x in good[:most]]
    asked = {k for c in R.choices.values() for k in (fit(c["body"]["when"], s)[1] if not fit(c["body"]["when"], s)[0] else []) if set(R.to(c["id"], "prefers")) & set(by)}
    miss = [k for k in KEYS if k in asked | {k for m in maybe for k in m["needs"]} | {k for k in CORE if k not in s} or k == "partner" and k not in s] if s["phase"] != "serve" else [k for k in ("serve_read", "partner") if k not in s]
    core = [k for k in CORE if k not in s] if s["phase"] != "serve" else []
    sure = "insufficient" if not show else "supported" if not core else "partial"
    pair = [_ref(x, x["body"]["options"][0]["name"]) for x in near if x["id"].startswith("gkb.s.pair.") and "partner" in s][:2]
    return base | dict(v="ok" if show else "insufficient" if bare or any(not {"landing", "ball_out"} & set(m["needs"]) for m in maybe) else "none", sure=sure, best=show[0] if show else None, also=show[1:], tie=len(good) > 1 and abs(good[0]["score"] - good[1]["score"]) < 0.25, cannot=cannot, maybe=maybe, possible=bare, missing=miss, pair=pair)


def _answer(R: Rules, x: dict, s: dict) -> dict:
    a, b = x["a"], x["a"]["body"]
    other = {"fh": "backhand", "bh": "forehand"}.get(s.get("side"), "-")
    T = [t for t in R.to(a["id"], "uses") if t in R.tech and not (other in t and any(other not in u for u in R.to(a["id"], "uses")))]
    return dict(_ref(a), goal=b["goal"], aim=b["aim"], after=b["after"], risk=b["risk"], net=b["net"], techniques=[_ref(R.tech[t]) for t in T], moves=[_ref(R.moves[m], R.moves[m]["body"]["cue"]) for m in R.to(a["id"], "needs") if m in R.moves],
                because=x["plus"], against=x["minus"], notes=x["notes"])


# من تحليل المقطع
FAMILY = {"overhead": ("bandeja", "vibora", "smash_flat", "smash_out", "rulo"), "gancho": ("gancho",), "bounce": ("leave_glass",), "ground": ("lob_up", "lob_safe", "chiquita", "drive_middle", "drive_deep", "drive_body", "bajada")} | {
    k: ("volley_deep", "volley_attack", "volley_drop", "volley_block", "volley_low") for k in ("high_fh", "high_bh", "low_fh", "low_bh", "block")}
HIGH = {"overhead": "over", "gancho": "over", "high_fh": "high", "high_bh": "high", "low_fh": "mid", "low_bh": "mid", "block": "mid"}


def from_clip(shot: dict) -> tuple[dict, set[str]] | None:
    """(الموقف، الضربات اللي يمديك عليها) من ضربة محللة. بس اللي انقاس يدخل، والباقي يطلع في missing. None إذا ما نقدر نحكم."""
    from . import geometry as G
    c, q = shot.get("choice") or {}, shot.get("read") or {}
    o, m, spot = q.get("options") or {}, q.get("moves") or {}, shot.get("place") or {}
    if c.get("v") in (None, "unknown") and o.get("v") != "ok":
        return None
    s: dict = {"phase": "rally"}
    me = m.get("start") if m.get("v") == "ok" else spot.get("hit")
    s |= {k: v for k, v in dict(me=G.zone(me), partner=G.mate(me, spot.get("mate"))).items() if v} | G.rivals(spot.get("rivals") or [])
    k = o.get("best") if o.get("v") == "ok" else None
    if o.get("v") == "ok" and not k:
        return None
    if k:
        n = o["all"][k]
        s["bounced"] = "once" if k == "ground" else "no"
        s["time"] = "enough" if n["ease"] == "easy" else "little"
        s["balance"] = "set" if n["ease"] == "easy" else "moving"
        gate = (o.get("glass") or {}).get("v")
        s |= {"glass_ok": "yes" if gate == "supported" else "no"} if gate in ("supported", "unlikely", "conditional") else {}
        h = HIGH.get(k)
        if k == "bounce":
            h = "over"
            s |= dict(depth="deep")
        elif k == "ground":
            h = G.height(n["ball"][2], m.get("tall"))
            s["glass"] = "none"
        if h:
            s["height"] = h
        if k in ("high_fh", "low_fh"):
            s["side"] = "fh"
        elif k in ("high_bh", "low_bh", "gancho"):
            s["side"] = "bh"
        can = {f for j, v in o["all"].items() if v["ease"] in ("easy", "hurry") for f in FAMILY.get(j, ())}
    else:
        s |= dict(bounced="no", height="over", balance="set" if c.get("steady") else "moving")
        can = {f for j in ("overhead", "gancho") for f in FAMILY[j]}
    return s, {f"gkb.a.{x}" for x in can}
