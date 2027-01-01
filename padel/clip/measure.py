"""وش نقدر نقول عن الضربة من مفاصلك بس؟ كل حكم هنا نعم أو لا من مكان واضح في الجسم (فوق الكتف، تحت الخصر)،
مو من رقم اخترناه. القريب من الحد نقول عنه "مو واضح". والقياسات تنعرض بدون حكم.

net: وين الشبكة في الصورة؟ up (التصوير من وراك)، down (من قدامك)، left أو right (من الجنب).
"""

from __future__ import annotations

import numpy as np

from ..shots import _angle
from ..tracks import I
from . import kind as kind_of
from .follow import Person

EPS = 0.05              # نسبة من طولك. أقل فرق نصدقه، لأن مكان المفصل نفسه يغلط بهذا القدر تقريبًا
HEAD = 0.07             # من الأنف لفوق الراس
SEEN = 0.5              # ثقة المفصل
# الحد 45 درجة: أقرب للأفقي ولا للواقف. كاميرا عالية (لين 45 درجة) تقصّر الارتفاع، فالزاوية الحقيقية 45 تطلع 55 في الصورة
TILT = kind_of.TILT
READY = (-0.9, -0.2)    # التجهيز يخلص قبل ما تبدأ اليد تضرب. لفة أو يد تطلع مع الضربة نفسها مو تجهيز
HELD = 0.3              # لازم يثبت 0.3 من وقت التجهيز، يعني حول 0.2 ثانية. لحظة وحدة ما تكفي
OVERHEAD = kind_of.OVERHEAD
NET = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}

# المفتاح: لأي ضربة، وأي مرحلة، ووش المفاصل اللي نعلّم عليها في الفيديو
INDICATORS: dict[str, dict] = {
    "not_side_on": dict(shots=OVERHEAD, phase="prep", joints=["left_shoulder", "right_shoulder"]),
    "no_free_hand": dict(shots=OVERHEAD, phase="prep", joints=["free_wrist"]),
    "late_racket": dict(shots=("smash", "bandeja"), phase="prep", joints=["hit_wrist"]),
    "moving_back": dict(shots=OVERHEAD, phase="contact", joints=["left_ankle", "right_ankle"]),
    "low_contact": dict(shots=("smash",), phase="contact", joints=["hit_wrist"]),
    "wide_contact": dict(shots=("smash",), phase="contact", joints=["hit_wrist"]),
    "missed_ball": dict(shots=("smash",), phase="contact", joints=["hit_wrist"]),
    "one_leg": dict(shots=("smash",), phase="finish", joints=["left_ankle", "right_ankle"]),
    "off_balance": dict(shots=("smash", "bandeja"), phase="finish", joints=["left_shoulder", "right_shoulder"]),
    "chest_open": dict(shots=("vibora",), phase="contact", joints=["left_shoulder", "right_shoulder"]),
    "above_head": dict(shots=("bandeja", "vibora"), phase="contact", joints=["hit_wrist"]),
    "low_elbow": dict(shots=("bandeja",), phase="contact", joints=["hit_elbow"]),
    "hand_low_ready": dict(shots=("volley",), phase="prep", joints=["hit_wrist"]),
    "high_backswing": dict(shots=("volley",), phase="prep", joints=["hit_wrist"]),
    "no_recovery": dict(shots=("bandeja",), phase="finish", joints=["left_ankle", "right_ankle"]),
}
BOTH = ("not_side_on", "no_free_hand", "moving_back")      # صح للسماش والبانديخا، فنحكم عليها حتى لو ما تأكدنا من النوع
MEASURES = {
    "contact_h": "× طولك", "elbow_deg": "°", "knee_deg": "°", "hand_up_s": "ث", "lean_deg": "°", "speed": "طول/ث",
}


def _joint(name: str, hand: str) -> int:
    free = "left" if hand == "right" else "right"
    return I[{"hit_wrist": f"{hand}_wrist", "free_wrist": f"{free}_wrist", "hit_elbow": f"{hand}_elbow"}.get(name, name)]


def joints_of(key: str, hand: str) -> list[int]:
    return [_joint(j, hand) for j in INDICATORS[key]["joints"]]


