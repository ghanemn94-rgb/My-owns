"""وش كان تقدر تلعب في وقتك؟ لكل ضربة: وين لازم توقف عشان تجيها مريحة، وكم متر عنك، وكم سرعة تحتاج.

الكرة مسارها معروف من flight، ومكانك وقت ضربة الخصم من steps. ندور على المسار كله، مو بس على اللحظة اللي ضربت فيها.
مناطق الضربات بالنسبة لطولك، من وصف المرجع للضربة (فوق الراس، قدام الصدر، على جنبك). تقريبية ومن اختيارنا، وما نطلع نسبة نجاح.
"""

from __future__ import annotations

import numpy as np

from ..court import NET, L, W
from . import physics

WAIT = 0.3                  # ث: تشوف الكرة وتقرر، وتثبت رجولك قبل الضربة
EASY, HURRY = 1.5, 3.0      # م/ث: خطوات هادية، ثم لازم تستعجل. فوقها ما يمدي
CALM = 1.0                  # م/ث: خطوة أو خطوتين بهدوء
FRONT = (0.2, 0.6)          # من طولك: الكرة قدامك
CLOSE = 7.5                 # متر عن الشبكة: قبلها تقدر تلعبها في الهوا وتحافظ على مكانك
# الضربة: (على جهة المضرب من، إلى، الارتفاع من، إلى) من طولك. السالب جهة الباكهاند
ZONE = {"overhead": (-0.05, 0.25, 1.2, 1.5), "gancho": (-0.3, -0.05, 1.2, 1.5), "high_fh": (0.25, 0.5, 0.8, 1.2), "high_bh": (-0.5, -0.2, 0.8, 1.2), "low_fh": (0.2, 0.5, 0.35, 0.8), "low_bh": (-0.5, -0.2, 0.35, 0.8), "block": (-0.2, 0.2, 0.55, 0.85)}
RISK = {"overhead": "medium", "high_fh": "low", "high_bh": "medium", "low_fh": "medium", "low_bh": "medium", "bounce": "low", "ground": "low", "gancho": "high", "block": "medium"}
FAMILY = {"smash": "overhead", "bandeja": "overhead", "vibora": "overhead"}


def _need(f: dict, m: dict, z: tuple, hand: str, P: list | None = None) -> dict | None:
    """أسهل لحظة ومكان لهالضربة."""
    H, S, r, best = m["tall"], physics.coasting(m, WAIT), 1.0 if hand == "right" else -1.0, None
    for t, x, y, h in f["path"] if P is None else P:
        free = t - f["t0"] - WAIT
        if free < 0.15 or not z[2] <= h / H <= z[3] or y < NET - 0.2:
            continue
        a = sorted((x - r * z[0] * H, x - r * z[1] * H))
        b = (max(y + FRONT[0] * H, NET + 0.7), max(y + FRONT[1] * H, NET + 0.7))
        go = np.array([np.clip(S[0], max(a[0], 0.3), min(a[1], W - 0.3)) if max(a[0], 0.3) <= min(a[1], W - 0.3) else np.nan, np.clip(S[1], *b)])
        if not np.isfinite(go).all():
            continue
        d = float(np.hypot(*(go - S)))
        if best is not None and best["speed"] <= CALM:
            break                   # لقينا وحدة مريحة، والأبدر أحسن: الكرة أعلى وقدامك
        if best is None or d / free < best["speed"]:
            best = dict(speed=d / free, move=d, t=t, stand=[round(float(v), 2) for v in go], ball=[x, y, h])
    return best


