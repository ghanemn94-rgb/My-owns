"""خطة 4 أسابيع من أولوياتك وأيامك وإصاباتك."""

from __future__ import annotations

from collections import Counter
from functools import lru_cache
from pathlib import Path

import yaml

WARMUP = "إحماء 8 دقايق: مشي سريع، حركة كتف وورك، وتبادل كرات هادي."
CARE = {"shoulder": "cuff_band", "elbow": "forearm_slow", "wrist": "forearm_slow", "back": "core_antirot", "calf_achilles": "bike_intervals", "ankle": "core_antirot", "knee": "chair_touch"}
ARM = {"shoulder", "elbow", "wrist"}
WEEKS = [("نثبت الأساس", 0.8), ("نزيد التكرار", 1.0), ("نحطها تحت ضغط اللعب", 1.15), ("نخفف ونقيس", 0.7)]


@lru_cache
def drills() -> dict[str, dict]:
    return {d["id"]: d for d in yaml.safe_load(Path(__file__).with_name("drills.yaml").read_text(encoding="utf-8"))}


@lru_cache
def lessons() -> list[dict]:
    return yaml.safe_load(Path(__file__).with_name("lessons.yaml").read_text(encoding="utf-8"))


def lesson(p: dict, analysis: dict) -> dict | None:
    """شرح حقيقي لنفس الغلط: من تمارينه، ومن أكثر ضربة تكرر فيها. إذا ما عندنا شرح يناسبه ما نعرض شيء."""
    seen = Counter(s["kind"] for r in analysis["rallies"] for s in r["shots"] if s["id"] in p["evidence"]).most_common(1)
    shot = seen[0][0] if seen else ""
    return next((dict(url=f"https://www.youtube.com/watch?v={x['id']}", what=x["what"], by=x["by"]) for d in p["drills"] for x in lessons() if d in x["drills"] and shot in x.get("shots", [shot])), None)


def allowed(profile: dict) -> dict[str, dict]:
    """نستبعد اللي يضغط على إصابتك، والحمل العالي مع الألم أو إذا الحمل على المفاصل يحتاج انتباه.
    واللي يحس بألم الحين: ما نعطيه تقوية لنفس المكان، ولا ضرب كرة إذا الألم في يده. هذا شغل المختص."""
    inj, gentle, pain = set(profile.get("injuries") or []), careful(profile), bool(profile.get("pain_now"))
    top = 1 if pain else 2 if gentle else 3
    out = {CARE[i] for i in inj if pain and i in CARE}
    return {k: d for k, d in drills().items() if not inj & set(d["avoid"]) and d["load"] <= top and k not in out and not (pain and inj & ARM and d.get("hit"))}


def careful(profile: dict) -> bool:
    h, w, a = profile.get("height_cm"), profile.get("weight_kg"), profile.get("age") or 0
    return a >= 50 or bool(h and w and w / (h / 100) ** 2 >= 32) or bool(profile.get("injuries"))


def match_drills(tag: str, profile: dict, n: int = 2) -> list[str]:
    ok = allowed(profile)
    return [k for k, d in ok.items() if tag in d["targets"]][:n]


def _pool(chosen: list[str], ok: dict[str, dict], size: int = 5) -> list[str]:
    """تمارين الأولوية أول، وبعدها أقربها لنفس المشكلة، عشان الخطة ما تتكرر."""
    want = [t for d in chosen for t in ok[d]["targets"]]
    near = sorted((k for k, d in ok.items() if k not in chosen and set(d["targets"]) & set(want)), key=lambda k: -sum(t in ok[k]["targets"] for t in want))
    return (chosen + near)[:size]


def build(priorities: list[dict], profile: dict, fatigue: dict) -> dict:
    ok = allowed(profile)
    days = profile.get("train_days") or 2
    pools = [[d for d in p["drills"] if d in ok] or match_drills("consistency", profile) or [d for d in ("shadow_prep",) if d in ok] for p in priorities]
    pools = [_pool(p, ok) for p in pools]
    turn = [0] * len(pools)       # كل أولوية تكمل من التمرين اللي وقفت عنده
    extra = [CARE[i] for i in profile.get("injuries") or [] if CARE.get(i) in ok]
    if not extra:
        extra = [d for d in ("core_antirot", "calf_raise", "cuff_band") if d in ok]
    if _tired(fatigue):
        extra = [d for d in ("intervals", "bike_intervals") if d in ok][:1] + extra
    weeks = []
    for w, (focus, k) in enumerate(WEEKS):
        sessions = []
        for d in range(min(days, 5)):
            main = d % max(len(pools), 1)
            pick: list[str] = []
            if pools:
                pool = pools[main]
                pick += [pool[0]] + [pool[1 + turn[main] % (len(pool) - 1)]] if len(pool) > 1 else pool[:1]   # الأساسي دايم، والثاني يتغير
                turn[main] += 1
                other = [x for i, q in enumerate(pools) if i != main for x in q if x not in pick]
                pick += [other[(w * days + d) % len(other)]] if other else []
            left = [x for x in extra if x not in pick]
            pick += [left[(w + d) % len(left)]] if left else []
            pick = list(dict.fromkeys(pick))
            sessions.append(dict(day=d + 1, priority=priorities[main]["title"] if priorities else "", warmup=WARMUP,
                                 drills=[dict(ok[x], minutes=max(5, int(round(ok[x]["minutes"] * k)))) for x in pick]))
        goal = [f"في كل مباراة ركز على شيء واحد: {p['cue']}" for p in priorities]
        weeks.append(dict(week=w + 1, focus=focus, sessions=sessions, match_goal=goal[w % len(goal)] if goal else "",
                          refilm=w == 3))
    notes = []
    if profile.get("pain_now"):
        notes.append("عندك ألم حاليًا. خلينا الخطة خفيفة، وراجع مختص قبل ما ترجع للضرب القوي أو الجري السريع.")
    elif profile.get("injuries"):
        notes.append("شلنا التمارين اللي تضغط على إصابتك. إذا طلع ألم، وقف وراجع مختص.")
    elif careful(profile):
        notes.append("بدلنا تمارين القفز والجري السريع بخيارات أخف على المفاصل.")
    if days > 5:
        notes.append("حطينا 5 أيام كحد أعلى، والباقي راحة.")
    return dict(weeks=weeks, notes=notes, days=min(days, 5))


def _tired(f: dict) -> bool:
    v = f.get("dist_per_min")
    return bool(v and v["first"] > 0 and v["last"] < 0.85 * v["first"])