def measure(p: Person, t: float, shot: str, hand: str, net: str, fixed: bool, high: bool = False, ball: dict | None = None) -> dict:
    """high: الكاميرا عالية، فالارتفاع في الصورة مو الارتفاع الحقيقي. يرجع {checks: {المؤشر: {v: ok|issue|unknown, why, t}}, values: {القياس: رقم}, tall}."""
    h = p.cut(t - 1.5, t + 1.5).tall
    checks: dict[str, dict] = {}
    values: dict[str, float] = {}
    if not np.isfinite(h) or h < 40:
        why = "far" if np.isfinite(h) else "hidden"
        return dict(checks={k: dict(v="unknown", why=why, t=t) for k, d in INDICATORS.items() if shot in d["shots"]}, values={}, tall=0.0, side=None, clear=False)
    H, F = _joint("hit_wrist", hand), _joint("free_wrist", hand)

    def part(a: float, b: float, *js: int, most: float = 0.6) -> tuple[np.ndarray, np.ndarray] | None:
        """(الأوقات، المفاصل) إذا كانت باينة أغلب الوقت."""
        q = p.cut(t + a, t + b)
        if not len(q.t):
            return None
        ok = (q.kps[:, list(js), 2] > SEEN).all(1) & np.isfinite(q.kps[:, list(js), :2]).all((1, 2))
        return (q.t[ok], q.kps[ok]) if ok.sum() >= max(2, most * len(q.t)) else None

    def put(k: str, x: float | None, lo: float = -EPS, hi: float = EPS, at: float = t, why: str = "hidden") -> None:
        """x فوق hi سليم، وتحت lo ملاحظة، وبينهم مو واضح."""
        if shot in INDICATORS[k]["shots"]:
            v = "unknown" if x is None or not np.isfinite(x) else "ok" if x > hi else "issue" if x < lo else "unknown"
            checks[k] = dict(v=v, t=round(float(at), 3), x=None if x is None or not np.isfinite(x) else round(float(x), 3), why="" if v != "unknown" else why if x is None else "close")

    LS, RS, LH, RH, N = (I[n] for n in ("left_shoulder", "right_shoulder", "left_hip", "right_hip", "nose"))
    LA, RA = I["left_ankle"], I["right_ankle"]
    y = lambda K, *js: K[:, list(js), 1].mean(1)

    # التجهيز
    q = part(*READY, F, LS, RS, most=0.4)
    if q:       # إذا انحطت اليدين على نفس النقطة، غالبًا القارئ لخبط الحرة بيد المضرب. ما نحكم من هاللحظات
        apart = np.hypot(*(q[1][:, I["left_wrist"], :2] - q[1][:, I["right_wrist"], :2]).T) / h > 0.1
        q = (q[0][apart], q[1][apart]) if apart.sum() >= max(2, 0.4 * len(p.cut(t + READY[0], t + READY[1]).t)) else None
    if q:
        d = (y(q[1], LS, RS) - q[1][:, F, 1]) / h
        put("no_free_hand", float(np.quantile(d, 1 - HELD)), at=q[0][int(d.argmax())])
    else:
        put("no_free_hand", None)
    q = part(*READY, LS, RS)
    if net in ("left", "right"):
        put("not_side_on", None, why="view")
    elif q:
        near = np.abs(p.kps[:, LS, 0] - p.kps[:, RS, 0]) / h
        ref = float(np.nanpercentile(near, 95)) if np.isfinite(near).any() else 0.0
        w = np.abs(q[1][:, LS, 0] - q[1][:, RS, 0]) / h
        x = float(np.quantile(w, HELD))
        # أقرب للجنب من المواجهة = أكثر من 45 درجة، والمنطقة بين 40 و50 مو واضحة
        put("not_side_on", float(np.degrees(np.arccos(min(1.0, x / ref)))) if ref >= 0.15 else None, 40, 50, at=q[0][int(w.argmin())], why="ref")
    else:
        put("not_side_on", None)
    # يد المضرب: لازم تكون وصلت مستوى الكتف قبل الضربة بثلث ثانية. تحت نص الجذع = متأخرة، وبينهم مو واضح
    q = part(-1.0, -0.33, H, LS, RS, LH, RH, most=0.4)
    if q:
        d, trunk = (y(q[1], LS, RS) - q[1][:, H, 1]) / h, float(np.median(y(q[1], LH, RH) - y(q[1], LS, RS))) / h
        put("late_racket", float(np.quantile(d, 0.9)), -trunk / 2, -EPS, at=q[0][-1])
    else:
        put("late_racket", None)
    q = part(-0.8, -0.35, H, LH, RH)
    put("hand_low_ready", float(np.median(y(q[1], LH, RH) - q[1][:, H, 1]) / h) if q else None, at=t - 0.5)
    q, c = part(-0.6, -0.08, H, LS, RS), part(-0.05, 0.05, H, LS, RS)
    if q and c:
        d = (y(q[1], LS, RS) - q[1][:, H, 1]) / h
        hit = float(np.median(y(c[1], LS, RS) - c[1][:, H, 1]) / h)
        put("high_backswing", None if hit > -EPS else -float(d.max()), at=q[0][int(d.argmax())], why="high_ball")
    else:
        put("high_backswing", None)

    # الضربة
    c = part(-0.05, 0.05, H, N)
    put("low_contact", float(np.median(c[1][:, N, 1] - c[1][:, H, 1]) / h) if c and not high else None, 0.0, HEAD + EPS, why="high_view" if high else "hidden")
    # هل المضرب لمس الكرة؟ من مسار الكرة نفسها
    if ball and ball["v"] in ("hit", "miss"):
        put("missed_ball", 1.0 if ball["v"] == "hit" else -1.0)
    else:
        put("missed_ball", None, why=(ball or {}).get("why") or "ball")
    # ذراعك فوق ولا على الجنب؟ نأخذ أعلى لحظة حول الضربة. من الجنب ما نفرق بين قدامك وعلى جنبك، ومن قدام وفوق مد الذراع لقدام ينزلها في الصورة
    side = None         # 0 = فوقك تمام، و90 = على جنبك
    c = part(-0.12, 0.05, H, LS, RS, most=0.4)
    s = part(-0.08, 0.08, LS, RS, most=0.3) if ball and ball["v"] == "hit" else None
    if s:               # مكان الكرة نفسها أدق من اتجاه الذراع
        m = np.median(s[1][:, [LS, RS], :2].mean(1), 0)
        side = float(np.degrees(np.arctan2(abs(ball["x"] - m[0]), m[1] - ball["y"])))
    elif c:
        side = float(np.degrees(np.arctan2(np.abs(c[1][:, H, 0] - c[1][:, [LS, RS], 0].mean(1)), y(c[1], LS, RS) - c[1][:, H, 1])).min())
    clear = net not in ("left", "right") and not (high and net == "down")
    put("wide_contact", -side if clear and side is not None else None, -TILT[1], -TILT[0], at=t, why="hidden" if clear else "view")
    # بانديخا أو فيبورا والكرة فوق راسك تمام: ما يبقى للمضرب مكان
    put("above_head", side if clear else None, 20, 30, at=t, why="hidden" if clear else "view")
    # الكوع تحت خط الكتوف لحظة الضربة. ناخذ أعلى لحظة، والكاميرا العالية تنزل اللي وراك فنطلب فرق أكبر
    E = _joint("hit_elbow", hand)
    c = part(-0.1, 0.04, E, LS, RS)
    put("low_elbow", float(np.quantile((y(c[1], LS, RS) - c[1][:, E, 1]) / h, 0.8)) if c else None, -EPS - (0.03 if high else 0.0), at=t)
    # الكتوف لحظة الضربة: مواجهة للشبكة ولا للحين على الجنب؟
    c = part(-0.06, 0.03, LS, RS)
    near = np.abs(p.kps[:, LS, 0] - p.kps[:, RS, 0]) / h
    ref = float(np.nanpercentile(near, 95)) if np.isfinite(near).any() else 0.0
    if net in ("left", "right"):
        put("chest_open", None, why="view")
    else:
        put("chest_open", float(np.degrees(np.arccos(min(1.0, float(np.median(np.abs(c[1][:, LS, 0] - c[1][:, RS, 0]))) / h / ref)))) if c and ref >= 0.15 else None, 20, 35, at=t, why="ref")
    q = part(0.25, 0.7, LS, RS, LH, RH)
    if q:
        u = (q[1][:, [LS, RS], :2].mean(1) - q[1][:, [LH, RH], :2].mean(1))
        a = np.degrees(np.arctan2(np.abs(u[:, 0]), -u[:, 1]))
        put("off_balance", -float(np.median(a)), -TILT[1], -TILT[0], at=q[0][int(a.argmax())])
    else:
        put("off_balance", None, why="hidden" if len(p.t) and p.t[-1] >= t + 0.7 else "short")
    # رجل مرفوعة فوق ركبة الثانية مدة بعد الضربة. من فوق وورا، الرجل الممدودة لقدام تطلع في الصورة أعلى من حقيقتها، فنطلب فرق أكبر
    LK, RK = I["left_knee"], I["right_knee"]
    q = part(0.05, 0.5, LA, RA, LK, RK, most=0.4)
    if q:
        d = np.maximum(q[1][:, RK, 1] - q[1][:, LA, 1], q[1][:, LK, 1] - q[1][:, RA, 1]) / h
        k = max(2, int(np.ceil(0.12 / max(float(np.median(np.diff(q[0]))), 1e-3))))
        put("one_leg", -float(np.sort(d)[-min(k, len(d))]), -EPS - (0.2 if high else 0.0), EPS, at=q[0][int(d.argmax())])
    else:
        put("one_leg", None)
    ux = np.array(NET[net], float)

    def moved(a: float, b: float) -> float | None:
        """كم تحركت رجولك باتجاه الشبكة. موجب = قدام."""
        A, B = part(a - 0.08, a + 0.08, LA, RA), part(b - 0.08, b + 0.08, LA, RA)
        if not (A and B):
            return None
        return float((np.median(B[1][:, [LA, RA], :2].mean(1), 0) - np.median(A[1][:, [LA, RA], :2].mean(1), 0)) @ ux / h)

    def stood(a: float, b: float) -> float | None:
        """مكان الرجل اللي على الأرض، وهي الأنزل في الصورة. الرجل المرفوعة تطلع في الصورة كأنها تحركت للشبكة."""
        q = part(a, b, LA, RA)
        return None if q is None else float(np.quantile(q[1][:, [LA, RA], 1].max(1), 0.9))

    # كاميرا واطية ورا اللاعب أو قدامه: القرب من الشبكة ما يبان في الصورة
    flat = net in ("up", "down") and not high
    if net in ("up", "down"):
        A, B, C = stood(-0.45, -0.25), stood(-0.05, 0.12), stood(0.12, 0.45)
        m = (B - A) * ux[1] / h if fixed and A is not None and B is not None else None
        # لو نطيت، رجولك فوق وما نعرف مكانها. نقول سليم بس إذا نزلت مو أبعد من مكانك الأول
        if m is not None and m > -EPS and (C is None or (C - A) * ux[1] / h < -EPS):
            m = -EPS * 1.5
    else:
        m = moved(-0.35, 0.0) if fixed else None
    put("moving_back", None if m is None or flat else m + EPS, -EPS, 0.0, why="camera" if not fixed else "view" if flat else "hidden")
    end = p.t[-1] - t if len(p.t) else 0.0
    m = moved(0.15, min(1.5, end - 0.1)) if fixed and end >= 1.0 else None
    put("no_recovery", None if flat else m, EPS, 2 * EPS, at=t + min(1.0, max(0.0, end)), why="camera" if not fixed else "view" if flat else "short" if end < 1.0 else "hidden")

    # قياسات بدون حكم
    A = [I[f"{hand}_shoulder"], I[f"{hand}_elbow"], H]
    if c := part(-0.05, 0.05, *A, LA, RA):
        K = np.median(c[1], 0)
        if not high:
            values["contact_h"] = float((K[[LA, RA], 1].max() - K[H, 1]) / h)
        values["elbow_deg"] = _angle(*(K[j, :2] for j in A))
    if c := part(-0.05, 0.05, LS, RS, LH, RH):
        K = np.median(c[1], 0)[:, :2]
        u = (K[LS] + K[RS] - K[LH] - K[RH]) / 2
        values["lean_deg"] = float(np.degrees(np.arctan2(abs(u[0]), -u[1])))
    legs = [[I[f"{s}_{n}"] for n in ("hip", "knee", "ankle")] for s in ("left", "right")]
    if q := part(-0.8, 0.0, *sum(legs, [])):
        values["knee_deg"] = float(min(np.median(np.sort([_angle(*(k[j, :2] for j in L)) for k in q[1]])[:3]) for L in legs))
    if shot in OVERHEAD and (q := part(-1.4, 0.0, H, LS, RS)):
        up = (y(q[1], LS, RS) - q[1][:, H, 1]) / h > EPS
        i = len(up)
        while i and up[i - 1]:
            i -= 1
        if i < len(up):
            values["hand_up_s"] = float(t - q[0][i])
    from .moment import hand_speed

    v = hand_speed(p.cut(t - 0.4, t + 0.3), hand)
    if np.isfinite(v).any():
        values["speed"] = float(np.nanmax(v))
    return dict(checks=checks, values={k: round(v, 2) for k, v in values.items() if np.isfinite(v)}, tall=round(h, 1), side=None if side is None else round(side, 1), clear=clear)


