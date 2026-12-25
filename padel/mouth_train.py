"""يدرب بصمات الحروف في mouth.json. شغله: python -m padel.mouth_train <مجلد فيه 000.wav و000.json (text)>

ما نحتاج صوت معلّم: نبدأ من توزيع تقريبي (حركة = عالي، سين = صفير، باء = سكتة) وكل دورة تحسن التوزيع والبصمات سوا.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from . import mouth

ROUGH = {"_": (-11, 0), "v": (-1, -1), "ا": (0, -1), "و": (-1.5, -1.5), "ي": (-1.5, 0), **{c: (-3, 3) for c in "سشزصث"}, **{c: (-8, 0) for c in "بتدطقكءج"},
         **{c: (-3, -1) for c in "ملنرعغ"}, **{c: (-5, 1.2) for c in "فحخهذظضة"}}      # (الطاقة، الصفير) تقريبًا


def fit(data: list[tuple[list, np.ndarray]], rounds: int = 14) -> tuple[dict, dict]:
    G = np.concatenate([X for _, X in data]).var(0)
    seg = []
    for U, X in data:
        z = np.stack([X[:, 0] / np.sqrt(26) - np.percentile(X[:, 0] / np.sqrt(26), 95), -X[:, 1] / 4], 1)
        L = np.concatenate([np.repeat(-((z[:, :1] - ROUGH[u][0]) ** 2 / 8 + (z[:, 1:] - ROUGH[u][1]) ** 2 / 2), mouth.STATES, 1) for u, _, _ in U], 1)
        seg.append(mouth.viterbi(L, U))
    for r in range(rounds):
        B: dict[tuple[str, int], list] = {}
        for (U, X), S in zip(data, seg):
            for (u, _, _), (a, b) in zip(U, S):
                if b > a:
                    for k, q in enumerate(np.array_split(X[a:b], mouth.STATES)):
                        B.setdefault((u, k), []).append(q)
        ks = sorted({u for U, _ in data for u, _, _ in U})
        mu, var = {}, {}
        for u in ks:
            Q = [np.concatenate(B[u, k]) if (u, k) in B else np.zeros((0, 39)) for k in range(mouth.STATES)]
            every = np.concatenate(Q) if sum(map(len, Q)) else np.concatenate([X for _, X in data])
            mu[u] = np.stack([(q.sum(0) + 5 * every.mean(0)) / (len(q) + 5) for q in Q])
            var[u] = np.stack([np.maximum(((((q - m) ** 2).sum(0)) + 20 * G) / (len(q) + 20), 0.02 * G) for q, m in zip(Q, mu[u])])
        new = [mouth.viterbi(mouth.score(X, U, mu, var), U) for U, X in data]
        moved = np.mean([abs(p[0] - q[0]) for A, C in zip(seg, new) for p, q in zip(A, C)])
        seg = new
        print(f"{r + 1}: تحركت الحدود {moved * 10:.1f} ملي", flush=True)
    return mu, var


def main(root: Path) -> None:
    import soundfile as sf

    data = []
    for f in sorted(root.glob("*.json")):
        x, sr = sf.read(f.with_suffix(".wav"))
        U, X = mouth.units(json.loads(f.read_text())["text"]), mouth.features(x, sr)
        if len(X) > mouth.STATES * len(U) * 0.8:
            data.append((U, X))
    mu, var = fit(data)
    r = lambda d: {k: np.round(v, 3).tolist() for k, v in d.items()}
    mouth.MODEL.write_text(json.dumps(dict(mu=r(mu), var=r(var)), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(len(data), "جملة", mouth.MODEL.stat().st_size)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