def options(f: dict, m: dict, hand: str, aim: list | None = None) -> dict:
    """{v, why, all: {الضربة: …}, best, alt, risk}. ease: easy | hurry | no"""
    if f["v"] != "ok" or m["v"] != "ok":
        return dict(v="unknown", why=f["why"] or m["why"], glass=physics.glass(f, m, WAIT, False, HURRY))
    if m.get("speed") is None:
        return dict(v="unknown", why="hidden")
    A = {}
    S = physics.coasting(m, WAIT)

    def put(n: dict | None) -> dict:
        """كل خيار معه وش يحتاج: وقت، ومسافة، واتجاه، وهل تبقى قريب من الشبكة."""
        if n is None:
            return dict(ease="no", why="ball")
        go = np.array(n["stand"]) - S
        way = "none" if np.hypot(*go) < 0.4 else ("back" if go[1] > 0 else "forward") if abs(go[1]) > abs(go[0]) else "right" if go[0] > 0 else "left"
        return dict(ease="easy" if n["speed"] <= EASY else "hurry" if n["speed"] <= HURRY else "no", why="time", speed=round(n["speed"], 1), move=round(n["move"], 1), way=way, prep=round(n["t"] - f["t0"], 2), keeps=n["stand"][1] - NET <= CLOSE, t=n["t"], stand=n["stand"], ball=n["ball"])

    for k, z in ZONE.items():
        A[k] = put(_need(f, m, z, hand))
    easy_air = any(v["ease"] == "easy" for v in A.values())
    if f.get("wall"):
        A["bounce"] = dict(ease="easy", why="", speed=0.0, move=0.0, t=f["path"][-1][0], stand=m["start"], ball=f["path"][-1][1:], out=True)
        gate = dict(v="supported", why="out", checks={})
    else:
        gate = physics.glass(f, m, WAIT, easy_air, HURRY)
        # ما يصير خيار إلا إذا الكرة توصل الزجاج وترجع تنلعب، وأنت توصل لها، وترك مكانك يستاهل
        A["bounce"] = dict(ease="no", why=gate["why"]) if gate["v"] != "supported" else dict(ease="easy" if gate["speed"] <= EASY else "hurry", why="time", speed=gate["speed"], move=gate["move"], t=f["land"][0], stand=[f["land"][1], min(f["land"][2] + 0.3, L - 1.5)], ball=f["land"][1:])
        A["ground"] = dict(ease="no", why="ball")
        if q := physics.landing(f):
            P = physics.after(q[0], float(np.mean(physics.FLOOR_UP)), float(np.mean(physics.FLOOR_ON)), 0.7)["first"].tolist()
            G = [g for k in ("low_fh", "low_bh") if (g := _need(f, m, ZONE[k], hand, P))]
            A["ground"] = put(min(G, key=lambda g: g["speed"], default=None))
            if A["ground"]["ease"] != "no" and easy_air and A["ground"]["stand"][1] - S[1] > physics.RETREAT:
                A["ground"] |= dict(ease="no", why="far")
    air = ["overhead", "high_fh", "high_bh", "low_fh", "low_bh", "block"]
    order = [*air, "ground", "bounce", "gancho"] if m["start"][1] - NET <= CLOSE else ["overhead", "ground", "bounce", *air[1:], "gancho"]
    if A.get("bounce", {}).get("out"):
        order = ["bounce", *air]
    for a, b in (("high_fh", "high_bh"), ("low_fh", "low_bh")):      # نفس السهولة: نقدم الجهة اللي الكرة جاية عليها، يعني الأقل حركة
        if A.get(a, {}).get("ease") == A.get(b, {}).get("ease") in ("easy", "hurry") and A[b]["speed"] < A[a]["speed"]:
            i = order.index(a)
            order[i], order[i + 1] = b, a
    easy = [k for k in order if A.get(k, {}).get("ease") == "easy"]
    hurry = [k for k in order if A.get(k, {}).get("ease") == "hurry"]
    side = lambda k: k.split("_")[-1]
    best = (easy or hurry or [None])[0]
    alt = next((k for k in easy if k not in (best, "block") and not (side(k) == side(best) and k != "bounce")), None)
    risk = next((k for k in hurry if k not in (best, alt)), None)
    return dict(v="ok" if best else "none", why="" if best else "time", all=A, glass=gate, best=best, alt=alt, risk=risk, aim=aim)
