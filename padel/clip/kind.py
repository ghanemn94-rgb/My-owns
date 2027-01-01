"""وش الضربة هذي؟ من الحركة كاملة: قبل الضربة، ولحظتها، وبعدها. مو من لقطة وحدة، ولا من اسم الملف.

كل دليل يقول رأيه لحاله، ونجمعهم. إذا اختلفوا أو ما بان أهم دليل نقول (غالبًا) وما نحكم إلا على المشترك بين الأنواع.
ما نكتب نسبة ثقة، لأن ما عندنا مقاطع كفاية نقيسها عليها.
"""

from __future__ import annotations

import numpy as np

from ..tracks import I
from .follow import Person

EPS = 0.05
TILT = (45, 55)         # الكرة أو الذراع: تحتها فوقك، وفوقها على جنبك، وبينها مو واضح
OVERHEAD = ("smash", "bandeja", "vibora")
COMPACT = 0.55          # من طولك: أطول طريق لليد قبل فولي قصير. أكثر من كذا غالبًا ضربة أرضية

# شجرة الضربات. judged: لها قواعد تقييم. seen: نتعرف على عائلتها بس. named: نعرف اسمها وما نقدر نميزها من مقطع للحين، مع السبب
TREE: dict[str, dict] = {
    "smash": dict(family="overhead", status="judged"),
    "bandeja": dict(family="overhead", status="judged"),
    "vibora": dict(family="overhead", status="judged", needs="racket_path"),
    "volley": dict(family="net", status="judged", needs="bounce"),
    "ground": dict(family="low", status="seen", needs="bounce"),
    "serve": dict(family="start", status="seen"),
} | {k: dict(family=f, status="named", needs=n) for f, n, ks in (
    ("overhead", "racket_path", ("flat_smash", "kick_smash", "rulo", "gancho")),
    ("low", "bounce", ("forehand", "backhand", "half_volley", "drop_shot", "chiquita")),
    ("net", "racket_path", ("forehand_volley", "backhand_volley", "block_volley", "drop_volley")),
    ("defence", "walls", ("lob", "bajada", "back_glass", "double_wall", "contra_pared")),
    ("start", "rally", ("return",))) for k in ks}


def level(p: Person, t: float, hand: str) -> str:
    """overhead أو low أو unknown."""
    q = p.cut(t - 0.25, t + 0.12)       # أسرع لحظة تجي بعد الضربة، واليد وقتها نزلت
    H, N = I[f"{hand}_wrist"], I["nose"]
    if not len(q.t) or not np.isfinite(q.kps[:, [H, N], 1]).any():
        return "unknown"
    if np.nanmax(q.kps[:, N, 1] - q.kps[:, H, 1]) > EPS * q.tall:
        return "overhead"
    # فوق الكتف وتحت الراس: بانديخا أو فولي عالي أو تصوير من فوق. ما نقدر نجزم.
    # نشوف قبل أسرع لحظة بس، لأن الضربة العادية ترفع اليد بعدها
    q = q.cut(t - 0.25, t + 0.001)
    if not len(q.t):
        return "low"
    y = q.kps[:, [I["left_shoulder"], I["right_shoulder"]], 1].mean(1) - q.kps[:, H, 1]
    return "unknown" if np.isfinite(y).any() and np.nanmax(y) > EPS * q.tall else "low"


