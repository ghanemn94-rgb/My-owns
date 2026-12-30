"""رسم الملعب لبدائل القرار. court: رسم توضيحي للموقف من المرجع. real: مكان الأربعة من الفيديو (تقريبي)، والخطوط اقتراح.

الملعب 10 × 20 متر والشبكة عند 10، وأنت في النص اللي تحت. الأرقام: مكانك، ووين تروح الكرة، ووين تتحرك بعدها.
"""

from __future__ import annotations

from markupsafe import Markup

from padel import knowledge as K
from padel.clip import board, words
from padel.clip.options import RISK

from .i18n import LANG, both, t

# الموقف: (بعدي عن خلف الملعب y، [لكل خيار: (هدف الكرة x,y أو None)، (مكاني بعدها y)])
SCENES: dict[str, tuple[float, list[tuple[tuple[float, float] | None, float]]]] = {
    "gkb.s.smash.short_lob": (12.2, [((2.0, 3.0), 11.8), ((1.6, 1.2), 12.0), ((4.0, 5.5), 11.8)]),
    "gkb.s.smash.deep_lob": (16.6, [(None, 18.4), ((1.8, 1.4), 12.4), ((5.0, 1.0), 13.0)]),
    "gkb.s.smash.middle_court": (15.6, [((1.8, 1.4), 12.2), ((2.2, 3.4), 13.0)]),
    "gkb.s.smash.ball_returns": (14.0, [(None, 12.4), ((2.0, 1.4), 12.0)]),
    "gkb.s.volley.fast_ball": (12.6, [((3.0, 1.6), 12.2), ((5.0, 3.0), 12.2)]),
    "gkb.s.volley.slow_high": (13.0, [((1.8, 2.6), 11.6), ((3.0, 1.4), 12.2)]),
    "gkb.s.volley.low_ball": (13.4, [((3.0, 1.6), 12.4), ((5.0, 2.0), 12.4)]),
    "gkb.s.volley.lobbed": (12.0, [(None, 13.4), ((3.0, 1.0), 12.4)]),
    "gkb.s.bandeja.medium_lob": (14.8, [((1.8, 1.3), 12.0), ((2.4, 4.0), 12.6), (None, 18.2)]),
    "gkb.s.bandeja.off_balance": (16.2, [((2.4, 1.2), 13.2), (None, 18.4)]),
    "gkb.s.bandeja.stuck_middle": (14.6, [(None, 12.4), ((2.2, 1.2), 12.6)]),
    "gkb.s.bandeja.middle_lob": (15.2, [((2.2, 1.4), 12.2), ((2.6, 1.4), 12.2)]),
}


def court(sid: str, n: int, side: str) -> Markup:
    if sid not in SCENES or n >= len(SCENES[sid][1]):
        return Markup("")
    y, opts = SCENES[sid]
    aim, back = opts[n]
    mx = (lambda x: x) if side == "right" else (lambda x: 10 - x)      # المرسوم للي يلعب يمين، وننعكس للثاني
    px = lambda x, yy: (round(mx(x) * 20, 1), round(yy * 20, 1))
    (ax, ay), (bx, by), (cx, cy) = px(7.2, y), px(7.2, back), px(2.8, 13.0)
    s = [f'<svg class="wi" viewBox="-6 -6 212 412" role="img" aria-label="{t("رسم توضيحي للملعب", "Illustration of the court")}"><g class="cl"><rect x="0" y="0" width="200" height="400" rx="3"/><path d="M0 61H200M0 339H200M100 61V339"/></g><path class="net" d="M-4 200H204"/>']
    s += [f'<circle class="op" cx="{x}" cy="70" r="10"/>' for x in (55, 145)] + [f'<circle class="mate" cx="{cx}" cy="{cy}" r="10"/>']
    if aim:
        tx, ty = px(*aim)
        s.append(f'<path class="ball" d="M{ax} {ay}Q{(ax + tx) / 2 + 14} {(ay + ty) / 2} {tx} {ty}"/><circle class="aim" cx="{tx}" cy="{ty}" r="13"/><circle class="aimc" cx="{tx}" cy="{ty}" r="4"/>')
    if abs(by - ay) > 8:
        d = 1 if by > ay else -1
        s.append(f'<path class="go" d="M{ax} {ay + 14 * d}V{by - 2 * d}m-7 {-8 * d}l7 {8 * d}l7 {-8 * d}"/>')
    s.append(f'<circle class="me" cx="{ax}" cy="{ay}" r="12"/></svg>')
    return Markup("".join(s))


