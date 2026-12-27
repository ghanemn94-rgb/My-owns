"""حركة المحترف من لقطات البث (نقطتين) إلى مفاصل بثلاثة أبعاد بالنسبة للكاميرا. MotionBERT، رخصة Apache-2.0."""

import json, sys, numpy as np, onnxruntime as ort
from pathlib import Path
from place import HOME


def h36(k):
    c = lambda *i: k[:, list(i)].mean(1)
    hip, th, ear = c(11, 12), c(5, 6), c(3, 4)
    n = k[:, 0]
    return np.stack(
        [
            hip,
            k[:, 12],
            k[:, 14],
            k[:, 16],
            k[:, 11],
            k[:, 13],
            k[:, 15],
            (hip + th) / 2,
            th,
            n,
            ear + (ear - th) * 0.55,
            k[:, 5],
            k[:, 7],
            k[:, 9],
            k[:, 6],
            k[:, 8],
            k[:, 10],
        ],
        1,
    )


so = ort.SessionOptions()
so.intra_op_num_threads = 3
net = ort.InferenceSession(str(HOME / "motionbert.onnx"), so)


def lift(k, c, N=243):
    """k: (لقطات، 17، 2). نافذة 243 لقطة، والنوافذ متداخلة."""
    q = h36(k)
    T = len(q)
    conf = h36(np.repeat(c[..., None], 2, -1))[..., :1]
    out = np.zeros((T, 17, 3))
    w = np.zeros(T)
    hop = 81
    for a in list(range(0, max(1, T - N + 1), hop)) + ([T - N] if T > N else []):
        i = np.clip(np.arange(a, a + N), 0, T - 1)
        x = q[i]
        lo, hi = x.min((0, 1)), x.max((0, 1))
        s = (hi - lo).max()
        m = (hi + lo) / 2
        x = np.concatenate([(x - m) / s * 2, conf[i]], -1).astype(np.float32)
        y = []
        for flip in (0, 1):
            z = x.copy()
            if flip:
                z[..., 0] *= -1
                z = z[:, [0, 4, 5, 6, 1, 2, 3, 7, 8, 9, 10, 14, 15, 16, 11, 12, 13]]
            r = net.run(None, {net.get_inputs()[0].name: z[None]})[0][0]
            if flip:
                r = r.copy()
                r[..., 0] *= -1
                r = r[:, [0, 4, 5, 6, 1, 2, 3, 7, 8, 9, 10, 14, 15, 16, 11, 12, 13]]
            y.append(r)
        y = (y[0] + y[1]) / 2
        y = (y - y[:, :1]) * s / 2
        W = np.hanning(N + 2)[1:-1] + 1e-3
        n = min(N, T - a)
        out[a : a + n] += (y * W[:, None, None])[:n]
        w[a : a + n] += W[:n]
    return out / w[:, None, None]  # بوحدة البكسل
