"""ملابس اللاعب ومضربه وجزمته، وتحريكهم مع العظام."""

import numpy as np
from body import *

MAIN = ["pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head"] + [
    f"{b}_{s}" for s in "lr" for b in ("clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf", "foot")
]


def rodn(ax, th):
    ax = ax / np.linalg.norm(ax)
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K


def fingers(B):
    """اليمين تمسك المضرب، واليسار مرتاحة. بعدها الأصابع تتحرك مع الكف."""
    v = B["v"].copy()
    H = B["head"].copy()
    ix = {b: i for i, b in enumerate(B["bones"])}
    G = wrap(B)
    for f, (x, bend, side, d) in G.items():
        R = np.eye(3)
        for n in (1, 2, 3):
            b = f"{f}_0{n}_r"
            kids = [i for i in range(len(B["bones"])) if anc(B, i, ix[b])]
            w = B["w"][:, kids].sum(1)[:, None]
            o = H[ix[b]].copy()
            L = rodn(bend, x[n - 1]) @ (rodn(side, x[3]) @ rodn(d, x[4]) if n == 1 else np.eye(3))
            M = R @ L @ R.T
            R = M @ R
            v = v * (1 - w) + ((v - o) @ M.T + o) * w
            H[kids] = (H[kids] - o) @ M.T + o
            B["tail"][kids] = (B["tail"][kids] - o) @ M.T + o
    for s, curl in (("l", (22, 28, 20)),):
        th = H[ix[f"index_01_{s}"]] - H[ix[f"pinky_01_{s}"]]
        for f in ("index", "middle", "ring", "pinky", "thumb"):
            for n in (1, 2, 3):
                b = f"{f}_0{n}_{s}"
                kids = [i for i in range(len(B["bones"])) if anc(B, i, ix[b])]
                w = B["w"][:, kids].sum(1)[:, None]
                o = H[ix[b]].copy()
                fw = H[ix[f"middle_01_{s}"]] - H[ix[f"hand_{s}"]]
                palm = np.cross(fw, th) * (1 if s == "r" else -1)
                palm /= np.linalg.norm(palm)
                d = B["tail"][ix[b]] - B["head"][ix[b]]
                ax = np.cross(d, palm) if f != "thumb" else np.cross(d, palm * 0.8 + fw / np.linalg.norm(fw) * 0.3)
                a = np.radians(curl[n - 1] * (1 if f != "thumb" else 0.45))
                M = rodn(ax, a)
                v = v * (1 - w) + ((v - o) @ M.T + o) * w
                H[kids] = (H[kids] - o) @ M.T + o
                B["tail"][kids] = (B["tail"][kids] - o) @ M.T + o
    return v


def wrap(B, r=0.0165, fat=0.0085):
    """أصابع اليمين تلف على المقبض: كل عقلة على بعد نص قطر المقبض + سماكة الأصبع. يرجع زوايا كل أصبع."""
    from scipy.optimize import least_squares

    H, T = B["head"], B["tail"]
    ix = {b: i for i, b in enumerate(B["bones"])}
    u = lambda v: v / np.linalg.norm(v)
    th = u(H[ix["index_01_r"]] - H[ix["pinky_01_r"]])
    fw = u(H[ix["middle_01_r"]] - H[ix["hand_r"]])
    palm = u(np.cross(fw, th))
    a = u(0.42 * fw + 0.9 * th)
    g = H[ix["hand_r"]] + 0.075 * fw + 0.02 * palm
    out = {}
    for f in ("index", "middle", "ring", "pinky", "thumb"):
        P = np.array([H[ix[f"{f}_0{n}_r"]] for n in (1, 2, 3)] + [T[ix[f"{f}_03_r"]]])
        d = P[1] - P[0]
        bend = u(np.cross(d, palm)) if f != "thumb" else u(np.cross(d, palm * 0.8 + fw * 0.3))
        side = u(np.cross(bend, d))

        def chain(x):
            Q = P.copy()
            R = np.eye(3)
            for n in range(3):
                M = R @ rodn(bend, x[n]) @ (rodn(side, x[3]) @ rodn(u(d), x[4]) if n == 0 else np.eye(3))
                Q[n + 1] = Q[n] + M @ (P[n + 1] - P[n])
                R = M
            return Q

        dist = lambda q: np.linalg.norm(np.cross(q - g, a))
        lim = (1.35, 1.75, 1.1) if f != "thumb" else (0.9, 0.9, 1.0)

        def cost(x):
            Q = chain(x)
            K = [Q[n] * (1 - t) + Q[n + 1] * t for n in range(3) for t in ((0.5, 1.0) if n else (0.6, 1.0))]
            e = [(dist(q) - r - fat) * (60 if i else 25) for i, q in enumerate(K)]
            if f == "thumb":
                tip = Q[3] - g
                side_ = np.dot(tip - np.dot(tip, a) * a, u(palm - np.dot(palm, a) * a))
                e += [(side_ - 0.02) * 20, (np.dot(tip, a) - 0.03) * 10]
            return e + [0.25 * x[3] * (1 if f != "thumb" else 0.5), 0.25 * x[4], 0.06 * (x[0] - 0.8), 0.06 * (x[1] - 1.2), 0.12 * (x[2] - 0.7 * x[1])]

        z = (0.35, 0.1) if f != "thumb" else (0.9, 0.8)
        best = min(
            (
                least_squares(cost, np.minimum(x0, np.array([*lim, *z]) - 0.01), bounds=([-0.2, 0.0, 0.0, -z[0], -z[1]], [*lim, *z]))
                for x0 in ([0.6, 0.9, 0.5, 0, 0], [1.1, 1.3, 0.8, 0, 0], [0.2, 0.4, 0.3, 0.1, 0.1])
            ),
            key=lambda o: o.cost,
        )
        out[f] = (best.x, bend, side, u(d))
        B.setdefault("grip", {})[f] = [round(float(dist(q)) * 1000, 1) for q in chain(best.x)]
    return out


