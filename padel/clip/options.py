"""وش كان تقدر تلعب في وقتك؟ لكل ضربة: وين لازم توقف عشان تجيها مريحة، وكم متر عنك، وكم سرعة تحتاج.

الكرة مسارها معروف من flight، ومكانك وقت ضربة الخصم من steps. ندور على المسار كله، مو بس على اللحظة اللي ضربت فيها.
مناطق الضربات بالنسبة لطولك، من وصف المرجع للضربة (فوق الراس، قدام الصدر، على جنبك). تقريبية ومن اختيارنا، وما نطلع نسبة نجاح.
"""

from __future__ import annotations

import numpy as np

from ..court import NET, L, W

WAIT = 0.3                  # ث: تشوف الكرة وتقرر، وتثبت رجولك قبل الضربة
EASY, HURRY = 1.5, 3.0      # م/ث: خطوات هادية، ثم لازم تستعجل. فوقها ما يمدي
CALM = 1.0                  # م/ث: خطوة أو خطوتين بهدوء
FRONT = (0.2, 0.6)          # من طولك: الكرة قدامك
CLOSE = 7.5                 # متر عن الشبكة: قبلها تقدر تلعبها في الهوا وتحافظ على مكانك
# الضربة: (على جهة المضرب من، إلى، الارتفاع من، إلى) من طولك. السالب جهة الباكهاند
ZONE = {"overhead": (-0.05, 0.25, 1.2, 1.5), "high_fh": (0.25, 0.5, 0.8, 1.2), "high_bh": (-0.5, -0.2, 0.8, 1.2), "low_fh": (0.2, 0.5, 0.35, 0.8), "low_bh": (-0.5, -0.2, 0.35, 0.8)}
RISK = {"overhead": "medium", "high_fh": "low", "high_bh": "medium", "low_fh": "medium", "low_bh": "medium", "bounce": "low"}
FAMILY = {"smash": "overhead", "bandeja": "overhead", "vibora": "overhead"}


def _need(f: dict, m: dict, z: tuple, hand: str) -> dict | None:
    """أسهل لحظة ومكان لهالضربة."""
    H, S, r, best = m["tall"], np.array(m["start"]), 1.0 if hand == "right" else -1.0, None
    for t, x, y, h in f["path"]:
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
        return dict(v="unknown", why=f["why"] or m["why"])
    if m.get("speed") is None:
        return dict(v="unknown", why="hidden")
    A = {}
    for k, z in ZONE.items():
        n = _need(f, m, z, hand)
        A[k] = dict(ease="no", why="ball") if n is None else dict(ease="easy" if n["speed"] <= EASY else "hurry" if n["speed"] <= HURRY else "no", why="time", speed=round(n["speed"], 1), move=round(n["move"], 1), t=n["t"], stand=n["stand"], ball=n["ball"])
    land = f.get("land")
    if land and not f.get("wall") and m["start"][1] < land[2] < L - 0.4 and 0 <= land[1] <= W:
        # تنزل وراك وتضرب الزجاج، وعندك وقت لين ترجع منه
        stand = [round(float(np.clip(land[1], 0.8, W - 0.8)), 2), round(min(land[2] + 0.3, L - 1.5), 2)]
        d, free = float(np.hypot(*(np.array(stand) - m["start"]))), land[0] + 0.7 - f["t0"] - WAIT
        A["bounce"] = dict(ease="easy" if d / free <= EASY else "hurry" if d / free <= HURRY else "no", why="time", speed=round(d / free, 1), move=round(d, 1), t=land[0], stand=stand, ball=land[1:])
    elif f.get("wall"):
        A["bounce"] = dict(ease="easy", why="", speed=0.0, move=0.0, t=f["path"][-1][0], stand=m["start"], ball=f["path"][-1][1:], out=True)
    air = [k for k in ("overhead", "high_fh", "high_bh", "low_fh", "low_bh") if k in A]
    order = [*air, "bounce"] if m["start"][1] - NET <= CLOSE else ["overhead", "bounce", *air[1:]]
    if A.get("bounce", {}).get("out"):
        order = ["bounce", *air]
    easy = [k for k in order if A.get(k, {}).get("ease") == "easy"]
    hurry = [k for k in order if A.get(k, {}).get("ease") == "hurry"]
    side = lambda k: k.split("_")[-1]
    best = (easy or hurry or [None])[0]
    alt = next((k for k in easy if k != best and not (side(k) == side(best) and k != "bounce")), None)
    alt = alt or next((k for k in ("bounce",) if k != best and k in hurry), None)
    risk = next((k for k in hurry if k not in (best, alt)), None)
    return dict(v="ok" if best else "none", why="" if best else "time", all=A, best=best, alt=alt, risk=risk, aim=aim)
