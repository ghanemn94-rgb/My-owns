"""خطة أسبوعين من أغلاطك أنت: كل تمرين مربوط بملاحظة، وتتغير مع وقتك وإصابتك وشعورك في التمرين."""

from __future__ import annotations

from . import knowledge as K
from .dna import SHOTS

HOME = {"gkb.d.smash.shadow", "gkb.d.bandeja.shadow", "gkb.d.volley.wall", "gkb.d.volley.fence"}      # تنفع بدون ملعب (جدار أو سياج أو مكان فاضي)
LEVEL = {"beginner": 0, "intermediate": 1, "advanced": 2}
FEELS = ("easy", "good", "hard")
DONE = 3            # بعد 3 مرات زينة ننتقل للي أصعب
WEEKS = 2


def level(profile: dict) -> int:
    """وين نبدأ في الصعوبة. من خبرته هو، والأقل إذا ما نعرف."""
    a = profile.get("app_level")
    if a is not None:
        return 0 if a < 2.5 else 1 if a < 4.5 else 2      # حدود Playtomic: من 2.5 متوسط، ومن 4.5 متوسط متقدم
    return {"lt1": 0, "1": 0, "2": 1, "3": 1, "4plus": 1}.get(profile.get("weekly"), 0)


def state(log: list[dict]) -> dict[str, dict]:
    """وضع كل تمرين من سجله: easier (صعب مرتين ورا بعض)، next (تمكن منه)، أو keep."""
    out: dict[str, dict] = {}
    for x in log:
        s = out.setdefault(x["drill"], dict(n=0, feels=[], last=0.0))
        s["n"] += 1
        s["feels"].append(x["feel"])
        s["last"] = x["created_at"]
    for s in out.values():
        f = s["feels"]
        s["go"] = "easier" if f[-2:] == ["hard", "hard"] else "next" if f[-2:] == ["easy", "easy"] or len(f) >= DONE and "hard" not in f[-DONE:] else "keep"
    return out


def build(profile: dict, dna: dict, log: list[dict]) -> dict:
    days, minutes, people = profile.get("train_days") or 2, int(profile.get("minutes") or 30), int(profile.get("people") or 1)
    court, lv, S = profile.get("court"), level(profile), state(log)
    asked = [k for k in ("train_days", "minutes", "people", "court") if profile.get(k) is None]
    focus = [r for r in dna["weak"] if not r["better"]] + dna["early"]
    focus = focus[:3]
    shots = list(dict.fromkeys(r["shot"] for r in focus)) or [b["shot"] for b in dna["by"]] or []
    pool = {s: {i: d for i, d in K.drills(s, profile, people).items() if court is not False or i in HOME} for s in SHOTS}
    picks: list[dict] = []

    def add(i: str, r: dict | None, why: str) -> None:
        if i not in {p["id"] for p in picks}:
            d, st = K.get(i), S.get(i, {})
            picks.append(dict(id=i, shot=d["category"], mistake=r and r["mistake"], why=why, minutes=d["duration_min"], go=st.get("go", "keep"), n=st.get("n", 0)))

    for r in focus:
        own = [i for i in (K.get(r["mistake"])["drills"] if r["mistake"] else []) if i in pool[r["shot"]]]
        own.sort(key=lambda i: abs(LEVEL[K.get(i)["level"]] - lv))
        fresh = [i for i in own if S.get(i, {}).get("go") != "next"]
        for i in (fresh or own)[:2]:
            add(i, r, "mistake")
            if S.get(i, {}).get("go") == "easier" and (easy := next((j for j, d in pool[r["shot"]].items() if LEVEL[d["level"]] < LEVEL[K.get(i)["level"]] or j.endswith(".shadow") and j != i), None)):
                add(easy, r, "easier")
        if own and not fresh:      # تمكن من تمارين هالغلط: نصعّبها
            if up := next((j for j, d in sorted(pool[r["shot"]].items(), key=lambda x: LEVEL[x[1]["level"]]) if j not in own and LEVEL[d["level"]] >= max(LEVEL[K.get(i)["level"]] for i in own)), None):
                add(up, r, "harder")
    for s in shots:             # ما لقينا غلط واضح، أو باقي وقت: ثبّت اللي عندك
        for i, d in pool[s].items():
            if LEVEL[d["level"]] <= lv and len(picks) < 5 and S.get(i, {}).get("go") != "next":
                add(i, None, "base")
    weeks = []
    room = max(10, minutes - 5)         # 5 دقايق إحماء
    for w in range(WEEKS):
        sessions = []
        for d in range(min(days, 5)):
            left, row = room, []
            order = picks[(d + w) % max(len(picks), 1):] + picks[:(d + w) % max(len(picks), 1)] if d else picks       # الأهم يبدأ الأسبوع
            for p in order:
                sets = 2 if p["minutes"] * 2 <= left and len(picks) <= 2 else 1
                if p["minutes"] * sets <= left:
                    row.append(dict(p, minutes=p["minutes"] * sets, sets=sets))
                    left -= p["minutes"] * sets
            if row:
                sessions.append(dict(day=d + 1, minutes=5 + sum(x["minutes"] for x in row), drills=row))
        if sessions:
            weeks.append(dict(week=w + 1, sessions=sessions))
    inj = bool(set(profile.get("injuries") or [])) or bool(profile.get("pain_now"))
    return dict(kb=K.version(), weeks=weeks, focus=focus, shots=shots, assumed=asked, careful=inj, pain=bool(profile.get("pain_now")), recheck=shots[:1], drills=[p["id"] for p in picks], done=sum(s["n"] for s in S.values()))
