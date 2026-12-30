"""وقفة القرار في الفيديو: صورتك كاملة قبل الضربة، ومكان الأربعة، والمقترح والبديل والأخطر.

الأزرق: كرة شفناها فعلًا. الأخضر والأصفر والأحمر: رسم توضيحي لوين تروح الكرة، مو مسار مقيس، وهذا مكتوب على الصورة.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from .. import knowledge as K
from ..court import L, W, Court
from ..ingest import frames
from . import words

BLUE, GREEN, HOT, RED = (92, 176, 255), (74, 222, 128), (221, 242, 63), (255, 84, 84)      # RGB
NIGHT, MATE, RIVAL = (25, 3, 33), (255, 255, 255), (190, 150, 240)
BEFORE, LEAD = 0.45, 0.9        # نوقف قبل الضربة بكذا ثانية، ونبدأ قبلها بكذا
SAY = {"ask": dict(ar="وش كان المفروض تلعب؟", en="What should you have played?"), "yours": dict(ar="أنت لعبت", en="You played"), "best": dict(ar="المقترح", en="Suggested"), "alt": dict(ar="بديل معقول", en="Reasonable option"), "risk": dict(ar="الأخطر", en="Riskier"),
       "drawn": dict(ar="رسم توضيحي مو مسار حقيقي", en="Illustration, not a real path"), "real": dict(ar="الأزرق: الكورة اللي شفناها", en="Blue: the ball we saw"), "who": dict(ar="الأماكن تقريبية من الفيديو", en="Positions are estimates from the video"), "cost": dict(ar="الثمن", en="The cost")}


def text(o: dict, part: str, lang: str) -> str:
    """نص الخيار من المرجع نفسه. فاضي إذا المشرف أخفى الموقف."""
    x = next((q for s in [*K.scenarios("smash"), *K.scenarios("bandeja"), *K.scenarios("volley")] for q in s["options"] if q["id"] == o["id"]), None)
    return x[part][lang] if x else ""


def stops(s: dict, lang: str) -> list[dict]:
    """وقفات القرار بالترتيب. فاضية إذا ما عرفنا المكان."""
    c = s.get("choice") or {}
    if c.get("v", "unknown") == "unknown":
        return []
    name, V = words.SHOT[s["kind"]][lang], words.VERDICT[c["v"]][lang]
    mine = f"{SAY['yours'][lang]} {name}"
    where = words.situation(c, lang)
    out = [dict(show="who", head=SAY["ask"][lang], body=where, say=f"{SAY['ask'][lang]} {where}", col=HOT),
           dict(show="yours", head=mine, body=V, say=f"{mine}. {V}.", col=BLUE)]
    for k, col in (("best", GREEN), ("alt", HOT), ("risk", RED)):
        if c[k]:
            n, why = words.PLAY[c[k]["key"]][lang], text(c[k], "trade_off" if k == "risk" else "why", lang)
            after = words.AFTER[c[k]["kind"]][lang] if k == "best" else ""
            out.append(dict(show=k, head=f"{SAY[k][lang]}: {n}", body=f"{why} {after}".strip(), say=f"{SAY[k][lang]}{'،' if lang == 'ar' else ','} {n}. {words.CHANGES['reach' if c.get('reach') else c['zone']][lang] if k == 'alt' else f'{why} {after}'.strip()}", col=col))      # مع البديل نقول متى يصير هو الأفضل
    return [dict(x, key=None, t=s["t"] - BEFORE, hold=3.2) for x in out]


class Board:
    """الصورة كاملة، وعليها الملعب بالمتر."""

    def __init__(self, video: Path, A: dict, s: dict, out: tuple[int, int], a: float, tall: float):
        self.s, self.c, self.flip, self.size, self.tall = s, s["choice"], A["net"] == "down", out, tall
        self.court = Court.from_dict(s["place"]["court"])
        w, h = A["size"]
        self.k = min(out[0] / w, out[1] / h)
        self.org = np.array([(out[0] - w * self.k) / 2, (out[1] - h * self.k) / 2])
        self.a, self.t = max(a, s["t"] - BEFORE - LEAD), max(a, s["t"] - BEFORE)
        M = np.array([[self.k, 0, self.org[0]], [0, self.k, self.org[1]]])
        self.im = [(t, cv2.imencode(".jpg", cv2.warpAffine(im, M, out, flags=cv2.INTER_AREA if self.k < 1 else cv2.INTER_CUBIC, borderValue=NIGHT[::-1]), [cv2.IMWRITE_JPEG_QUALITY, 94])[1]) for t, im in frames(video, 60, self.a, self.t + 0.05)]
        if not self.im:
            raise LookupError("ما قدرنا نقرأ لقطة القرار")

    def frame(self, t: float) -> np.ndarray:
        return cv2.imdecode(min(self.im, key=lambda q: abs(q[0] - t))[1], cv2.IMREAD_COLOR)

    def px(self, m) -> np.ndarray:
        """متر ← نقطة على الصورة. الأمتار دايم وأنت في النص القريب."""
        m = np.atleast_2d(np.asarray(m, float))
        return self.court.to_px(np.array([W, L]) - m if self.flip else m) * self.k + self.org

    def _poly(self, im: np.ndarray, m: np.ndarray, col: tuple, a: float, line: int) -> np.ndarray:
        q = self.px(m).round().astype(np.int32)
        top = cv2.fillPoly(im.copy(), [q], col[::-1], cv2.LINE_AA)
        im = cv2.addWeighted(top, a, im, 1 - a, 0)
        return cv2.polylines(im, [q], True, col[::-1], line, cv2.LINE_AA)

    def ring(self, im: np.ndarray, m, col: tuple, r: float = 0.5) -> np.ndarray:
        th = np.linspace(0, 2 * np.pi, 40, endpoint=False)
        return self._poly(im, np.asarray(m, float) + r * np.c_[np.cos(th), np.sin(th)], col, 0.35, max(2, self.size[1] // 240))

    def way(self, im: np.ndarray, o: dict, col: tuple, a: float) -> np.ndarray:
        """قوس متقطع للهدف، أو سهم لورا إذا المقترح تخليها للزجاج. a: كم انرسم منه."""
        me = np.array(self.s["place"]["now"] or self.c["me"], float)
        foot, wide = self.px(me)[0], max(3, self.size[1] // 170)
        if o["aim"]:
            x, y = o["aim"]
            im = self._poly(im, np.array([[x - 1.2, y - 1.1], [x + 1.2, y - 1.1], [x + 1.2, y + 1.1], [x - 1.2, y + 1.1]]), col, 0.4, wide - 1)
            up = self.tall * self.k          # طولك بالبكسل
            p, q = foot - [0, 1.2 * up], self.px(o["aim"])[0]
            mid = (p + q) / 2 - [0, (0.9 if o["kind"] == "bandeja" else 0.15) * up]
            u = np.linspace(0, 1, 60)[:, None]
            P = (1 - u) ** 2 * p + 2 * u * (1 - u) * mid + u ** 2 * q
        else:
            u = np.linspace(0, 1, 40)[:, None]
            P = self.px(me + u * (np.array([me[0], 18.4]) - me))
        n = max(2, int(len(P) * a))
        for i in range(0, n - 1, 4):
            b = P[i:min(i + 3, n)].round().astype(np.int32)
            cv2.polylines(im, [b], False, NIGHT[::-1], wide + 4, cv2.LINE_AA)
            cv2.polylines(im, [b], False, col[::-1], wide, cv2.LINE_AA)
        e, d = P[n - 1], P[n - 1] - P[max(0, n - 5)]
        d = d / (np.linalg.norm(d) + 1e-6)
        v, s = np.array([-d[1], d[0]]), wide * 3.2
        return cv2.fillPoly(im, [np.array([e + d * s, e - d * s * 0.5 + v * s * 0.8, e - d * s * 0.5 - v * s * 0.8]).round().astype(np.int32)], col[::-1], cv2.LINE_AA)

    def draw(self, x: dict, a: float) -> np.ndarray:
        """لقطة القرار ومعها اللي نشرحه الحين."""
        im, c = self.frame(self.t), self.c
        for m, col in [(self.s["place"]["now"] or c["me"], HOT), *([(c["mate"], MATE)] if c["mate"] else []), *[(r, RIVAL) for r in c["rivals"]]]:
            im = self.ring(im, m, col)
        if x["show"] == "yours":
            r = max(3, self.size[1] // 190)
            P = [np.array(q[1:3]) * self.k + self.org for q in (self.s.get("ball") or {}).get("path") or []]
            for p, q in zip(P, P[1:]):
                cv2.line(im, tuple(p.round().astype(int).tolist()), tuple(q.round().astype(int).tolist()), BLUE[::-1], max(2, r // 2), cv2.LINE_AA)
            for p in P:
                cv2.circle(im, tuple(p.round().astype(int).tolist()), r, BLUE[::-1], -1, cv2.LINE_AA)
        elif x["show"] in ("best", "alt", "risk"):
            im = self.way(im, c[x["show"]], x["col"], a)
        return im

    def note(self, x: dict, lang: str) -> str:
        """وش المرسوم: مقيس ولا توضيحي."""
        return SAY["who" if x["show"] == "who" or x["show"] == "yours" and not (self.s.get("ball") or {}).get("path") else "real" if x["show"] == "yours" else "drawn"][lang]


