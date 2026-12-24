"""الصور اللي يشوفها المحلل: شريط لكل ضربة من ضرباتك، ولقطات للملعب كامل."""

from __future__ import annotations

import base64
from pathlib import Path

import cv2
import numpy as np

from ..ingest import frames
from ..tracks import Tracks

STRIP_T = (-0.55, -0.25, 0.0, 0.2, 0.5)
CROP = (232, 308)
WIDE = (640, 360)


def _label(im: np.ndarray, text: str, org=(8, 26), scale=0.8) -> None:
    cv2.putText(im, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(im, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), 2, cv2.LINE_AA)


def _box(tr: Tracks, p: int, t: float, size: tuple[int, int]) -> tuple[int, int, int, int] | None:
    """مربع ثابت الحجم حولك، فيه مساحة للمضرب والكرة."""
    m = np.abs(tr.t - t) < 0.7
    k = tr.kps[m, p]
    ok = np.where(k[..., 2:] > 0.3, k[..., :2], np.nan)
    if not m.any() or np.isnan(ok).all():
        return None
    h = float(np.nanmedian(tr.height_px[m, p])) * 1.9
    w = h * CROP[0] / CROP[1]
    cx, cy = np.nanmedian(ok[..., 0]), np.nanmedian(ok[..., 1]) - 0.08 * h
    x0 = int(np.clip(cx - w / 2, 0, max(0, size[0] - w)))
    y0 = int(np.clip(cy - h / 2, 0, max(0, size[1] - h)))
    return x0, y0, int(min(size[0], x0 + w)), int(min(size[1], y0 + h))


def _marker(im: np.ndarray, tr: Tracks, p: int, t: float) -> None:
    i = int(np.argmin(np.abs(tr.t - t)))
    k = tr.kps[i, p]
    ok = k[:, 2] > 0.3
    if abs(tr.t[i] - t) > 0.4 or not ok.any():
        return
    x, y = k[ok, 0].mean(), k[ok, 1].min()
    c = np.array([[x, y - 12], [x - 20, y - 48], [x + 20, y - 48]], np.int32)
    cv2.fillConvexPoly(im, c, (0, 230, 255), cv2.LINE_AA)
    cv2.polylines(im, [c], True, (0, 0, 0), 3, cv2.LINE_AA)


def rally_images(video: Path, rally: dict, tr: Tracks, size: tuple[int, int]) -> tuple[list[tuple[str, np.ndarray]], list[str]]:
    """[(وصف، صورة)] ومعرّفات ضرباتك بترتيب أرقامها على الأشرطة."""
    me = rally["me"]
    mine = [s for s in rally["shots"] if s["player"] == me]
    end = rally["shots"][-1]["t"]
    # لقطات الملعب: البداية، ضرباتك الأخيرة، ونهاية النقطة
    wide_t = [rally["shots"][0]["t"]] + [s["t"] for s in mine][-2:] + [end + d for d in (0.0, 0.4, 0.8, 1.3)]
    wide_t = sorted(set(round(t, 2) for t in wide_t))[-6:]
    want = sorted({round(s["t"] + d, 3) for s in mine for d in STRIP_T} | set(wide_t))
    got: dict[float, np.ndarray] = {}
    j = 0
    for t, im in frames(video, 30, max(0, want[0] - 0.05), want[-1] + 0.1):
        while j < len(want) and t >= want[j] - 0.017:
            got[want[j]] = im
            j += 1
    out, ids = [], []
    for n, s in enumerate(mine, 1):
        b = _box(tr, me, s["t"], size)
        ts = [round(s["t"] + d, 3) for d in STRIP_T]
        if b is None or not all(t in got for t in ts):
            continue
        ids.append(s["id"])
        cells = [cv2.resize(got[t][b[1]:b[3], b[0]:b[2]], CROP, interpolation=cv2.INTER_AREA) for t in ts]
        strip = np.concatenate(cells, 1)
        _label(strip, f"#{len(ids)}")
        out.append((f"ضربتك #{len(ids)}: قبل، قبل، التماس، بعد، بعد", strip))
    cells = []
    for t in wide_t:
        if t in got:
            w = got[t].copy()
            _marker(w, tr, me, t)
            w = cv2.resize(w, WIDE, interpolation=cv2.INTER_AREA)
            _label(w, "END" if t > end + 0.05 else f"{t - rally['shots'][0]['t']:+.1f}s", scale=0.7)
            cells.append(w)
    if cells:
        while len(cells) % 3:
            cells.append(np.zeros_like(cells[0]))
        grid = np.concatenate([np.concatenate(cells[i:i + 3], 1) for i in range(0, len(cells), 3)], 0)
        out.append(("الملعب كامل بالترتيب الزمني. أنت تحت المثلث الأصفر. END يعني بعد آخر ضربة", grid))
    return out, ids


def to_block(im: np.ndarray) -> dict:
    ok, b = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 82])
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(b.tobytes()).decode()}}
