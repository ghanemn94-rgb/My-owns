"""مسار الكرة ثلاثي الأبعاد لنقطة كاملة: كل ضربة تبدأ رمية، تنط على الأرض والزجاج، وتوصل للضربة اللي بعدها."""

import numpy as np, json, sys, time
from scipy.optimize import least_squares
from clock import clock, even

LEFT = dict(F=[(0, 3404, 3), (3416, 9050, 1), (9103, 16647, 3), (16663, 18210, 2), (18215, 99999, 0)], M=[])


def lefty(M, a):
    return next((p for x, y, p in LEFT[M] if x <= a <= y), None)


SUB = 4
DT = 1 / 30 / SUB
KD = 0.020
BR = 0.033


def proj(c, X):
    q = X @ c["R"].T + c["t"]
    q = q @ c["K"].T
    return q[..., :2] / q[..., 2:]


def ray(c, uv):
    d = np.linalg.inv(c["K"]) @ np.array([uv[0], uv[1], 1.0])
    d = c["R"].T @ d
    return c["c"], d / np.linalg.norm(d)


def onray(c, uv, Y):
    o, d = ray(c, uv)
    return o + d * (Y - o[1]) / d[1]


def at(B, t):
    i = int(np.floor(t))
    if i < 0 or i + 1 >= len(B):
        return np.full(2, np.nan)
    return B[i] + (B[i + 1] - B[i]) * (t - i)


LO = np.array([-1.6, -45, -45, -32, 0.62, 0.58, 0.5, -1.6, -0.035, -40, -40])
HI = np.array([1.6, 45, 45, 32, 0.86, 0.96, 0.92, 1.6, 0.035, 40, 40])
SG = np.array([0.5, 7, 9, 7, 0.10, 0.12, 0.12, 1.2, 0.02, 8, 8])


