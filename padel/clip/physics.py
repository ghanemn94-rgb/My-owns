"""هل يصير فعلًا؟ نكمّل مسار الكرة الجاية بعد أول نطة، ونشوف هل توصل الزجاج وترجع كرة تنلعب.

كله توقع لشيء ما صار (HYPOTHETICAL)، من نقاط الكرة قبل ضربتك بس. نجربه بكل المسارات الممكنة من خطأ القياس، وبمدى لارتداد الأرض والزجاج.
مدى الارتداد تقريبي: قاعدة كرة البادل (ترتد 135 إلى 145 سم من 254) تعطي 0.73 إلى 0.76 على أرض صلبة، والعشب والرمل أقل. ما قسناه على ملعبك.
"""

from __future__ import annotations

from itertools import product

import numpy as np

from ..court import NET, L, W
from .flight import fly

FLOOR_UP, FLOOR_ON = (0.6, 0.75), (0.6, 0.85)     # كم يبقى من السرعة بعد الأرض: لفوق، ولقدام
GLASS, SLIDE = (0.6, 0.8), 0.9                    # وبعد الزجاج: عكس اتجاهه، ومعه
STEP, LONG = 0.02, 2.6
PLAY_Z = (0.25, 1.2)                              # من طولك: ارتفاع كرة تنلعب بعد الزجاج
ARM = 0.9                                         # متر: ذراع ومضرب
MOST = 0.9                                        # نقول "مدعوم" إذا تسع من كل عشر مسارات تتفق
RETREAT = 1.5                                     # متر لورا: أكثر من كذا تترك مكانك


def landing(f: dict) -> list[list[float]]:
    """حالات أول نطة الممكنة: [وقت، x، y، vx، vy، vz]. من flight إذا موجودة، وإلا من آخر المسار."""
    if f.get("spread"):
        return f["spread"]
    if not f.get("land") or f.get("wall") or len(f["path"]) < 3:
        return []
    a, b = np.array(f["path"][-3]), np.array(f["path"][-1])
    return [[b[0], b[1], b[2], *((b[1:] - a[1:]) / max(b[0] - a[0], 1e-3))]]


def after(s: list, up: float, on: float, glass: float) -> dict:
    """من أول نطة لين الثانية. {first: المسار قبل الزجاج، wall: back|side|None، t، z، back: المسار بعد الزجاج}"""
    t, x, y, vx, vy, vz = s
    first = fly(np.array([x, y, 0.035, vx * on, vy * on, abs(vz) * up]), 0.0, T := np.arange(0, LONG, STEP))
    down = np.where(first[1:, 2] < 0.033)[0]
    end = int(down[0]) + 1 if len(down) else len(T) - 1
    out = np.where((first[:, 1] >= L) | (first[:, 0] <= 0) | (first[:, 0] >= W))[0]
    n = int(out[0]) if len(out) else None
    if n is None or n >= end:
        return dict(wall=None, first=np.c_[t + T[:end], first[:end]], back=np.zeros((0, 4)))
    n = max(n, 1)
    v, side = (first[n] - first[n - 1]) / STEP, first[n, 1] < L
    v = v * (np.array([-glass, SLIDE, SLIDE]) if side else np.array([SLIDE, -glass, SLIDE]))
    p = np.array([np.clip(first[n, 0], 0.03, W - 0.03), min(first[n, 1], L - 0.03), first[n, 2]])
    b = fly(np.r_[p, v], 0.0, T)
    down = np.where(b[1:, 2] < 0.033)[0]
    m = int(down[0]) + 1 if len(down) else len(T)
    ok = (b[:m, 0] >= 0) & (b[:m, 0] <= W) & (b[:m, 1] <= L) & (b[:m, 1] > NET)
    m = int(np.argmin(ok)) if not ok.all() else m
    return dict(wall="side" if side else "back", t=float(t + T[n]), z=float(p[2]), first=np.c_[t + T[:n], first[:n]], back=np.c_[t + T[n] + T[:m], b[:m]])