def signs(p: Person, t: float, hand: str, net: str, side: float | None, clear: bool, high: bool, ball: dict | None) -> list[dict]:
    """الأدلة: [{key, says: النوع أو '' إذا محايد, w: وزنه, v: القياس}]. اللي ما يبان ما يدخل."""
    h = p.cut(t - 1.5, t + 1.5).tall
    out: list[dict] = []
    if not np.isfinite(h) or h < 40:
        return out
    if side is not None:
        far = side <= TILT[0] or side >= TILT[1]
        out.append(dict(key="ball_place" if ball and ball["v"] == "hit" else "arm_place", says="smash" if side <= sum(TILT) / 2 else "bandeja", w=2.0 if clear and far else 0.75, v=round(side)))
    H, body = I[f"{hand}_wrist"], [I[n] for n in ("left_shoulder", "right_shoulder", "left_hip", "right_hip")]
    q = p.cut(t - 0.03, t + 0.3)
    ok = (q.kps[:, [H, *body], 2] > 0.4).all(1) if len(q.t) else np.zeros(0, bool)
    if ok.sum() >= 4 and q.t[ok][-1] - q.t[ok][0] > 0.15 and net in ("up", "down"):
        # وين راحت يدك بعد الضربة: عرض جسمك ولا لتحت؟ من ورا أو قدام بس
        w = (q.kps[ok, H, :2] - q.kps[ok][:, body, :2].mean(1)) / h
        d = w[np.abs(q.t[ok] - t - 0.2).argmin()] - w[0]
        right = (hand == "right") == (net == "up")      # يد المضرب على يمين الصورة؟
        across = -d[0] if right else d[0]
        if np.hypot(*d) > 0.25:
            out.append(dict(key="finish_across" if across > d[1] else "finish_down", says="bandeja" if across > d[1] else "smash", w=1.0, v=[round(float(across), 2), round(float(d[1]), 2)]))
    q = p.cut(t - 0.65, t + 0.06)
    A = [I["left_ankle"], I["right_ankle"]]
    ok = (q.kps[:, A, 2] > 0.4).all(1) if len(q.t) else np.zeros(0, bool)
    if ok.sum() >= 6:
        y, d = q.kps[ok][:, A, 1].max(1), q.t[ok] - t
        a, b = y[d < -0.3], y[d > -0.06]
        # من كاميرا عالية، المشي للشبكة يرفع الرجول في الصورة كأنها نطة، فنطلب فرق كبير
        if len(a) and len(b) and (np.median(a) - np.median(b)) / h > (0.3 if high else 0.12):
            out.append(dict(key="jump", says="smash", w=0.5, v=round(float((np.median(a) - np.median(b)) / h), 2)))
    return out


STILL, WENT, SMALLER = 0.15, 0.3, 0.92      # من طولك: أكثر حركة لوسطك قبل الإرسال، وأقل تقدم بعده، وكم تصغر في الصورة. اخترناها من مقاطع قليلة


def serve(p: Person, t: float, hand: str, net: str) -> list[dict]:
    """إرسال؟ واقف مكانك قبله وتتقدم للشبكة بعده. ضربة اللعب العادي ما تجمع الثنتين. فاضي إذا لا، أو إذا ما بان اللي بعدها."""
    if net not in ("up", "down"):
        return []
    h = p.cut(t - 1.5, t + 1.5).tall
    if not np.isfinite(h) or h < 40 or level(p, t, hand) == "overhead":
        return []
    H, S = [I["left_hip"], I["right_hip"]], [I["left_shoulder"], I["right_shoulder"]]

    def mid(a: float, b: float) -> tuple[np.ndarray, float] | None:
        q = p.cut(t + a, t + b)
        ok = (q.kps[:, H + S, 2] > 0.35).all(1) if len(q.t) else np.zeros(0, bool)
        if ok.sum() < 4 or ok.mean() < 0.5:
            return None
        k = q.kps[ok]
        return k[:, H, :2].mean(1), float(np.median(k[:, H, 1].mean(1) - k[:, S, 1].mean(1)))
    A, B, C = mid(-1.1, -0.4), mid(-0.2, 0.1), mid(1.2, 2.2)
    if A is None or B is None or C is None or B[1] <= 0:
        return []
    drift = float(np.hypot(*np.ptp(A[0], axis=0))) / h
    went = float(np.median(B[0][:, 1]) - np.median(C[0][:, 1])) / h * (1 if net == "up" else -1)
    size = C[1] / B[1]
    if drift > STILL or went < WENT or (size > SMALLER if net == "up" else size < 1 / SMALLER):
        return []
    return [dict(key="stood_still", says="serve", w=1.5, v=round(drift, 2)), dict(key="went_in", says="serve", w=1.5, v=round(went, 2))]


