"""يبني moves.json: حركات محترفين حقيقية يعرضها الكوتش تحت "المفروض". شغله: python -m padel.benchmark.moves <مجلد labels>

الضربات: ضربة وحدة لكل نوع، من أقرب الضربات لمتوسط المحترفين القريبين من الكاميرا، واخترناها بالعين.
الملعب: لقطات تحرك الاثنين سوا. الجسم والكرة من الداتا، واتجاه المضرب نقدّره من الساعد ومكان الكرة وقت الضربة.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

from ..tracks import I, Tracks, fill_gaps
from . import pt100

OUT = Path(__file__).with_name("moves.json")
A, B, HIT = 36, 24, 36              # لقطات قبل الضربة وبعدها على 30 بالثانية، ورقم لقطة الضربة
JOINTS = ("nose", "left_ear", "right_ear", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist",
          "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle")
F, M = pt100.MATCHES
PICK = dict(forehand=(F, 6317), backhand=(M, 9778), overhead=(M, 3561), forehand_volley=(M, 4931), backhand_volley=(M, 10835), serve=(F, 8712), lob=(F, 3942), glass=(F, 1022))


def swing(m: dict, f: int) -> dict:
    """المفاصل والكرة بالنسبة لوسط اللاعب وقت الضربة، بالألف من طوله."""
    tr: Tracks = m["tracks"]
    s = min(m["shots"], key=lambda s: abs((s[1] + s[2]) / 2 - f))
    r = next(R for _, _, R in pt100.rallies(m) if s in R)
    p = next(p for q, (p, g, _) in zip(r, pt100.hitters(m, r)) if g == f)
    w = slice(f - A, f + B + 1)
    K = gaussian_filter1d(tr.kps[w, p][:, [I[j] for j in JOINTS], :2], 1.2, axis=0)
    h, ref = float(np.nanmedian(tr.height_px[f - 15:f + 15, p])), tr.kps[f, p, [I["left_hip"], I["right_hip"]], :2].mean(0)
    ball = fill_gaps(m["ball"][w], 8)
    return dict(kps=np.rint((K - ref) / h * 1000).astype(int).reshape(len(K), -1).tolist(),
                ball=[None if np.isnan(b).any() else np.rint((b - ref) / h * 1000).astype(int).tolist() for b in ball])


def pairs(m: dict, n: int = 105) -> list[tuple[int, np.ndarray]]:
    """كل مقاطع الفريق القريب (3.5 ثانية) والاثنين باينين: (أول لقطة، (n، 2، [عرض، بعد عن الشبكة]))."""
    tr, out = m["tracks"], []
    for a, b, _ in pt100.rallies(m):
        for f in range(a, b - n, 10):
            q = tr.xy[f:f + n]
            ps = [p for p in range(4) if np.isfinite(q[:, p, 0]).mean() > 0.95 and np.nanmin(q[:, p, 1]) > 10]
            if len(ps) == 2:
                w = gaussian_filter1d(fill_gaps(q[:, sorted(ps, key=lambda p: np.nanmean(q[:, p, 0]))], 6), 5, axis=0)
                if np.isfinite(w).all():
                    out.append((f, np.stack([w[..., 0], w[..., 1] - 10], -1)))
    return out


def court(ms: list[dict]) -> dict:
    W = [w for m in ms for _, w in pairs(m)]
    gap = lambda w: np.linalg.norm(w[:, 0] - w[:, 1], axis=1)
    go = lambda w: np.abs(np.diff(w[..., 1], axis=0) - np.diff(w[..., 1], axis=0).mean(1, keepdims=True)).mean() * 200 + gap(w).std() + abs(gap(w).mean() - 4.4)
    up = [w for w in W if w[0, :, 1].min() > 6.3 and w[-1, :, 1].max() < 4.2]
    side = [w for w in W if np.abs(np.diff(w[[0, -1], :, 0], axis=0)).min() > 1.6 and np.ptp(w[..., 1], axis=0).max() < 1.8]
    back = [w for w in W if w[..., 1].min() > 6.6 and np.ptp(w[..., 1], axis=0).max() < 1.6]
    print({k: len(v) for k, v in dict(up=up, side=side, back=back).items()})
    return {k: np.rint(min(L, key=go)[::3] * 100).astype(int).reshape(-1, 4).tolist() for k, L in dict(advance=up, together=side, hold=back).items()}


def main(root: Path) -> None:
    ms = {n: pt100.load(root, n) for n in pt100.MATCHES}
    save(ms)


def save(ms: dict[str, dict]) -> None:
    out = dict(source="PadelTracker100, doi:10.5281/zenodo.17020011, CC BY 4.0", fps=30, hit=HIT, joints=JOINTS,
               swings={k: swing(ms[n], f) for k, (n, f) in PICK.items()}, court=court(list(ms.values())), court_fps=10)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
