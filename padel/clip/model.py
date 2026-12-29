"""حركة "المفروض": شكل مرسوم يسوي الضربة كاملة من نفس زاوية تصويرك.

هذي رسمة توضيحية سويناها من شرح المرجع (padel/knowledge)، مو تصوير مدرب ولا قياس، وزواياها مو أرقام يقاس عليها.
الجسم بالمتر لشخص طوله 1.75: x يمين اللاعب، y باتجاه الشبكة، z فوق. والوقت بالثانية من لحظة الضربة.
"""

from __future__ import annotations

from functools import lru_cache

import cv2
import numpy as np
from scipy.interpolate import PchipInterpolator

SHOTS = ("smash", "bandeja", "vibora")
SHOULDER, HIP, TRUNK, THIGH, SHIN, UPPER, FORE = 0.19, 0.115, 0.50, 0.45, 0.45, 0.30, 0.28
TALL = 1.75
START, END = -1.1, 0.95
PHASE = {"prep": -0.35, "contact": 0.0, "finish": 0.4}      # وين توقف الحركة مع كل نوع ملاحظة
F = ("px", "py", "pz", "hip", "sho", "roll", "lx", "ly", "rx", "ry", "rz", "fx", "fy", "fz", "ax", "ay", "az", "bx", "by", "bz", "kx", "ky", "kz")
# الحوض، لفة الحوض والكتوف (90 = على الجنب)، ميلان الكتوف، ميلان الجذع، يد المضرب، اليد الثانية (من وسط الكتوف)، الرجل اليمين، اليسار، اتجاه المضرب
SMASH = {
    -1.10: (0, -.05, .87, 5, 5, 0, 0, .10, .14, .36, -.22, -.04, .38, -.20, .23, -.05, 0, -.23, 0, 0, -.25, .45, .85),
    -0.75: (0, -.12, .88, 60, 80, 0, 0, .02, .20, -.30, .10, -.04, .52, .30, .12, -.42, 0, -.08, .20, 0, .10, -.10, .98),
    -0.35: (0, -.14, .82, 65, 88, -14, 0, -.05, .17, -.34, .10, .02, .40, .54, .10, -.42, 0, -.06, .22, 0, .10, -.05, .99),
    -0.13: (0, -.02, .90, 30, 45, 8, -.04, .02, .20, -.20, .16, -.14, .34, .10, .12, -.36, .04, -.10, .24, 0, -.15, -.35, -.90),
    0.00: (-.02, .08, .97, 5, 10, 24, -.09, .07, .20, .16, .60, -.16, .22, -.22, .13, -.16, .07, -.12, .25, .02, .05, .18, .98),
    0.15: (0, .16, .92, -15, -20, 8, -.05, .15, .02, .52, -.02, -.24, .14, -.28, .14, .02, .06, -.13, .26, 0, -.25, .75, -.60),
    0.40: (0, .28, .87, -12, -25, 0, 0, .14, -.24, .30, -.38, -.28, .18, -.14, .20, .44, 0, -.17, .24, 0, -.65, .15, -.65),
    0.95: (0, .42, .87, 0, 0, 0, 0, .10, .14, .36, -.22, -.04, .38, -.20, .23, .42, 0, -.23, .42, 0, -.25, .45, .85),
}
BANDEJA = SMASH | {
    -0.35: (0, -.14, .84, 65, 88, 0, 0, 0, .24, -.32, .18, -.02, .50, .34, .10, -.42, 0, -.06, .22, 0, .05, -.10, .98),
    -0.13: (0, -.06, .87, 55, 65, 0, 0, .02, .36, -.24, .26, -.06, .46, .16, .11, -.40, 0, -.07, .22, 0, .25, -.45, .80),
    0.00: (0, .00, .89, 40, 42, 0, 0, .05, .50, .12, .25, -.18, .30, -.05, .12, -.34, .03, -.08, .24, 0, .62, .25, .62),
    0.15: (0, .10, .88, 15, 12, 0, 0, .08, .22, .50, -.06, -.26, .20, -.10, .14, -.10, .05, -.12, .25, 0, .10, .85, .10),
}