def serves(p: Person, hand: str, net: str) -> list[float]:
    """أوقات الإرسال في المقطع. سحبة الإرسال ونزلة اليد بعده ممكن تطلع أسرع منه، فنمر على كل حركة لحالها وناخذ آخر حركة سريعة بين المتقاربة."""
    from .moment import MIN_SWING, hand_speed

    v = np.nan_to_num(hand_speed(p, hand), nan=0.0)
    out: list[list[tuple[float, float]]] = []
    for i in range(1, len(v) - 1):
        if v[i] >= MIN_SWING and v[i] >= v[i - 1] and v[i] > v[i + 1] and serve(p, float(p.t[i]), hand, net):
            t = float(p.t[i])
            if out and t - out[-1][-1][0] < 1.0:
                out[-1].append((t, float(v[i])))
            else:
                out.append([(t, float(v[i]))])
    return [max(t for t, x in g if x >= 0.6 * max(y for _, y in g)) for g in out]


def serve_near(p: Person, t: float, hand: str, net: str) -> list[dict]:
    """أدلة أقرب إرسال لهاللحظة، أو فاضي. ضربة ويدك فوق راسك مو إرسال، حتى لو جنبها حركة تشبهه."""
    if level(p, t, hand) == "overhead":
        return []
    s = min(serves(p, hand, net), key=lambda s: abs(s - t), default=None)
    return serve(p, s, hand, net) if s is not None and abs(s - t) < 0.4 else []


def high_return(p: Person, t: float, hand: str, net: str) -> list[dict]:
    """كرة عند الكتف ترجعها ويدك طلعت مع الضربة: مو ضربة فوق الراس. يدك ما عدّت راسك بوضوح، ويدك الثانية تحت كتفك طول التجهيز.
    الضربة العالية بدون يد حرة تطلع هنا بعد، فنقولها بديل."""
    H, F, N = I[f"{hand}_wrist"], I["left_wrist" if hand == "right" else "right_wrist"], I["nose"]
    S = [I["left_shoulder"], I["right_shoulder"]]
    q = p.cut(t - 0.65, t + 0.05)
    ok = (q.kps[:, [H, F, N, *S], 2] > 0.3).all(1) if len(q.t) else np.zeros(0, bool)
    if ok.sum() < 6:
        return []
    k, d = q.kps[ok], q.t[ok] - t
    y = k[:, S, 1].mean(1)
    over = np.sort((k[:, N, 1] - k[:, H, 1]) / q.tall)[-2]         # لقطة وحدة ممكن تكون رجفة
    if not np.isfinite(over) or not np.isfinite(y).all() or over > 2 * EPS or np.quantile((y - k[:, F, 1]) / q.tall, 0.9) > -EPS:
        return []
    E = [dict(key="shoulder_high", says="ground", w=1.5, v=round(float(over), 2))]
    early = d < -0.3
    if net in ("up", "down") and early.sum() >= 3:
        x = float(np.median(k[early, H, 0] - k[early][:, S, 0].mean(1))) / q.tall * (1 if (hand == "right") == (net == "up") else -1)
        if abs(x) > 0.12:
            E.append(dict(key="forehand_side" if x > 0 else "backhand_side", says="", w=0.0, v=round(x, 2)))
    return E


NEAR_NET, DEEP = 4.5, 6.95       # بالمتر من الشبكة. قريب منها الغالب فولي، وورا خط الإرسال الغالب أرضية. حدود اخترناها حنا