def anc(B, i, j):
    while i >= 0:
        if i == j:
            return True
        i = B["par"][i]
    return False


def toMain(B):
    ix = [B["bones"].index(b) for b in MAIN]
    W = np.zeros((len(B["v"]), len(MAIN)), np.float32)
    for i in range(len(B["bones"])):
        j = i
        while j >= 0 and j not in ix:
            j = B["par"][j]
        W[:, ix.index(j) if j >= 0 else 0] += B["w"][:, i]
    return W


def loft(B, s):
    """جزمة: مقاطع على طول القدم."""
    h = {b: B["head"][B["bones"].index(b)] for b in B["bones"]}
    f, b = h[f"foot_{s}"], h[f"ball_{s}"]
    d = b - f
    d[2] = 0
    d /= np.linalg.norm(d)
    r = np.array([d[1], -d[0], 0])
    o = np.array([f[0], f[1], 0]) - d * 0.075
    L = np.linalg.norm((b - f)[:2]) + 0.075 + 0.098
    t = np.array([0, 0.03, 0.09, 0.18, 0.28, 0.38, 0.48, 0.58, 0.68, 0.78, 0.87, 0.94, 0.98, 1.0])
    w = np.array([0.014, 0.026, 0.034, 0.037, 0.037, 0.038, 0.042, 0.047, 0.051, 0.051, 0.045, 0.033, 0.02, 0.006])
    c = np.array([0.062, 0.085, 0.105, 0.112, 0.112, 0.102, 0.088, 0.077, 0.068, 0.06, 0.054, 0.046, 0.039, 0.03])
    lift = np.array([0.012, 0.004, 0, 0, 0, 0, 0, 0, 0, 0.002, 0.006, 0.013, 0.019, 0.025])
    n = 20
    V = []
    for q, (a, ww, cc, l) in enumerate(zip(t, w, c, lift)):
        for i in range(n):
            u = 2 * np.pi * i / n
            x = np.sign(np.cos(u)) * abs(np.cos(u)) ** 0.62 * ww
            z = np.sin(u)
            z = l + (cc - l) * (0.5 + 0.5 * np.sign(z) * abs(z) ** (0.55 if z < 0 else 0.8))
            k = 1 if z < 0.03 else 1 - 0.42 * max(0, (z - 0.03) / 0.09) * (a < 0.5)
            V.append(o + d * L * a + r * x * k + np.array([0, 0, z]))
    F = [[q * n + i, q * n + (i + 1) % n, (q + 1) * n + (i + 1) % n, (q + 1) * n + i] for q in range(len(t) - 1) for i in range(n)]
    V = np.array(V)
    F = np.array(F)
    e = (len(t) - 1) * n
    F = np.concatenate([F, [[i, i + 1, n - 2 - i, n - 1 - i] for i in range(n // 2 - 1)], [[e + n - 1 - i, e + n - 2 - i, e + i + 1, e + i] for i in range(n // 2 - 1)]])
    return V, F


def dress(B, fit=1.0):
    B = dict(B, tail=B["tail"].copy())
    v = fingers(B)
    W = toMain(B)
    F, G = B["F"], B["G"]
    h = {b: B["head"][B["bones"].index(b)] for b in B["bones"]}
    ix = {b: i for i, b in enumerate(MAIN)}
    parts = []
    arm = W[:, [ix["upperarm_l"], ix["upperarm_r"]]].sum(1)
    low = W[:, [ix[b] for b in ("lowerarm_l", "lowerarm_r", "hand_l", "hand_r")]].sum(1)
    leg = W[:, [ix["thigh_l"], ix["thigh_r"], ix["calf_l"], ix["calf_r"], ix["foot_l"], ix["foot_r"]]].sum(1)
    hd = W[:, [ix["head"]]].sum(1)
    along = np.zeros(len(v))
    tl = np.zeros(len(v))
    for s in "lr":
        a, b = h[f"upperarm_{s}"], h[f"lowerarm_{s}"]
        t = ((v - a) @ (b - a)) / ((b - a) @ (b - a))
        m = W[:, ix[f"upperarm_{s}"]] + W[:, ix[f"lowerarm_{s}"]] + W[:, ix[f"hand_{s}"]] > 0.5
        along = np.where(m, t, along)
        a, b = h[f"thigh_{s}"], h[f"calf_{s}"]
        t = ((v - a) @ (b - a)) / ((b - a) @ (b - a))
        m = (v[:, 0] > 0) == (s == "l")
        tl = np.where(m, t, tl)
    hem = h["pelvis"][2] - 0.085
    neck = h["neck_01"][2] - 0.012
    T = G == "helper-tights"
    fz = lambda q: q[F].mean(1)
    A = fz(along)
    Lz = fz(v[:, 2])
    shirt = T & (A < 0.66) & (Lz > hem) & (Lz < neck + 0.02) & (fz(low) < 0.3) & ~((Lz < h["thigh_l"][2] + 0.1) & (fz(np.abs(v[:, 0])) > 0.24))
    short = T & (Lz < h["pelvis"][2] + 0.085) & (fz(tl) < 0.74) & (fz(arm + low) < 0.2)

    def cloth(sel, name, off, flare):
        i, f, u = pick(dict(B, F=F), sel)
        x = v[i].copy()
        o = x.copy()
        z = v[i, 2]
        full = (
            np.clip((h["spine_02"][2] + 0.03 - z) / 0.12, 0, 1) if name == "shirt" else np.clip((z - (h["thigh_l"][2] - 0.05)) / 0.08, 0, 1)
        )  # تحت الظهر القماش يمر فوق الجسم وما يدخل فيه
        xs = smooth(x, f, 4, 0.4)
        far = smooth(x, f, 26, 0.5)
        n = normals(far, f)
        n = smooth(n, f, 3)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
        up = np.maximum(((o - far) * n).sum(1), 0)
        up = np.maximum(smooth(up[:, None], f, 6)[:, 0], up * 0.92)
        x = xs * (1 - full[:, None]) + (far + n * up[:, None]) * full[:, None]
        x += n * (off(i) + flare(i))[:, None] * fit
        x = smooth(x, f, 2, 0.35)
        ww = smooth(W[i], f, 3)
        if name == "shirt":  # القميص يتعلق على الحوض، ما يمشي مع الفخذ. وطرفه من تحت مستوي
            for b in ("thigh_l", "thigh_r"):
                ww[:, 0] += ww[:, ix[b]]
                ww[:, ix[b]] = 0
            e = np.zeros(len(x))
            q = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 3]], f[:, [3, 0]]]), 1)
            uq, ct = np.unique(q, axis=0, return_counts=True)
            e[uq[ct == 1].ravel()] = 1
            hemv = (e > 0) & (x[:, 2] < h["pelvis"][2] + 0.06)
            low = np.clip((h["pelvis"][2] + 0.10 - x[:, 2]) / 0.12, 0, 1)
            c = np.array([0, x[hemv, 1].mean()])
            d = x[:, :2] - c
            an = np.arctan2(d[:, 1], d[:, 0])
            r = np.linalg.norm(d, axis=1)
            m = low > 0
            A = np.c_[np.ones(m.sum()), np.cos(an[m]), np.sin(an[m]), np.cos(2 * an[m]), np.sin(2 * an[m])]
            k = np.linalg.lstsq(A, r[m], rcond=None)[0]
            R = np.c_[np.ones(len(x)), np.cos(an), np.sin(an), np.cos(2 * an), np.sin(2 * an)] @ k + 0.008
            r2 = r * (1 - low) + np.maximum(R, r * 0.0) * low
            x[:, :2] = c + d * (r2 / np.maximum(r, 1e-6))[:, None]
            x[hemv, 2] = x[hemv, 2] * 0.25 + (h["pelvis"][2] - 0.075) * 0.75
            x = np.where((e > 0)[:, None], x, smooth(x, f, 2, 0.3))
        parts.append(dict(name=name, v=x, f=f, uv=B["uv"][u], w=ww))
        return i

    cloth(
        shirt,
        "shirt",
        lambda i: np.full(len(i), 0.011),
        lambda i: 0.012 * np.clip((h["spine_03"][2] - v[i, 2]) / 0.3, 0, 1) + 0.012 * np.clip((along[i] - 0.15) / 0.5, 0, 1),
    )
    cloth(short, "shorts", lambda i: np.full(len(i), 0.014), lambda i: 0.026 * np.clip(tl[i] / 0.7, 0, 1) ** 1.3)
    body = G == "body"
    hide = body & (
        ((A < 0.58) & (Lz > hem + 0.05) & (Lz < neck - 0.01) & (fz(low) < 0.2) & (fz(hd) < 0.1))
        | ((Lz < h["pelvis"][2]) & (fz(tl) < 0.64) & (fz(arm + low) < 0.1))
        | (fz(W[:, ix["foot_l"]] + W[:, ix["foot_r"]]) > 0.75)
    )
    skin = body & ~hide
    sock = body & ~hide & (Lz < 0.215) & (fz(leg) > 0.5)
    i, f, u = pick(dict(B, F=F), skin & ~sock)
    parts.append(dict(name="skin", v=v[i], f=f, uv=B["uv"][u], w=W[i]))
    i, f, u = pick(dict(B, F=F), sock)
    x = v[i] + normals(v[i], f) * 0.005
    parts.append(dict(name="sock", v=x, f=f, uv=B["uv"][u], w=W[i]))
    # شعر قصير: جلدة الراس من خط الجبهة لورا
    c = np.array([0, h["head"][1] + 0.0, h["head"][2]])
    p = v - c
    top = v[body_i(B), 2].max() - c[2]
    line = (
        (p[:, 2] > 0.42 * top) & (p[:, 1] > -0.075 + 0.0 * p[:, 2])
        | (p[:, 2] > 0.70 * top) & (p[:, 1] > -0.105)
        | (p[:, 2] > -0.02) & (p[:, 1] > 0.035)
        | (p[:, 2] > 0.18 * top) & (p[:, 1] > -0.02) & (np.abs(p[:, 0]) > 0.0) & (p[:, 1] > 0.0)
    )
    hs = body & (line[F].all(1)) & (fz(hd) > 0.6) & ~((np.abs(fz(p[:, 0])) > 0.079) & (fz(p[:, 2]) < 0.5 * top) & (fz(p[:, 1]) < 0.02))
    i, f, u = pick(dict(B, F=F), hs)
    n = normals(v[i], f)
    e = np.ones(len(i))
    cnt = np.zeros(len(i))
    np.add.at(cnt, f.ravel(), 1)
    e[cnt < 4] = 0.25
    e = smooth(e[:, None], f, 3)[:, 0]
    parts.append(dict(name="hair", v=v[i] + n * (0.016 * e)[:, None] + np.array([0, 0, 0.006]) * e[:, None], f=f, uv=B["uv"][u], w=W[i]))
    for g in ("helper-l-eye", "helper-r-eye"):
        i, f, u = pick(dict(B, F=F), G == g)
        parts.append(dict(name="eye", v=v[i], f=f, uv=B["uv"][u], w=W[i]))
    for s in "lr":
        x, f = loft(B, s)
        low = x[f][:, :, 2].mean(1) < 0.026
        w = np.zeros((len(x), len(MAIN)), np.float32)
        w[:, ix[f"foot_{s}"]] = 1
        parts += [dict(name="shoe", v=x, f=f[~low], uv=np.zeros(((~low).sum(), 4, 2)), w=w), dict(name="sole", v=x, f=f[low], uv=np.zeros((low.sum(), 4, 2)), w=w)]
    for q in parts:
        if q["uv"].ndim == 2:
            raise SystemExit("uv")
    return parts, np.array([h[b] for b in MAIN])


_bi = None


def body_i(B):
    return np.unique(B["F"][B["G"] == "body"])


def skin(p, rest, G, P, k):
    """v' = Σ w (G (v - rest) k + P)"""
    v = np.zeros_like(p["v"])
    w = p["w"] / np.maximum(p["w"].sum(1, keepdims=True), 1e-6)
    for j in range(len(rest)):
        m = w[:, j] > 1e-4
        if m.any():
            v[m] += w[m, j : j + 1] * ((p["v"][m] - rest[j]) @ G[j].T * k + P[j])
    return v