def floor(f: dict) -> tuple[tuple, tuple]:
    """كم يبقى من السرعة بعد الأرض (لفوق، ولقدام). إذا شفنا النطة نفسها ناخذها، وإلا المدى التقريبي."""
    return ((f["keeps"][0],), (f["keeps"][1],)) if f.get("keeps") else (FLOOR_UP, FLOOR_ON)


def coasting(m: dict, wait: float) -> np.ndarray:
    """وين جسمك بعد وقت القرار: اندفاعك ما يوقف في لحظة."""
    return np.array(m["start"], float) + np.array(m.get("vel") or [0.0, 0.0]) * wait / 2


def reach(P: np.ndarray, S: np.ndarray, t0: float, wait: float, tall: float, z: tuple = PLAY_Z) -> tuple[float, float] | None:
    """(أقل سرعة تحتاجها، كم متر) عشان توصل لأي نقطة على هالمسار."""
    k = P[(P[:, 3] >= z[0] * tall) & (P[:, 3] <= z[1] * tall)]
    free = k[:, 0] - t0 - wait
    k, free = k[free > 0.15], free[free > 0.15]
    if not len(k):
        return None
    d = np.maximum(np.hypot(*(k[:, 1:3] - S).T) - ARM, 0)
    i = int((d / free).argmin())
    return float(d[i] / free[i]), float(d[i])


def glass(f: dict, m: dict, wait: float, easy_air: bool, hurry: float) -> dict:
    """{v: supported|conditional|unlikely|insufficient، why، checks، reach، move، back}.

    why: ball ما توصل أو ما ترتد | time ما يمديك | far تترك مكانك وعندك ضربة أسهل | doubt المسارات الممكنة ما تتفق | evidence
    """
    ask = ("deep", "inside", "reaches", "before_second", "rebound", "reachable", "beneficial")
    if f["v"] != "ok" or m["v"] != "ok":
        return dict(v="insufficient", why="evidence", checks=dict.fromkeys(ask, "unknown"))
    A = landing(f)
    if not A:
        return dict(v="insufficient", why="evidence", checks=dict.fromkeys(ask, "unknown"))
    S, R = coasting(m, wait), []
    for s, (u, o, g) in product(A, product(*floor(f), GLASS)):
        q = after(s, u, o, g)
        inside = 0 <= s[1] <= W and s[2] <= L
        can = reach(q["back"], S, f["t0"], wait, m["tall"]) if q["wall"] and inside else None
        R.append((s[2] > S[1], inside, q["wall"] is not None, can is not None, can is not None and can[0] <= hurry, can[1] if can else np.nan, can[0] if can else np.nan))
    R = np.array(R, float)
    n = R[:, :5].mean(0)
    say = lambda x: "yes" if x >= MOST else "no" if x == 0 else "unsure"
    move = float(np.nanmedian(R[:, 5])) if np.isfinite(R[:, 5]).any() else None
    land = float(np.median([s[2] for s in A]))
    leave = max(land - float(S[1]), 0.0)
    good = not (easy_air and leave > RETREAT)
    C = dict(deep=say(n[0]), inside=say(n[1]), reaches=say(n[2]), before_second=say(n[2]), rebound=say(n[3]), reachable=say(n[4]), beneficial="yes" if good else "no")
    if n[2] == 0 or n[3] == 0:
        v, why = "unlikely", "ball"
    elif n[4] == 0:
        v, why = "unlikely", "time"
    elif not good:
        v, why = "conditional", "far"
    elif min(n[1:5]) < MOST:
        v, why = "conditional", "doubt"
    else:
        v, why = "supported", ""
    return dict(v=v, why=why, checks=C, speed=round(float(np.nanmedian(R[:, 6])), 1) if move is not None else None, move=round(move, 1) if move is not None else None, back=round(leave, 1), paths=len(R),
                land_y=[round(float(v), 1) for v in np.percentile([s[2] for s in A], [10, 90])], from_glass=round(L - land, 1))