def real(c: dict) -> Markup:
    """الملعب من فوق: الأماكن اللي قسناها قبل الضربة، والخيارات بألوانها."""
    px = lambda q: (round(q[0] * 20, 1), round(q[1] * 20, 1))
    ax, ay = px(c["me"])
    s = [f'<svg class="wi" viewBox="-6 -6 212 412" role="img" aria-label="{t("الملعب من فوق ومكانكم فيه", "The court from above, with your positions")}"><g class="cl"><rect x="0" y="0" width="200" height="400" rx="3"/><path d="M0 61H200M0 339H200M100 61V339"/></g><path class="net" d="M-4 200H204"/>']
    for k in ("risk", "alt", "best"):
        o = c[k]
        if o and o["aim"]:
            tx, ty = px(o["aim"])
            s.append(f'<g class="o {k}"><path d="M{ax} {ay}Q{(ax + tx) / 2 + 14} {(ay + ty) / 2} {tx} {ty}"/><rect x="{tx - 24}" y="{ty - 22}" width="48" height="44" rx="6"/></g>')
        elif o:
            s.append(f'<g class="o {k}"><path d="M{ax} {ay}V364m-9-10l9 12l9-12"/></g>')
    s += [f'<circle class="op" cx="{x}" cy="{y}" r="10"/>' for x, y in map(px, c["rivals"])] + ([f'<circle class="mate" cx="{px(c["mate"])[0]}" cy="{px(c["mate"])[1]}" r="10"/>'] if c["mate"] else [])
    return Markup("".join(s) + f'<circle class="me" cx="{ax}" cy="{ay}" r="12"/></svg>')


def plays(r: dict) -> tuple[list[dict], list[str]]:
    """(ضربات عرفنا مكانها ومعها المقترح، وأسباب اللي ما قدرنا نحكم عليها)"""
    g, out, why = LANG.get(), [], []
    for s in r["shots"]:
        c = s.get("choice")
        if not c or c["v"] == "unknown":
            why += [c["why"]] if c and c["why"] not in why else []
            continue
        O = [dict(k=k, name=both(words.PLAY[c[k]["key"]]), why=board.text(c[k], "why", g), cost=board.text(c[k], "trade_off", g), after=both(words.AFTER[c[k]["kind"]]) if k == "best" else "") for k in ("best", "alt", "risk") if c[k]]
        out.append(dict(s=s, c=c, svg=real(c), options=O, where=words.situation(c, g), verdict=both(words.VERDICT[c["v"]]), change=both(words.CHANGES["reach" if c.get("reach") else c["zone"]]), missing=[both(words.MISSING[m]) for m in c["missing"]]))
    return out, why


