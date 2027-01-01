"""جزء من فيديو طويل بدون ما ينرفع كامل.

فهرس MP4 وMOV (moov) يقول مكان كل لقطة وصوتها في الملف. الجوال يرسل الفهرس أول، وحنا نرد عليه بالبايتات اللي فيها الدقايق
المطلوبة بس. نحطها في مكانها نفسه داخل ملف أغلبه فاضي (ما ياخذ مساحة)، وffmpeg يقص منه عادي.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

import numpy as np

BEFORE, AFTER = 1.0, 2.0        # ثواني زيادة حول الجزء
START = 2.0                     # أول ثواني الملف لازم توصل: منها نعرف نوع الفيديو


class NoIndex(ValueError):
    """ما قدرنا نقرا الفهرس، فنرفع الملف كامل."""


@dataclass
class Track:
    kind: str
    t: np.ndarray               # وقت كل عينة بالثواني
    pos: np.ndarray
    size: np.ndarray
    key: np.ndarray             # أرقام اللقطات اللي يبدأ منها الفك
    seconds: float


def boxes(b: bytes, a: int = 0, end: int | None = None):
    end = len(b) if end is None else end
    while a + 8 <= end:
        n, k = struct.unpack(">I4s", b[a:a + 8])
        h = 8
        if n == 1:
            if a + 16 > end:
                raise NoIndex("فهرس ناقص")
            n, h = struct.unpack(">Q", b[a + 8:a + 16])[0], 16
        elif n == 0:
            n = end - a
        if n < h or a + n > end:
            raise NoIndex("فهرس ناقص")
        yield k.decode("latin1"), a + h, a + n
        a += n


def _find(b: bytes, a: int, end: int, *path: str) -> tuple[int, int] | None:
    for k in path:
        hit = next(((x, y) for n, x, y in boxes(b, a, end) if n == k), None)
        if hit is None:
            return None
        a, end = hit
    return a, end


def _table(b: bytes, at: tuple[int, int] | None, cols: int, kind: str = ">u4") -> np.ndarray:
    if at is None:
        return np.zeros((0, cols), np.int64)
    n = struct.unpack(">I", b[at[0] + 4:at[0] + 8])[0]
    w = np.dtype(kind).itemsize
    if at[0] + 8 + n * cols * w > at[1]:
        raise NoIndex("جدول ناقص")
    return np.frombuffer(b, kind, n * cols, at[0] + 8).reshape(n, cols).astype(np.int64)


def _track(b: bytes, a: int, end: int) -> Track | None:
    h, m, st = (_find(b, a, end, "mdia", *p) for p in (("hdlr",), ("mdhd",), ("minf", "stbl")))
    if not (h and m and st):
        return None
    kind = b[h[0] + 8:h[0] + 12].decode("latin1")
    if kind not in ("vide", "soun"):
        return None
    scale = struct.unpack(">I", b[m[0] + (20 if b[m[0]] else 12):][:4])[0]
    box = lambda n: _find(b, *st, n)
    stts, stsc, z = _table(b, box("stts"), 2), _table(b, box("stsc"), 3), box("stsz")
    chunk = _table(b, box("stco"), 1)[:, 0] if box("stco") else _table(b, box("co64"), 1, ">u8")[:, 0]
    if not (scale and z and len(stts) and len(stsc) and len(chunk)):
        return None
    one, n = struct.unpack(">II", b[z[0] + 4:z[0] + 12])
    if n > 50_000_000 or stts[:, 0].sum() != n:
        raise NoIndex("جدول غير متوقع")
    size = np.full(n, one, np.int64) if one else np.frombuffer(b, ">u4", n, z[0] + 12).astype(np.int64)
    dt = np.repeat(stts[:, 1], stts[:, 0])
    per = np.repeat(stsc[:, 1], np.diff(np.r_[stsc[:, 0], len(chunk) + 1]))      # كم عينة في كل قطعة
    if len(per) != len(chunk) or per.sum() != n:
        raise NoIndex("جدول غير متوقع")
    first = np.cumsum(per) - per
    run = np.cumsum(size) - size
    pos = np.repeat(chunk - run[first], per) + run
    key = _table(b, box("stss"), 1)[:, 0] - 1 if box("stss") else np.arange(n)
    return Track(kind, (np.cumsum(dt) - dt) / scale, pos, size, key, float(dt.sum() / scale))


def tracks(moov: bytes) -> list[Track]:
    """moov: الصندوق كامل مع رأسه."""
    try:
        at = _find(moov, 0, len(moov), "moov")
        out = [q for k, a, e in boxes(moov, *at) if k == "trak" and (q := _track(moov, a, e))] if at else []
    except (struct.error, ValueError, IndexError) as e:
        raise NoIndex(str(e)) from e
    if not any(q.kind == "vide" for q in out):
        raise NoIndex("ما فيه فيديو")
    return out


def seconds(T: list[Track]) -> float:
    return next(q.seconds for q in T if q.kind == "vide")


def need(T: list[Track], a: float, b: float, size: int) -> list[list[int]]:
    """[[من، إلى)] البايتات اللي فيها الثواني من a إلى b، ومعها أول الملف."""
    v = next(q for q in T if q.kind == "vide")
    i = int(np.searchsorted(v.t, max(0.0, a - BEFORE), "right")) - 1
    k = v.key[v.key <= max(i, 0)]
    a = float(v.t[k[-1] if len(k) else 0])
    out = []
    for x, y in ((0.0, START), (a, b + AFTER)):
        lo, hi = [], []
        for q in T:
            m = (q.t >= x - (0.5 if x else 0)) & (q.t <= y)
            if m.any():
                lo.append(int(q.pos[m].min()))
                hi.append(int((q.pos[m] + q.size[m]).max()))
        out.append([min(lo), max(hi)])
    if out[1][0] <= out[0][1]:
        out = [[min(out[0][0], out[1][0]), max(out[0][1], out[1][1])]]
    if out[-1][1] > size or out[0][0] < 0:
        raise NoIndex("الفهرس ما يطابق الملف")
    return out


def frame(size: int, at: int, n: int) -> list[tuple[int, bytes]]:
    """[(مكان، بايتات)] رؤوس صناديق تخلي الملف ينقرا: نوعه، والفهرس (طوله n) في مكانه، والباقي بيانات."""
    def data(a: int, b: int) -> bytes:
        return struct.pack(">I4s", b - a, b"mdat") if b - a < 1 << 32 else struct.pack(">I4sQ", 1, b"mdat", b - a)
    if at < 16:
        raise NoIndex("ملف غير متوقع")
    k = 16 if at >= 24 else at
    out = [(0, struct.pack(">I4s4sI", k, b"ftyp", b"qt  ", 0))] + ([(k, data(k, at))] if at > k else [])
    return out + ([(at + n, data(at + n, size))] if size - at - n >= 8 else [])
