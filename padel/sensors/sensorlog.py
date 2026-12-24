"""ملفات CSV من SensorLog وما يشبهها.

أسماء الأعمدة تتغير بين النسخ وما لقيتها موثقة، فنتعرف عليها بالمعنى. لازم نتأكد من هذا على أول ملف حقيقي.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import datetime

import numpy as np

from .base import Reading

AXIS = {"acc": (r"user_?accel\w*?_?{a}\b", r"linear_?accel\w*?_?{a}\b", r"accel\w*?_?{a}\b", r"\bacc_?{a}\b"),
        "gyro": (r"rotation_?rate_?{a}\b", r"gyro\w*?_?{a}\b", r"rotation_?{a}\b")}
TIME = (r"motion_?timestamp", r"accel\w*timestamp", r"seconds_elapsed", r"timestamp", r"logging_?time", r"^time\b", r"^t\b")
HR = (r"heart_?rate(?!.*(time|stamp|date|source))", r"\bbpm\b", r"^hr\b")


def _pick(cols: list[str], pats: tuple[str, ...], **kw) -> int | None:
    for p in pats:
        for i, c in enumerate(cols):
            if re.search(p.format(**kw) if kw else p, re.sub(r"\(.*?\)|\[.*?\]", "", c).strip(), re.I):
                return i
    return None


def _seconds(v: list[str]) -> np.ndarray:
    try:
        t = np.array([float(x) if x else np.nan for x in v])
        step = np.nanmedian(np.abs(np.diff(t)))
        return t / (1e9 if step > 1e5 else 1e6 if step > 5e3 else 1e3 if step > 0.9 else 1)   # نانو، مايكرو، أو ملي ثانية
    except ValueError:
        out = []
        for x in v:
            try:
                out.append(datetime.fromisoformat(re.sub(r" ([+-]\d{2}):?(\d{2})$", r"\1:\2", x.strip())).timestamp())
            except ValueError:
                out.append(np.nan)
        return np.array(out)


class SensorLog:
    name = "SensorLog"

    def matches(self, head: str) -> bool:
        c = self._cols(head)
        return all(_pick(c, AXIS[k], a=a) is not None for k in AXIS for a in "xyz")

    @staticmethod
    def _cols(head: str) -> list[str]:
        d = max(",;\t", key=head.count)
        return [x.strip().strip('"') for x in head.split(d)]

    def read(self, raw: bytes) -> Reading:
        txt = raw.decode("utf-8-sig", errors="replace")
        head = txt.split("\n", 1)[0]
        rows = [r for r in csv.reader(io.StringIO(txt), delimiter=max(",;\t", key=head.count)) if r]
        cols, rows = [c.strip() for c in rows[0]], [r for r in rows[1:] if len(r) >= len(rows[0]) - 1]
        ti = _pick(cols, TIME)
        if ti is None:
            raise ValueError("الملف ما فيه عمود وقت.")
        if len(rows) < 500:
            raise ValueError("التسجيل قصير. نحتاج دقيقة على الأقل.")
        num = lambda i: np.array([_float(r[i]) if i < len(r) else np.nan for r in rows])
        t = _seconds([r[ti] for r in rows])
        A, G = (np.stack([num(_pick(cols, AXIS[k], a=a)) for a in "xyz"], 1) for k in ("acc", "gyro"))
        ok = np.isfinite(t) & np.isfinite(A).all(1) & np.isfinite(G).all(1)
        t, A, G = t[ok], A[ok], G[ok]
        if len(t) < 500:
            raise ValueError("ما لقينا قراءات حركة كافية في الملف. تأكد إن Device Motion مفعّل.")
        o = np.argsort(t, kind="stable")
        t, A, G = t[o], A[o], G[o]
        keep = np.r_[True, np.diff(t) > 1e-6]     # SensorLog يكرر القراءة إذا كانت سرعة التسجيل أعلى من الحساس
        t0 = t[keep][0]
        t, A, G = t[keep] - t0, A[keep], G[keep]
        if abs(np.median(np.linalg.norm(A, axis=1)) - 1) < 0.35:   # فيه جاذبية: نشيلها
            n = max(3, int(round(1.0 / np.median(np.diff(t)))))
            A = A - np.stack([np.convolve(np.pad(A[:, i], (n // 2, n - 1 - n // 2), "edge"), np.ones(n) / n, "valid") for i in range(3)], 1)
        hi = _pick(cols, HR)
        hrt, hr = np.zeros(0), np.zeros(0)
        if hi is not None:
            h = num(hi)[ok][o][keep]
            m = (h > 30) & (h < 230)
            hrt, hr = t[m], h[m]
        return Reading(t, A, G, hrt, hr, self.name)


def _float(x: str) -> float:
    try:
        return float(x)
    except ValueError:
        return np.nan