@lru_cache
def _curve(shot: str):
    K = BANDEJA if shot in ("bandeja", "vibora") else SMASH
    t = sorted(K)
    return PchipInterpolator(t, np.array([K[x] for x in t], float))


def _bend(a: np.ndarray, b: np.ndarray, p: float, q: float, pole: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(المفصل الوسط، الطرف) بطول ثابت للعظم. pole: لأي جهة ينثني."""
    d = b - a
    n = float(np.linalg.norm(d)) or 1e-6
    u = d / n
    n = float(np.clip(n, abs(p - q) + 1e-3, 0.999 * (p + q)))
    x = (p * p - q * q + n * n) / (2 * n)
    w = pole - (pole @ u) * u
    w /= np.linalg.norm(w) or 1.0
    return a + u * x + w * np.sqrt(max(p * p - x * x, 0.0)), a + u * n


def pose(shot: str, d: float) -> dict[str, np.ndarray]:
    """مفاصل لاعب يمين بالمتر عند الوقت d من الضربة."""
    v = dict(zip(F, _curve(shot)(float(np.clip(d, START, END)))))
    turn = lambda deg, w, roll=0.0: np.array([np.cos(np.radians(deg)) * np.cos(np.radians(roll)), -np.sin(np.radians(deg)) * np.cos(np.radians(roll)), np.sin(np.radians(roll))]) * w
    face = lambda deg: np.array([np.sin(np.radians(deg)), np.cos(np.radians(deg)), 0.0])
    P = np.array([v["px"], v["py"], v["pz"]])
    C = P + np.array([v["lx"], v["ly"], 0.0]) + [0, 0, np.sqrt(TRUNK ** 2 - v["lx"] ** 2 - v["ly"] ** 2)]
    s, h = turn(v["sho"], SHOULDER, v["roll"]), turn(v["hip"], HIP)
    J = dict(neck=C, right_shoulder=C + s, left_shoulder=C - s, right_hip=P + h, left_hip=P - h)
    J["head"] = C + np.array([v["lx"] * 0.3, 0.02 + v["ly"] * 0.3, 0.21])
    out = face(v["sho"])
    J["right_elbow"], J["right_wrist"] = _bend(J["right_shoulder"], C + [v["rx"], v["ry"], v["rz"]], UPPER, FORE, np.array([0.7, -0.5, -0.45]))
    J["left_elbow"], J["left_wrist"] = _bend(J["left_shoulder"], C + [v["fx"], v["fy"], v["fz"]], UPPER, FORE, np.array([-0.6, 0.0, -0.8]))
    for side, a in (("right", "a"), ("left", "b")):
        J[f"{side}_knee"], J[f"{side}_ankle"] = _bend(J[f"{side}_hip"], np.array([v[a + "x"], v[a + "y"], v[a + "z"] + 0.07]), THIGH, SHIN, face(v["hip"]) + [0.12 if side == "right" else -0.12, 0.25, 0])
        J[f"{side}_toe"] = J[f"{side}_ankle"] + face(v["hip"] * 0.8) * 0.17 + [0, 0, -0.05 - 0.6 * v[a + "z"]]
    k = np.array([v["kx"], v["ky"], v["kz"]])
    k /= np.linalg.norm(k)
    J["grip"], J["tip"] = J["right_wrist"] + k * 0.05, J["right_wrist"] + k * 0.36
    side = np.cross(k, out)
    J["edge"] = side / (np.linalg.norm(side) or 1.0)
    return J


def look(J: dict, net: str, hand: str, high: bool) -> tuple[dict, dict]:
    """(مكان كل مفصل في الصورة بالمتر، بُعده عن الكاميرا). y في الصورة لتحت."""
    pitch = np.radians(24 if high else 6)
    P, D = {}, {}
    for n, q in J.items():
        x, y, z = q
        if hand == "left":
            x = -x
        a, away = {"up": (x, y), "down": (-x, -y), "left": (-y, x), "right": (y, -x)}[net]
        P[n] = np.array([a, -(z * np.cos(pitch) + away * np.sin(pitch))])
        D[n] = away * np.cos(pitch) - z * np.sin(pitch)
    return P, D


NEAR, FAR, SHORTS, SKIN, WHITE, HOT, NIGHT, GREEN = (238, 187, 205), (196, 140, 165), (92, 40, 74), (176, 196, 226), (250, 250, 250), (63, 242, 221), (33, 3, 25), (128, 222, 74)        # BGR


def _limb(im: np.ndarray, a: np.ndarray, b: np.ndarray, ra: float, rb: float, col: tuple) -> None:
    """عضو أعرض من طرف وأنحف من الثاني."""
    d = b - a
    n = np.linalg.norm(d)
    S = 16
    pt = lambda q: tuple(int(round(v * S)) for v in q)
    if n > 1e-3:
        w = np.array([-d[1], d[0]]) / n
        cv2.fillConvexPoly(im, np.array([pt(a + w * ra), pt(b + w * rb), pt(b - w * rb), pt(a - w * ra)], np.int32), col, cv2.LINE_AA, 4)
    cv2.circle(im, pt(a), int(ra * S), col, -1, cv2.LINE_AA, 4)
    cv2.circle(im, pt(b), int(rb * S), col, -1, cv2.LINE_AA, 4)


def draw(im: np.ndarray, shot: str, d: float, net: str, hand: str, high: bool, foot: tuple[float, float], scale: float, marks: tuple = (), a: float = 1.0) -> dict:
    """يرسم الشكل على im. foot: مكان وقفته في الصورة، scale: بكسل لكل متر. marks: مفاصل نأشر عليها. يرجع أماكن المفاصل."""
    J = pose(shot, d)
    P, D = look(J, net, hand, high)
    O = np.array(foot, float)
    P = {n: O + q * scale for n, q in P.items() if n != "edge"}
    E, _ = look(dict(o=np.zeros(3), e=J["edge"]), net, hand, high)
    edge = (E["e"] - E["o"]) * scale
    s = scale
    sh = im.copy()
    cv2.ellipse(sh, tuple(int(v) for v in (P["left_ankle"] + P["right_ankle"]) / 2 + [0, 0.06 * s]), (int(0.42 * s), int((0.15 if high else 0.05) * s)), 0, 0, 360, NIGHT, -1, cv2.LINE_AA)
    cv2.addWeighted(sh, 0.35, im, 0.65, 0, im)
    parts = []
    mid = np.mean([D[n] for n in ("left_shoulder", "right_shoulder", "left_hip", "right_hip")])
    for side in ("left", "right"):
        tone = lambda *n: FAR if np.mean([D[f"{side}_{x}"] for x in n]) > mid + 0.03 else NEAR
        skin = lambda *n: tuple(int(v * 0.86) for v in SKIN) if tone(*n) == FAR else SKIN
        q = lambda n: P[f"{side}_{n}"]
        parts += [(np.mean([D[f"{side}_knee"], D[f"{side}_ankle"]]), [("l", q("knee"), q("ankle"), .062, .042, skin("knee", "ankle")), ("l", q("ankle"), q("toe"), .05, .038, WHITE)]),
                  (np.mean([D[f"{side}_hip"], D[f"{side}_knee"]]) - 0.01, [("l", q("hip"), q("hip") + (q("knee") - q("hip")) * 0.95, .092, .066, skin("hip", "knee")), ("l", q("hip"), q("hip") + (q("knee") - q("hip")) * 0.62, .105, .09, SHORTS)]),
                  (np.mean([D[f"{side}_shoulder"], D[f"{side}_elbow"]]) - 0.02, [("l", q("shoulder"), q("elbow"), .06, .044, skin("shoulder", "elbow")), ("l", q("shoulder"), q("shoulder") + (q("elbow") - q("shoulder")) * 0.55, .072, .062, tone("shoulder", "elbow"))]),
                  (np.mean([D[f"{side}_elbow"], D[f"{side}_wrist"]]) - 0.03, [("l", q("elbow"), q("wrist"), .044, .032, skin("elbow", "wrist")), ("c", q("wrist"), .042, skin("elbow", "wrist"))])]
    hull = np.array([P[n] for n in ("left_shoulder", "right_shoulder", "right_hip", "left_hip")])
    parts += [(mid, [("t", hull)]), (D["head"], [("l", P["neck"] + (P["head"] - P["neck"]) * 0.45, P["head"], .05, .05, SKIN), ("h", P["head"])]), (np.mean([D["grip"], D["tip"]]) + 0.01, [("r",)])]
    for _, L in sorted(parts, key=lambda x: -x[0]):
        for x in L:
            if x[0] == "l":
                _limb(im, x[1], x[2], x[3] * s, x[4] * s, x[5])
            elif x[0] == "c":
                cv2.circle(im, tuple(int(v) for v in x[1]), int(x[2] * s), x[3], -1, cv2.LINE_AA)
            elif x[0] == "t":
                m = np.zeros(im.shape[:2], np.uint8)
                cv2.fillConvexPoly(m, cv2.convexHull(x[1].astype(np.int32)), 255, cv2.LINE_AA)
                r = max(3, int(0.075 * s)) * 2 + 1
                m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r)))
                m = cv2.GaussianBlur(m, (3, 3), 0)[..., None] / 255.0
                im[:] = (im * (1 - m) + np.array(NEAR) * m).astype(np.uint8)
            elif x[0] == "h":
                c = tuple(int(v) for v in x[1])
                cv2.ellipse(im, c, (int(0.088 * s), int(0.115 * s)), 0, 0, 360, SKIN, -1, cv2.LINE_AA)
                back = net == "up"
                cv2.ellipse(im, (c[0], c[1] - int(0.02 * s)), (int(0.095 * s), int(0.108 * s)), 0, *((0, 360) if back else (180, 360)), WHITE, -1, cv2.LINE_AA)
            else:
                g, k = P["grip"], P["tip"] - P["grip"]
                _limb(im, P["right_wrist"], g + k * 0.35, .02 * s, .02 * s, NIGHT)
                u = k / (np.linalg.norm(k) or 1)
                w = max(abs(float(edge[0] * u[1] - edge[1] * u[0])), 0.35 * s) * 0.13
                c, ang, ln = g + k * 0.78, np.degrees(np.arctan2(k[1], k[0])), max(np.linalg.norm(k) * 0.5, 0.06 * s)
                cv2.ellipse(im, tuple(int(v) for v in c), (int(ln), int(w)), ang, 0, 360, HOT, -1, cv2.LINE_AA)
                cv2.ellipse(im, tuple(int(v) for v in c), (int(ln), int(w)), ang, 0, 360, NIGHT, max(2, int(0.014 * s)), cv2.LINE_AA)
    # الكرة: نازلة على المضرب، وبعدها رايحة للشبكة
    B = pose(shot, 0.0)
    hit = B["grip"] + (B["tip"] - B["grip"]) * 0.78
    if -0.6 < d < 0.45:
        b = hit + (np.array([0.0, -1.6 * d, -3.2 * d]) if d < 0 else np.array([-0.8 * d, 11 * d, -1.5 * d]))
        c = O + look(dict(b=b), net, hand, high)[0]["b"] * s
        cv2.circle(im, tuple(int(v) for v in c), max(3, int(0.045 * s)), NIGHT, -1, cv2.LINE_AA)
        cv2.circle(im, tuple(int(v) for v in c), max(2, int(0.036 * s)), HOT, -1, cv2.LINE_AA)
    for n in marks:
        c = tuple(int(v) for v in P[n])
        r = int(0.11 * s * (1.6 - 0.6 * a))
        cv2.circle(im, c, r, NIGHT, max(3, int(0.03 * s)), cv2.LINE_AA)
        cv2.circle(im, c, r, GREEN, max(2, int(0.02 * s)), cv2.LINE_AA)
    return P