def low_kind(p: Person, t: float, hand: str, net: str, from_net: float | None = None) -> tuple[str, list[dict]]:
    """تحت الكتف: فولي أو ضربة أرضية. الفرق الأكيد إن الكرة تنط، وهذا ما نشوفه، فالجواب دايم تخمين.
    from_net: كم تبعد عن الشبكة وقت الضربة، إذا عرفنا الملعب."""
    E: list[dict] = []
    if from_net is not None and from_net <= NEAR_NET:
        E.append(dict(key="near_net", says="volley", w=1.5, v=round(from_net, 1)))
    elif from_net is not None and from_net >= DEEP:
        E.append(dict(key="deep", says="ground", w=1.5, v=round(from_net, 1)))
    H, body = I[f"{hand}_wrist"], [I[n] for n in ("left_shoulder", "right_shoulder", "left_hip", "right_hip")]
    q = p.cut(t - 0.6, t + 0.02)
    ok = (q.kps[:, [H, *body], 2] > 0.4).all(1) if len(q.t) else np.zeros(0, bool)
    if ok.sum() < 6:
        return E[0]["says"] if E else "ground", E
    w = (q.kps[ok, H, :2] - q.kps[ok][:, body, :2].mean(1)) / q.tall
    n = max(1, len(w) // 12)
    way = float(np.linalg.norm(np.diff(w[::n], axis=0), axis=1).sum())
    E += [dict(key="short_swing" if way < COMPACT else "long_swing", says="volley" if way < COMPACT else "ground", w=1.0, v=round(way, 2))]
    if net in ("up", "down"):
        right = (hand == "right") == (net == "up")
        x = float(np.median(w[-3:, 0])) * (1 if right else -1)
        if abs(x) > 0.12:
            E.append(dict(key="forehand_side" if x > 0 else "backhand_side", says="", w=0.0, v=round(x, 2)))
    return E[0]["says"], E


def name(p: Person, t: float, hand: str, net: str, side: float | None, clear: bool, high: bool = False, ball: dict | None = None, from_net: float | None = None, start: list[dict] | None = None, bounced: bool | None = None) -> dict:
    """bounced: هل الكرة نزلت الأرض قبل الضربة، من مسارها (flight)، وهذا يحسم بين الفولي والأرضية. None: ما ندري. start: أدلة الإرسال من المقطع كله (serve_near)، لأن p حول الضربة بس. {kind, sure, family, alts:[{kind, why}], signs, missing:[...], ask: هل نطلب تأكيد اللاعب}"""
    if E := start or serve(p, t, hand, net):
        return dict(kind="serve", sure=False, family="start", alts=[dict(kind="ground", why="rally")], signs=E, missing=["rally"], ask=False)
    lv = level(p, t, hand)
    if bounced is not None and (lv == "low" or lv != "low" and not (ball and ball["v"] == "hit") and high_return(p, t, hand, net)):
        kind, E = "ground" if bounced else "volley", low_kind(p, t, hand, net, from_net)[1]
        return dict(kind=kind, sure=True, family="low", alts=[], signs=[dict(key="bounced" if bounced else "in_air", says=kind, w=3.0, v=None)] + [e for e in E if e["says"] in ("", kind)], missing=["racket_path"], ask=False)
    if lv != "low" and not (ball and ball["v"] == "hit") and (E := high_return(p, t, hand, net)):
        return dict(kind="ground", sure=False, family="low", alts=[dict(kind="bandeja", why="height")], signs=E, missing=["bounce", "racket_path"], ask=True)
    if lv == "low":
        kind, E = low_kind(p, t, hand, net, from_net)
        return dict(kind=kind, sure=False, family="low", alts=[dict(kind="volley" if kind == "ground" else "ground", why="bounce")], signs=E, missing=["bounce", "racket_path"], ask=True)
    E = signs(p, t, hand, net, side, clear, high, ball)
    score = {k: sum(e["w"] for e in E if e["says"] == k) for k in ("smash", "bandeja")}
    kind = "bandeja" if score["bandeja"] > score["smash"] else "smash"
    other = "smash" if kind == "bandeja" else "bandeja"
    sure = score[kind] >= 2 and score[kind] - score[other] >= 1.5
    # الفيبورا والبانديخا نفس الجسم تقريبًا، والفرق مرور المضرب حول الكرة ولفّها. ما نشوفهم، فنقولها بديل دايم
    alts = [dict(kind=other, why="mixed")] if not sure else []
    if kind == "bandeja" or not sure:
        alts.append(dict(kind="vibora", why="racket_path"))
    return dict(kind=kind, sure=sure, family="overhead", alts=alts, signs=E, missing=["racket_path"] + ([] if ball and ball["v"] == "hit" else ["ball"]) + ([] if clear else ["view"]), ask=not sure)