def segment(c, B, t0, t1, Y0, Y1, s0, rng, last=False, C0=None, C1=None, seedq=None, kc=12, te=None):
    """يحل رمية وحدة بين ضربتين. q: عمق، سرعة ٣، نطة الأرض، احتكاك، زجاج، فرق لحظة، دوران، إزاحة ٢."""
    te = (t1 if te is None else te) - t0
    n = int(np.ceil(max(t1 - t0, te))) + 3
    T = np.arange(int(np.floor(t1 - t0)) + 1)
    ob = np.array([at(B, t0 + t) for t in T])
    ok = np.isfinite(ob).all(1)
    uv0 = at(B, t0)
    if not np.isfinite(uv0).all():
        g = [k for k in range(-3, 4) if np.isfinite(at(B, t0 + k)).all()]
        if not g:
            return None
        uv0 = at(B, t0 + min(g, key=abs))
    if ok.sum() < 4:
        return None
    W = ok.astype(float)
    W[0] *= 0.3
    W[-1] *= 0.4
    W /= W.sum()
    ob = np.nan_to_num(ob)
    Ki = np.linalg.inv(c["K"])

    def start(q):
        d = (np.c_[uv0[0] + q[:, 9], uv0[1] + q[:, 10], np.ones(len(q))] @ Ki.T) @ c["R"]
        return c["c"] + d * ((Y0 + q[:, :1] - c["c"][1]) / d[:, 1:2])

    def cost(q, full=False):
        P = start(q)
        X, V, nb, net = fly1(P, q[:, 1:4], n, q[:, 4], q[:, 5], q[:, 6], q[:, 8])
        u = np.maximum(T[:, None] - q[:, 7][None], 0)
        k = np.minimum(u.astype(int), n - 1)
        fr = (u - k)[..., None]
        I = np.arange(len(q))[None]
        Z = X[k, I] * (1 - fr) + X[k + 1, I] * fr
        e = np.linalg.norm(proj(c, Z) - ob[:, None], axis=-1)
        J = (np.log1p((e / 6) ** 2) * W[:, None]).sum(0) * 3
        ue = np.maximum(te - q[:, 7], 0.01)
        ke = np.minimum(ue.astype(int), n - 1)
        fe = (ue - ke)[:, None]
        end = X[ke, I[0]] * (1 - fe) + X[ke + 1, I[0]] * fe
        v = np.linalg.norm(q[:, 1:4], axis=1)
        if not last:
            J += np.maximum(np.abs(end[:, 1] - Y1) - 0.7, 0) ** 2 * 1.5 + np.maximum(end[:, 2] - 3.2, 0) * 2
        if C0 is not None:
            J += ((P - C0) ** 2).sum(1) * kc
        if C1 is not None:
            J += ((end - C1) ** 2).sum(1) * kc
        J += (
            net * 6
            + np.maximum(nb - (1 if not last else 3), 0) * 2
            + np.maximum(v - 44, 0) * 0.2
            + (q[:, 0] - s0 * 0.35) ** 2 * 0.5
            + ((q[:, 4] - 0.74) / 0.08) ** 2 * 0.03
            + ((q[:, 5] - 0.8) / 0.1) ** 2 * 0.03
            + ((q[:, 6] - 0.72) / 0.1) ** 2 * 0.03
            + (q[:, 7] / 1.0) ** 2 * 0.05
            + (q[:, 8] / 0.015) ** 2 * 0.04
            + (q[:, 9] ** 2 + q[:, 10] ** 2) / 64 * 0.05 * (12 / kc)
            + np.maximum(P[:, 2] - 3.1, 0) * 3
            + np.maximum(0.08 - P[:, 2], 0) * 5
        )
        return (J, X, V, nb, e, P, end) if full else J

    if seedq is None:
        m = 30000
        sp = rng.uniform(2, 42, m)
        th = np.arctan2(s0, 0) + rng.normal(0, 0.6, m)
        el = rng.uniform(-0.8, 1.25, m)
        q = np.c_[
            s0 * 0.35 + rng.normal(0, 0.35, m),
            sp * np.cos(el) * np.cos(th),
            sp * np.cos(el) * np.sin(th),
            sp * np.sin(el),
            np.full(m, 0.74),
            np.full(m, 0.8),
            np.full(m, 0.72),
            rng.normal(0, 0.4, m),
            rng.normal(0, 0.008, m),
            rng.normal(0, 3, (m, 2)),
        ]
    else:
        q = np.repeat(seedq[None], 3000, 0) + rng.normal(size=(3000, 11)) * SG * 0.4 * rng.uniform(0, 1, (3000, 1))
        q[0] = seedq
    q = np.clip(q, LO, HI)
    J = cost(q)
    K = 80
    for sg in (0.5, 0.35, 0.22, 0.14, 0.08, 0.05, 0.03, 0.015) if seedq is None else (0.2, 0.1, 0.05, 0.025, 0.012):
        b = q[np.argsort(J)[:K]]
        q = np.repeat(b, 45, 0)
        q = q + rng.normal(size=q.shape) * SG * sg * rng.choice([0, 1], q.shape, p=[0.35, 0.65])
        q[::45] = b
        q = np.clip(q, LO, HI)
        J = cost(q)
        K = max(K * 2 // 3, 15)
    b = q[[J.argmin()]]
    J, X, V, nb, e, P, end = cost(b, True)
    d = b[0, 7]
    k = int(max(te - d, 0))
    vin = V[min(k, n), 0]
    return dict(
        q=b[0], J=float(J[0]), P=P[0], v=b[0, 1:4], end=end[0], vin=vin, X=X[:, 0], V=V[:, 0], nb=int(nb[0]), err=float(np.median(e[ok, 0])), t0=t0, t1=t1, tc=t0 + d
    )


def fly1(p, v, n, e, mu, ew, cl):
    p, v = p.copy(), v.copy()
    m = len(p)
    X = np.empty((n + 1, m, 3))
    V = np.empty_like(X)
    X[0], V[0] = p, v
    nb = np.zeros(m)
    net = np.zeros(m)
    mw = 0.86
    cl = cl.copy()
    for i in range(1, n + 1):
        for _ in range(SUB):
            s = np.sqrt((v * v).sum(1))
            a = -KD * s[:, None] * v
            a[:, 2] -= 9.81
            h = np.sqrt(v[:, 0] ** 2 + v[:, 1] ** 2) + 1e-6
            L = cl * s
            a[:, 0] -= L * v[:, 2] * v[:, 0] / h
            a[:, 1] -= L * v[:, 2] * v[:, 1] / h
            a[:, 2] += L * h
            q = p + v * DT + 0.5 * a * DT * DT
            w = v + a * DT
            net += np.where(p[:, 1] * q[:, 1] < 0, np.maximum(0.95 - q[:, 2], 0), 0)
            h = np.flatnonzero(q[:, 2] < BR)
            if len(h):
                q[h, 2] = 2 * BR - q[h, 2]
                w[h, 2] *= -e[h]
                w[h, :2] *= mu[h, None]
                nb[h] += 1
                cl[h] *= 0.3
            for k, L_, top in ((0, 5 - BR, 3.4), (1, 10 - BR, 4.0)):
                s = np.flatnonzero((np.abs(q[:, k]) > L_) & (q[:, 2] < top) & (np.abs(p[:, k]) <= L_ + 0.05))
                if len(s):
                    g = np.sign(q[s, k])
                    q[s, k] = 2 * L_ * g - q[s, k]
                    w[s, k] *= -ew[s]
                    w[s, 1 - k] *= mw
                    w[s, 2] *= mw
            p, v = q, w
        X[i], V[i] = p, v
    return X, V, nb, net


def rally(M, Z, r, cam, log=True, hits=None):
    a, b = max(0, r["a"] - 20), min(len(Z["ball"]), r["b"] + 6)
    ck, dup, _ = clock(Z["fill"][a:b], Z["ball"][a:b])
    B = even(Z["ball"][a:b], ck, dup)
    xy = Z["xy"][a:b]
    rng = np.random.default_rng(0)
    H = r["hits"] if hits is None else hits
    O = []
    Y = lambda f, p: 10 - float(np.nanmedian(xy[max(0, int(f) - 3) : int(f) + 4, p, 1]))
    tm = lambda f: float(np.clip(ck[f - a], 0, b - a - 2))
    A = []
    for i, (f, p, s) in enumerate(H):
        y0 = Y(f - a, p)
        nx = H[i + 1] if i + 1 < len(H) else None
        t0 = tm(f)
        t1 = tm(nx[0]) if nx else min(t0 + 34, b - a - 2)
        A.append((t0, t1, y0, Y(nx[0] - a, nx[1]) if nx else 0, -np.sign(y0), nx is None))
        t0, t1, *k = A[-1]
        O.append(segment(cam, B, t0, t1, k[0], k[1], k[2], rng, k[3]) if t1 - t0 >= 4 else None)
    C = [None] * len(H)  # نقطة تلامس وحدة للي جت وراحت
    for i in range(1, len(H)):
        p, q = O[i - 1], O[i]
        if p and q:
            w0, w1 = 1 / (p["err"] + 2) ** 2, 1.3 / (q["err"] + 2) ** 2
            C[i] = (p["end"] * w0 + q["P"] * w1) / (w0 + w1)
        elif p:
            C[i] = p["end"]
    for i in range(len(H))[::-1]:
        if O[i]:
            t0, t1, *k = A[i]
            S = segment(
                cam,
                B,
                t0,
                t1,
                k[0],
                k[1],
                k[2],
                rng,
                k[3],
                C[i],
                C[i + 1] if i + 1 < len(H) else None,
                O[i]["q"],
                te=O[i + 1]["tc"] if i + 1 < len(H) and O[i + 1] else None,
            )
            O[i] = S
    for i in range(len(H)):
        f, p, s = H[i]
        S = O[i]
        L = O[i - 1] if i else None
        if log and S:
            print(
                f,
                p,
                s,
                f"خطأ {S['err']:.1f}px J {S['J']:.2f} سرعة {np.linalg.norm(S['v']) * 3.6:.0f} نط {S['nb']} تلامس {S['P'].round(2)} فرق عن الجاية {np.linalg.norm(S['P'] - L['end']) * 100 if L else 0:.0f}سم dt {S['q'][7]:.1f}",
                flush=True,
            )
    return dict(M=M, a=a, b=b, B=B, ck=ck, H=H, S=O, A=A, C=C)


def refine(fl, cam, con):
    """con: مكان التلامس الحقيقي على المضرب لكل ضربة {رقم: نقطة}. نحل الرميات اللي حولها من جديد عشان تطلع وتوصل بالضبط."""
    rng = np.random.default_rng(1)
    S = list(fl["S"])
    C = list(fl["C"])
    n = len(S)
    for i, p in con.items():
        C[i] = p
    for i in sorted({j for i in con for j in (i - 1, i) if 0 <= j < n}, reverse=True):
        if S[i] is None:
            continue
        t0, t1, *k = fl["A"][i]
        q = S[i]["q"].copy()
        if C[i] is not None:
            d = cam["R"] @ C[i] + cam["t"]
            u = cam["K"] @ d
            u = u[:2] / u[2]
            uv = at(fl["B"], t0)
            q[0] = np.clip(C[i][1] - k[0], LO[0], HI[0])
            q[9:11] = np.clip(u - uv, LO[9:11], HI[9:11]) if np.isfinite(uv).all() else q[9:11]
        S[i] = (
            segment(
                cam, fl["B"], t0, t1, k[0], k[1], k[2], rng, k[3], C[i], C[i + 1] if i + 1 < n else None, q, kc=150, te=S[i + 1]["tc"] if i + 1 < n and S[i + 1] else None
            )
            or S[i]
        )
    return dict(fl, S=S, C=C)