def judge(p: Person, t: float, shot: str, hand: str, net: str, fixed: bool, high: bool = False, ball: dict | None = None, from_net: float | None = None, like=None, start: list[dict] | None = None, bounced: bool | None = None) -> dict:
    """like: دالة تاخذ النوع وترجع نوع ثاني إذا تعلمناه من تصحيحات. نفس measure، بس shot يقدر يكون auto: نعرف النوع أول، وبعدها نحكم بقواعده."""
    if shot != "auto":
        out = measure(p, t, shot, hand, net, fixed, high, ball)
        return out | dict(kind=shot, sure=True, by="you", rule=kind_of.name(p, t, hand, net, out["side"], out["clear"], high, ball, from_net, start, bounced)["kind"])
    first = measure(p, t, "smash", hand, net, fixed, high, ball)
    who = kind_of.name(p, t, hand, net, first["side"], first["clear"], high, ball, from_net, start, bounced)
    rule = who["kind"]
    if new := like(rule) if like and not (who["sure"] and who["family"] == "low") else None:      # شفنا الكرة تنزل أو ما تنزل: هذا أقوى من التشابه
        who = who | dict(kind=new, sure=False, alts=[dict(kind=rule, why="like")], signs=[dict(key="like", says=new, w=0.0, v=None)], ask=True)
    kind, sure = who["kind"], who["sure"]
    out = first if kind == "smash" else measure(p, t, kind, hand, net, fixed, high, ball)
    for k in ("wide_contact", "above_head"):        # النوع نفسه طلع من هالزاوية، فما نحكم عليها مرتين
        out["checks"].pop(k, None)
    if not sure and kind in OVERHEAD:
        for k, c in out["checks"].items():
            if k not in BOTH and k != "missed_ball" and c["v"] != "unknown":
                c |= dict(v="unknown", why="type")
    return out | dict(kind=kind, sure=sure, by="learned" if new else "app", who=who, rule=rule)