def reads(r: dict, habits: dict) -> tuple[list[dict], list[str]]:
    """قراءة اللعبة لكل ضربة قدرنا نتبع كرتها، وأسباب الباقي."""
    g, out, why = LANG.get(), [], []
    W, w = words, lambda d: words.say(d, LANG.get())
    for s in r["shots"]:
        q = s.get("read")
        if not q or q["cause"]["v"] == "unknown":
            why += [q["cause"]["why"]] if q and q["cause"]["why"] not in why else []
            continue
        f, m, o, c = q["flight"], q["moves"], q["options"], q["cause"]
        side = t("على جهة الباك هاند منك", "on your backhand side") if m["foot"] < -0.08 else t("على جهة مضربك", "on your racket side") if m["foot"] > 0.08 else t("على خط جسمك", "in line with your body")
        sit = (f"{t('من ضربة الخصم لين وصلتك الكورة', 'From your opponent hitting the ball to you hitting it:')} {W.second(f['have'], g)}. {t('الكورة وصلتك', 'The ball reached you')} {W.level(m['height'], g)}{t('، و', ' and ')}{side}. "
               f"{t('لما ضرب الخصم كنت على بعد', 'When your opponent hit, you were')} {W.metres(round((m['start'][1] - 10) * 2) / 2, g)} {t('من الشبكة', 'from the net')}.")
        n = m["steps"]
        mv = [w(W.MOVE["split"][m["split"]] if m.get("split") in W.MOVE["split"] else W.MOVE["stop"][m["stop"]]), w(W.MOVE["late"][m["late"]]), t("ما بانت خطوة جديدة بعد ضربة الخصم", "No new step was visible after your opponent hit") if not n else t("أخذت خطوة وحدة بعد ضربة الخصم", "You took one step after your opponent hit") if n == 1 else t("أخذت خطوتين بعد ضربة الخصم", "You took two steps after your opponent hit") if n == 2 else t(f"أخذت {n} خطوات بعد ضربة الخصم", f"You took {n} steps after your opponent hit")]
        mv += [w(W.CAUSE["one_reach"])] if any(x["key"] == "one_reach" for x in c["found"]) else []
        tag = {o["best"]: t("المقترح", "Suggested"), o["alt"]: t("بديل", "Another option"), o["risk"]: t("الأخطر", "Riskier")}
        O = [dict(name=w(W.OPT[k]), tag=tag.get(k), ease=w(W.EASE[o["all"][k]["ease"]]), risk=w(W.RISK["high" if k == o["risk"] else RISK[k]]) if k in tag else "") for k in dict.fromkeys([o["best"], o["alt"], o["risk"], *o["all"]]) if k and (k in tag or k in ("overhead",))]
        found = c["v"] == "found"
        S = [w(W.SYMPTOM[k]) if k in W.SYMPTOM else both(W.CHECK[k])[1] for k in c["symptoms"]]
        out.append(dict(s=s, t0=f["t0"], head=w(W.CAUSE[c["first"]]) if found else t("ما لقينا سبب واضح", "No clear cause found"), situation=sit, movement=mv, cause=w(W.CAUSE[c["first"]]) if found else "", fix=w(W.CAUSE[c["first"]]["fix"]) if found else "", again=habits.get(c["first"], 0) if found else 0,
                        symptoms=t("، و", ". ").join(S), faster=w(W.FASTER[c["faster"]]) if found and c["faster"] else "", shoulders=c["shoulders"] == "no", drill=c.get("drill"), goal=w(W.GOAL[c["cue"]]) if found and c["cue"] in W.GOAL else "", maybe=t("، و", ", and ").join(w(W.MAYBE[k]) for k in c.get("maybe") or []), options=O,
                        kind={k: w(W.KIND[k]) for k in W.KIND}, glass=w(W.GLASS[g_]) if (g_ := (o.get("glass") or {}).get("why")) in W.GLASS else ""))
    return out, why


def cards(r: dict, side: str) -> list[dict]:
    """المواقف الممكنة لضربته. اختيار المحلل الذكي أول إذا فيه."""
    alt = r.get("alternative") or {}
    ids = sorted(r["scenarios"], key=lambda i: i != alt.get("scenario"))
    out = []
    for i in ids:
        s = K.get(i)
        O = [dict(o, svg=court(i, n, side), mine=alt.get("option") == o["id"]) for n, o in enumerate(s["options"])]
        O.sort(key=lambda o: not (o["mine"] or not alt.get("scenario") == i and o["recommended"]))
        out.append(dict(id=i, situation=s["situation"], options=O, why=alt.get("why", "") if alt.get("scenario") == i else "", picked=alt.get("scenario") == i))
    return out