def groups(A: dict) -> dict[str, list[dict]]:
    """ضربات المقطع حسب نوعها، والأكثر أول. المقاطع القديمة كلها نوع واحد."""
    G: dict[str, list[dict]] = {}
    for s in A["shots"]:
        G.setdefault(s.get("kind") or A["shot"], []).append(s)
    return dict(sorted(G.items(), key=lambda g: (-sum(s.get("sure", True) for s in g[1]), -len(g[1]))))


def summary(shots: list[dict]) -> dict[str, dict]:
    """كل مؤشر على كل ضربات المقطع: كم مرة سليم، وكم مرة ملاحظة، وكم مرة ما بان."""
    out: dict[str, dict] = {}
    for k in INDICATORS:
        c = [(s, s["checks"][k]) for s in shots if k in s["checks"]]
        if not c:
            continue
        n = {v: sum(x["v"] == v for _, x in c) for v in ("ok", "issue", "unknown")}
        seen = n["ok"] + n["issue"]
        bad = [s["id"] for s, x in c if x["v"] == "issue"]
        why = [x["why"] for _, x in c if x["v"] == "unknown"]
        # some: طلعت في ضربة أو أكثر بس مو في أغلبها. ما نخفيها، ونقول كم مرة
        out[k] = dict(**n, seen=seen, v="unknown" if not seen else "ok" if not n["issue"] else "issue" if n["issue"] > n["ok"] else "some",
                      refs=bad, good=[s["id"] for s, x in c if x["v"] == "ok"], why=max(set(why), key=why.count) if why else "", phase=INDICATORS[k]["phase"])
    return out
