"""يركّب حركة المحترف على عظام اللاعب: نفس مكانه في الصورة، ورجوله على الأرض، والمضرب على الكرة وقت الضربة."""

import json, sys, time, numpy as np, torch
from pathlib import Path
from lens import world_cam
from place import HOME as S

torch.set_num_threads(2)


def world_cam(H):
    c = camera(H)
    A = np.diag([1.0, -1, -1])
    R = c["R"] @ A
    t = c["R"] @ np.array([5, 10, 0.0]) + c["t"]
    return dict(K=c["K"], R=R, t=t, c=-R.T @ t, f=c["f"])


T_ = lambda x: torch.tensor(np.asarray(x), dtype=torch.float32)
STYLE = float(__import__("os").environ.get("STYLE", "6"))


def six(M):
    return M[..., :, :2].transpose(-1, -2).reshape(*M.shape[:-2], 6)


def mat(q):
    a, b = q[..., :3], q[..., 3:]
    a = a / a.norm(dim=-1, keepdim=True).clamp(min=1e-6)
    b = b - (a * b).sum(-1, keepdim=True) * a
    b = b / b.norm(dim=-1, keepdim=True).clamp(min=1e-6)
    return torch.stack([a, b, torch.linalg.cross(a, b, dim=-1)], -1)


def rod(ax, th):  # دوران حول محور ثابت
    c, s = torch.cos(th)[..., None, None], torch.sin(th)[..., None, None]
    K = T_([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return torch.eye(3) + s * K + (1 - c) * (K @ K)


def short(a, b):  # أقصر دوران من a إلى b
    a, b = a / np.linalg.norm(a, axis=-1, keepdims=True), b / np.linalg.norm(b, axis=-1, keepdims=True)
    v = np.cross(a, b)
    c = (a * b).sum(-1)[..., None, None]
    K = np.zeros((*v.shape[:-1], 3, 3))
    K[..., 0, 1], K[..., 0, 2], K[..., 1, 0], K[..., 1, 2], K[..., 2, 0], K[..., 2, 1] = -v[..., 2], v[..., 1], v[..., 2], -v[..., 0], -v[..., 1], v[..., 0]
    return np.eye(3) + K + K @ K / np.maximum(1 + c, 1e-3)


MAIN = ["pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head"] + [
    f"{b}_{s}" for s in "lr" for b in ("clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf", "foot")
]


class Rig:
    def __init__(s, B):
        ix = {b: i for i, b in enumerate(B["bones"])}
        s.B = B
        s.ix = ix
        h = B["head"]
        s.h = {b: h[ix[b]] for b in B["bones"]}
        g = {b: B["bones"][B["par"][ix[b]]] for b in B["bones"] if B["par"][ix[b]] >= 0}
        s.par = g
        u = lambda v: v / np.linalg.norm(v)
        s.ax, s.f0 = {}, {}
        for k in "lr":
            a, b = s.h[f"lowerarm_{k}"] - s.h[f"upperarm_{k}"], s.h[f"hand_{k}"] - s.h[f"lowerarm_{k}"]
            s.ax[f"lowerarm_{k}"] = u(np.cross(a, b))
            s.f0[f"lowerarm_{k}"] = float(np.arccos(np.dot(u(a), u(b))))
            s.ax["tw_" + k] = u(b)
            s.ax[f"calf_{k}"] = np.array([1.0, 0, 0])
            s.f0[f"calf_{k}"] = 0.0
        v = B["v"]
        s.pt = dict(nose=("head", v[5054]), ear_l=("head", v[12038]), ear_r=("head", v[5439]))
        for k in "lr":
            f = s.h[f"foot_{k}"]
            s.pt[f"heel_{k}"] = (f"foot_{k}", np.array([f[0], f[1] + 0.045, 0.0]))
            s.pt[f"toe_{k}"] = (f"foot_{k}", np.array([s.h[f"ball_{k}"][0], s.h[f"ball_{k}"][1] - 0.045, 0.0]))
        th = u(s.h["index_01_r"] - s.h["pinky_01_r"])
        fw = u(s.h["middle_01_r"] - s.h["hand_r"])
        s.palm = u(np.cross(fw, th))
        a = u(0.42 * fw + 0.9 * th)
        s.grip = (s.h["hand_r"] + 0.075 * fw) + 0.02 * s.palm
        s.rk = a
        n = u(s.palm - np.dot(s.palm, a) * a)
        f = u(fw - np.dot(fw, a) * a)
        n = u(np.cos(GRIP) * n - np.sin(GRIP) * f)
        s.rn = n
        s.pt["thr"] = ("hand_r", s.grip + a * 0.135)
        s.pt["tip"] = ("hand_r", s.grip + a * 0.40)
        s.pt["mid"] = ("hand_r", s.grip + a * 0.20)
        s.pt["palm_l"] = ("hand_l", s.h["hand_l"] + 0.085 * u(s.h["middle_01_l"] - s.h["hand_l"]))
        s.pt["sweet"] = ("hand_r", s.grip + a * 0.30)

    def fk(s, q, k):
        """q: قاموس دورانات. يرجع مكان كل عظمة ودورانها."""
        G, P = {}, {}
        G["pelvis"] = q["root"]
        P["pelvis"] = q["pos"]
        for b in MAIN[1:]:
            a = s.par[b]
            G[b] = G[a] @ q[b]
            P[b] = P[a] + (G[a] @ T_((s.h[b] - s.h[a]) * 1.0)) * k[:, None, None][..., 0]
        return G, P

    def at(s, n, G, P, k):
        b, p = s.pt[n]
        return P[b] + (G[b] @ T_(p - s.h[b])) * k[:, None, None][..., 0]


GRIP = np.radians(28)
COCO = [
    "nose",
    None,
    None,
    "ear_l",
    "ear_r",
    "upperarm_l",
    "upperarm_r",
    "lowerarm_l",
    "lowerarm_r",
    "hand_l",
    "hand_r",
    "thigh_l",
    "thigh_r",
    "calf_l",
    "calf_r",
    "foot_l",
    "foot_r",
]
WJ = [0.6, 0, 0, 0.5, 0.5, 0.8, 0.8, 1, 1, 1.2, 1.2, 0.35, 0.35, 1.2, 1.2, 1.5, 1.5]
# مسار راس المضرب في ضربات المحترفين: (ثانية من الضربة، للهدف، لجهة الضربة، لفوق)
SWING = dict(
    ground=(
        (-0.60, -0.30, 0.30, 0.90),
        (-0.40, -0.62, 0.38, 0.68),
        (-0.25, -0.82, 0.45, 0.30),
        (-0.14, -0.84, 0.52, -0.08),
        (-0.07, -0.66, 0.70, -0.22),
        (-0.03, -0.36, 0.90, -0.20),
        (0.09, 0.62, 0.62, 0.45),
        (0.18, 0.58, -0.05, 0.80),
        (0.30, 0.15, -0.55, 0.80),
    ),
    low=(
        (-0.60, -0.30, 0.30, 0.90),
        (-0.40, -0.64, 0.42, 0.62),
        (-0.25, -0.80, 0.50, 0.10),
        (-0.14, -0.76, 0.52, -0.38),
        (-0.07, -0.54, 0.62, -0.56),
        (-0.03, -0.25, 0.80, -0.54),
        (0.09, 0.55, 0.50, 0.66),
        (0.18, 0.45, 0.05, 0.88),
        (0.30, 0.10, -0.40, 0.88),
    ),
    lob=(
        (-0.60, -0.30, 0.30, 0.90),
        (-0.40, -0.64, 0.42, 0.62),
        (-0.25, -0.80, 0.50, 0.05),
        (-0.14, -0.76, 0.52, -0.38),
        (-0.07, -0.54, 0.66, -0.52),
        (-0.03, -0.25, 0.84, -0.46),
        (0.09, 0.45, 0.52, 0.72),
        (0.20, 0.35, 0.15, 0.92),
        (0.32, 0.10, -0.25, 0.95),
    ),
    volley=(
        (-0.50, -0.10, 0.30, 0.95),
        (-0.30, -0.34, 0.42, 0.84),
        (-0.16, -0.46, 0.52, 0.72),
        (-0.07, -0.36, 0.66, 0.66),
        (-0.03, -0.20, 0.78, 0.58),
        (0.09, 0.30, 0.72, 0.60),
        (0.20, 0.30, 0.45, 0.84),
        (0.32, 0.20, 0.25, 0.94),
    ),
    bandeja=(
        (-0.65, -0.15, 0.18, 0.97),
        (-0.40, -0.36, 0.22, 0.90),
        (-0.24, -0.64, 0.30, 0.70),
        (-0.13, -0.80, 0.44, 0.36),
        (-0.06, -0.58, 0.52, 0.62),
        (-0.03, -0.30, 0.46, 0.83),
        (0.08, 0.72, 0.10, 0.52),
        (0.16, 0.74, -0.42, -0.30),
        (0.28, 0.30, -0.72, -0.45),
    ),
    smash=(
        (-0.65, -0.15, 0.18, 0.97),
        (-0.40, -0.36, 0.22, 0.90),
        (-0.25, -0.72, 0.28, 0.60),
        (-0.13, -0.66, 0.34, -0.62),
        (-0.06, -0.60, 0.34, 0.55),
        (-0.03, -0.30, 0.24, 0.92),
        (0.08, 0.76, 0.02, 0.45),
        (0.15, 0.70, -0.22, -0.66),
        (0.28, 0.12, -0.55, -0.80),
    ),
    serve=(
        (-0.60, -0.60, 0.40, 0.66),
        (-0.35, -0.84, 0.42, 0.28),
        (-0.18, -0.86, 0.48, -0.14),
        (-0.08, -0.62, 0.68, -0.32),
        (-0.03, -0.32, 0.88, -0.30),
        (0.09, 0.62, 0.55, 0.52),
        (0.20, 0.52, -0.10, 0.84),
        (0.32, 0.12, -0.55, 0.80),
    ),
)


def kind_of(x):
    c = x["C"]
    k = x["kind"]
    if k == "Serve":
        return "serve"
    if k == "Smash" or c[2] > 1.75:
        return "smash" if c[2] > 2.45 else "bandeja"
    if abs(c[1]) < 4.3 and c[2] > 0.55:
        return "volley"
    if x["n"][2] > 0.72:
        return "lob"
    return "low" if c[2] < 0.55 else "ground"


def plan(hits, T):
    """وين يتجه راس المضرب في كل لقطة حول كل ضربة، ووزنها."""
    G = np.zeros((T, 3))
    V = np.zeros(T)
    f = np.arange(T)
    ts = [x["t"] for x in hits]
    for m, x in enumerate(hits):
        v = np.asarray(x.get("vout", x["n"]), float)
        n = x["n"] / np.linalg.norm(x["n"]) + 0.6 * v / max(np.linalg.norm(v), 1e-6)
        n = np.array([n[0], n[1]])
        n /= max(np.linalg.norm(n), 1e-6)
        r = np.array([n[1], -n[0]]) * x["side"]
        K = np.array(SWING[kind_of(x)])
        tau = (f - x["t"]) / 30.0
        lo = max(K[0, 0], (ts[m - 1] - x["t"]) / 60 if m else -9)
        hi = min(K[-1, 0], (ts[m + 1] - x["t"]) / 60 if m + 1 < len(ts) else 9)
        a = np.stack([np.interp(tau, K[:, 0], K[:, j]) for j in (1, 2, 3)], 1)
        a /= np.linalg.norm(a, axis=1)[:, None]
        w = np.clip((tau - lo) / 0.12, 0, 1) * np.clip((hi - tau) / 0.12, 0, 1) * np.clip((np.abs(tau) - 0.012) / 0.03, 0, 1) * np.where(tau > 0, 0.6, 1.0)
        g = np.c_[a[:, :1] * n + a[:, 1:2] * r, a[:, 2]]
        u_ = w > V
        G[u_] = g[u_]
        V = np.maximum(V, w)
    return G, V


def run(rig, cam, kp, mb, xy, hits, iters=520, log=True, tag="", warm=None):
    """kp (T,17,2) بكسل، mb (T,17,3) MotionBERT بالبكسل، xy (T,2) بالعالم، hits لقطات الضربات، ball (T,2)."""
    T = len(kp)
    R, t, K = cam["R"], cam["t"], cam["K"]
    hip = kp[:, [11, 12]].mean(1)
    r = np.c_[(hip - K[:2, 2]) / K[0, 0], np.ones(T)]
    Q = short(np.tile([0, 0, 1.0], (T, 1)), r)
    W = np.einsum("ji,tjk,tnk->tni", R, Q, mb)  # اتجاهات بالعالم
    u = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
    h = rig.h
    # بداية: الحوض من خط الورك والجذع
    X = u(W[:, 4] - W[:, 1])
    Z = u(W[:, 8] - W[:, 0])
    Z = u(Z * 0.7 + np.array([0, 0, 0.3]))
    Y = u(np.cross(Z, X))
    X = np.cross(Y, Z)
    G0 = np.stack([X, Y, Z], -1)
    q = {}
    free = {}

    def p(n, v):
        free[n] = torch.nn.Parameter(T_(v))
        return free[n]

    p("root", six(T_(G0)))
    depth = np.array([(-cam["c"][2]) / (R.T @ np.array([*((kp[i, [15, 16]].mean(0) - K[:2, 2]) / K[0, 0]), 1]))[2] for i in range(T)])
    foot = np.stack([cam["c"] + depth[i] * (R.T @ np.array([*((kp[i, [15, 16]].mean(0) - K[:2, 2]) / K[0, 0]), 1])) for i in range(T)])
    pos = np.c_[np.where(np.isfinite(xy), xy, foot[:, :2]), np.full(T, 0.93)]
    p("pos", pos)
    I = np.tile([1.0, 0, 0, 0, 1, 0], (T, 1))
    for b in ("spine", "neck_01", "head", "clavicle_l", "clavicle_r", "hand_l", "hand_r", "foot_l", "foot_r"):
        p(b, I)
    for s, a, b, c in (("l", 11, 12, 13), ("r", 14, 15, 16)):
        d1, d2 = u(W[:, b] - W[:, a]), u(W[:, c] - W[:, b])
        L1 = np.einsum("tji,tj->ti", G0, d1)
        L2 = np.einsum("tji,tj->ti", G0, d2)
        r0 = h[f"lowerarm_{s}"] - h[f"upperarm_{s}"]
        n0 = rig.ax[f"lowerarm_{s}"]
        n = np.cross(L1, L2)
        m = np.linalg.norm(n, axis=1, keepdims=True)
        n = np.where(m > 0.25, n / np.maximum(m, 1e-6), np.nan)
        M = short(np.tile(r0, (T, 1)), L1)
        nn = np.einsum("tij,j->ti", M, n0)
        n = np.where(np.isnan(n), nn, n)
        n = u(n - (n * L1).sum(1, keepdims=True) * L1)
        b0 = np.stack([u(r0), n0, np.cross(u(r0), n0)], -1)
        b1 = np.stack([L1, n, np.cross(L1, n)], -1)
        p(f"upperarm_{s}", six(T_(np.einsum("tij,kj->tik", b1, b0))))
        fl = np.arccos(np.clip((d1 * d2).sum(1), -1, 1))
        p(f"e_{s}", np.log(np.clip(fl / 2.62, 0.03, 0.97) / (1 - np.clip(fl / 2.62, 0.03, 0.97))))
        p(f"tw_{s}", np.zeros(T))
    for s, a, b, c in (("l", 4, 5, 6), ("r", 1, 2, 3)):
        d1, d2 = u(W[:, b] - W[:, a]), u(W[:, c] - W[:, b])
        L1 = np.einsum("tji,tj->ti", G0, d1)
        p(f"thigh_{s}", six(T_(short(np.tile(h[f"calf_{s}"] - h[f"thigh_{s}"], (T, 1)), L1))))
        fl = np.arccos(np.clip((d1 * d2).sum(1), -1, 1))
        p(f"k_{s}", np.log(np.clip(fl / 2.5, 0.03, 0.97) / (1 - np.clip(fl / 2.5, 0.03, 0.97))))
    p("scale", np.zeros(1))
    kpt, ok = T_(np.nan_to_num(kp)), T_(np.isfinite(kp).all(-1))
    hp = T_(np.nanmedian(kp[:, [15, 16], 1].mean(1) - kp[:, [3, 4], 1].mean(1))).clamp(min=20.0)
    Rt, tt, Kt = T_(R), T_(t), T_(K)
    wj = T_(WJ)

    def pose():
        q = dict(root=mat(free["root"]), pos=free["pos"])
        sp = mat(free["spine"])
        q["spine_01"] = q["spine_02"] = q["spine_03"] = sp
        for b in ("neck_01", "head", "clavicle_l", "clavicle_r", "upperarm_l", "upperarm_r", "thigh_l", "thigh_r", "foot_l", "foot_r"):
            q[b] = mat(free[b])
        for s in "lr":
            q[f"lowerarm_{s}"] = rod(rig.ax[f"lowerarm_{s}"], torch.sigmoid(free[f"e_{s}"]) * 2.62 - rig.f0[f"lowerarm_{s}"])
            q[f"hand_{s}"] = rod(rig.ax["tw_" + s], 1.5 * torch.tanh(free[f"tw_{s}"])) @ mat(free[f"hand_{s}"])
            q[f"calf_{s}"] = rod(rig.ax[f"calf_{s}"], torch.sigmoid(free[f"k_{s}"]) * 2.5)
        return q

    pr = lambda X: (lambda c: (c @ Kt.T)[..., :2] / c[..., 2:].clamp(min=0.1))(X @ Rt.T + tt)
    seg = [
        ("thigh_l", "calf_l", 4, 5),
        ("calf_l", "foot_l", 5, 6),
        ("thigh_r", "calf_r", 1, 2),
        ("calf_r", "foot_r", 2, 3),
        ("upperarm_l", "lowerarm_l", 11, 12),
        ("lowerarm_l", "hand_l", 12, 13),
        ("upperarm_r", "lowerarm_r", 14, 15),
        ("lowerarm_r", "hand_r", 15, 16),
        ("thigh_r", "thigh_l", 1, 4),
        ("upperarm_r", "upperarm_l", 14, 11),
    ]
    D = [T_(u(W[:, j] - W[:, i])) for _, _, i, j in seg]
    near = np.zeros(T)
    wide = np.zeros(T)
    hits = [x for x in hits if 1 <= x["t"] < T - 2]
    for x in hits:
        near = np.maximum(near, np.exp(-(((np.arange(T) - x["t"]) / 9.0) ** 2)))
        wide = np.maximum(wide, np.exp(-(((np.arange(T) - x["t"]) / 4.0) ** 2)))
    calm = T_(1 - near)
    soft = T_(1 - 0.85 * wide)
    eye = torch.eye(3)
    xyT, xok = T_(np.nan_to_num(xy)), T_(np.isfinite(xy).all(-1))
    ww = np.linalg.norm(kp[:, 9] - kp[:, 10], axis=1) / float(hp)
    two = T_(np.clip((0.20 - np.convolve(np.pad(ww, 3, "edge"), np.ones(7) / 7, "valid")) / 0.06, 0, 1) * (1 - near))
    if hits:
        ht = np.array([x["t"] for x in hits])
        hi = torch.tensor(np.floor(ht).astype(int))
        hfz = T_(ht - np.floor(ht))[:, None]
        HC = T_([x["C"] - 0.052 * x["n"] for x in hits])
        HN = T_([x["n"] for x in hits])
        HV = T_([x["vn"] for x in hits])
        HS = T_([x["side"] for x in hits])
        HW = T_([x["w"] for x in hits])
        HR = T_(np.array([x["C"] - cam["c"] for x in hits]))
        HR = HR / HR.norm(dim=-1, keepdim=True)
        kH = 60.0 / T
    pg, pw = plan(hits, T)
    PG, PW = T_(pg), T_(pw)
    calm = calm * (1 - PW)
    hub = lambda e, d: torch.where(e < d, e * e / d, 2 * e - d)

    def go(iters, hot, cool):
        opt = torch.optim.Adam([dict(params=[v for k, v in free.items() if k != "scale"], lr=0.02), dict(params=[free["scale"]], lr=0.004)])
        sch = torch.optim.lr_scheduler.OneCycleLR(opt, [hot, 0.006], total_steps=iters, pct_start=0.15 if hot > 0.03 else 0.05, div_factor=8)
        for it in range(iters):
            q = pose()
            k = (0.92 + 0.09 * torch.sigmoid(free["scale"] * 8)).expand(T)
            G, P = rig.fk(q, k)
            A = {n: rig.at(n, G, P, k) for n in rig.pt}
            J = [A[n] if n in A else P[n] if n else P["head"] for n in COCO]
            e = (pr(torch.stack(J, 1)) - kpt).norm(dim=-1) / hp * 30
            L = dict(px=(hub(e, 1.0) * wj * ok).sum(1).mean() * 0.5)
            L["dir"] = sum((1 - ((P[b] - P[a]) / (P[b] - P[a]).norm(dim=-1, keepdim=True).clamp(min=1e-4) * d).sum(-1)).mean() for (a, b, _, _), d in zip(seg, D)) * 3
            F = torch.stack([A[n] for n in ("heel_l", "toe_l", "heel_r", "toe_r")], 1)
            z = F[..., 2]
            L["floor"] = (torch.relu(-z) ** 2).sum(1).mean() * 3000 + (z.min(1).values ** 2).mean() * 60
            v = (F[1:] - F[:-1]) * 30
            c = torch.sigmoid((0.05 - z[1:]) / 0.012) * torch.sigmoid((0.05 - z[:-1]) / 0.012)
            L["slip"] = (c * torch.sqrt((v[..., :2] ** 2).sum(-1) + 1e-4)).mean() * 0.8
            S3 = torch.stack([P[b] for b in MAIN] + [A["sweet"], A["nose"]], 1)
            a = (S3[2:] - 2 * S3[1:-1] + S3[:-2]) * 900
            an = a.norm(dim=-1)
            nr = an.shape[1]
            L["acc"] = (torch.cat([an[:, : nr - 2], an[:, nr - 1 :]], 1).mean() * (nr - 1) / nr + (an[:, nr - 2] * soft[1:-1]).mean() / nr * 1.2) * 0.012
            g = torch.stack([G[b] for b in MAIN], 1)
            tn = ((g[2:] - 2 * g[1:-1] + g[:-2]) ** 2).sum((-1, -2))
            ra = [MAIN.index(b) for b in ("upperarm_r", "lowerarm_r", "hand_r")]
            m_ = torch.ones(len(MAIN))
            m_[ra] = 0
            L["turn"] = ((tn * m_).mean() + (tn[:, ra] * soft[1:-1, None]).sum(1).mean() / len(MAIN)) * 30
            i2 = lambda b, w: ((q[b] - eye) ** 2).sum((-1, -2)).mean() * w
            L["rest"] = (
                i2("spine_01", 1.2)
                + i2("neck_01", 0.6)
                + i2("head", 0.6)
                + i2("clavicle_l", 2)
                + i2("clavicle_r", 2)
                + i2("foot_l", 0.25)
                + i2("foot_r", 0.25)
                + ((mat(free["hand_l"]) - eye) ** 2).sum((-1, -2)).mean() * 0.5
                + ((mat(free["hand_r"]) - eye) ** 2).sum((-1, -2)).mean() * 0.35
                + (free["tw_l"] ** 2).mean() * 0.2
                + (free["tw_r"] ** 2).mean() * 0.05
            )
            L["place"] = ((((P["foot_l"] + P["foot_r"])[:, :2] / 2 - xyT) ** 2).sum(-1) * xok).mean() * 0.15
            ax = G["hand_r"] @ T_(rig.rk)
            L["hold"] = (torch.relu(0.35 - ax[..., 2]) ** 2 * calm).mean() * 1.2
            L["style"] = (torch.relu(0.94 - (ax * PG).sum(-1)) * PW).mean() * STYLE
            hr = mat(free["hand_r"])
            wa = torch.acos(((hr.diagonal(dim1=-1, dim2=-2).sum(-1) - 1) / 2).clamp(-0.999, 0.999))
            L["wrist"] = (torch.relu(wa - 1.0) ** 2).mean() * 30
            if hits:
                sw = A["sweet"]
                at = lambda X, k: X[(hi + k).clamp(0, T - 1)]
                S_ = at(sw, 0) * (1 - hfz) + at(sw, 1) * hfz
                d = S_ - HC
                along = (d * HR).sum(-1, keepdim=True)
                L["ball"] = ((((d - along * HR) ** 2).sum(-1) * 9000 + hub(along[:, 0].abs(), 0.12) * 30) * HW).mean() * kH / 60 * len(hits)
                nn = G["hand_r"] @ T_(rig.rn)
                N = at(nn, 0) * (1 - hfz) + at(nn, 1) * hfz
                N = N / N.norm(dim=-1, keepdim=True)
                c_ = (N * HN).sum(-1) * HS
                L["face"] = (torch.relu(0.992 - c_) * HW).mean() * kH * len(hits) * 6
                V_ = (at(sw, 1) - at(sw, 0)) * 30
                vn = (V_ * HN).sum(-1)
                vt = (V_ - vn[:, None] * HN).norm(dim=-1)
                L["swing"] = ((torch.relu((vn - HV).abs() - 0.15 * HV - 0.5) ** 2 + 0.35 * torch.relu(vt - 0.9 * HV - 2) ** 2) * HW).mean() * kH / 60 * len(hits) * 0.5
            hc = (A["ear_l"] + A["ear_r"]) / 2
            Q = torch.stack([A["mid"], A["sweet"], A["tip"]], 1)
            dh = (Q - hc[:, None]).norm(dim=-1)
            a0, b0 = P["pelvis"], P["neck_01"]
            ab = b0 - a0
            tt_ = ((Q - a0[:, None]) * ab[:, None]).sum(-1) / (ab**2).sum(-1, keepdim=True)
            dt = (Q - a0[:, None] - tt_.clamp(-0.15, 1)[..., None] * ab[:, None]).norm(dim=-1)
            L["clear"] = ((torch.relu(0.27 - dh) ** 2).sum(1).mean() + (torch.relu(0.26 - dt) ** 2).sum(1).mean()) * 60
            for q1, q2 in (("thigh_l", "calf_l"), ("thigh_r", "calf_r")):
                ab = P[q2] - P[q1]
                tt_ = ((Q - P[q1][:, None]) * ab[:, None]).sum(-1) / (ab**2).sum(-1, keepdim=True)
                L["clear"] = L["clear"] + (torch.relu(0.21 - (Q - P[q1][:, None] - tt_.clamp(0, 1.4)[..., None] * ab[:, None]).norm(dim=-1)) ** 2).sum(1).mean() * 40
            L["two"] = (torch.relu((A["palm_l"] - A["thr"]).norm(dim=-1) - 0.055) * two).mean() * 2.5
            s = sum(L.values())
            opt.zero_grad()
            s.backward()
            torch.nn.utils.clip_grad_norm_([v for v in free.values()], 5.0)
            opt.step()
            sch.step()
        return float(s), {k: float(v) for k, v in L.items()}

    best = None
    t0 = time.time()
    if warm is not None:
        for k, v in free.items():
            v.data.copy_(warm[k])
        l, L = go(iters, 0.016, 0)
    elif hits:  # وش وضع الساعد اللي يخلي الوجه الصحيح على الكرة؟ نجرب أكثر من بداية
        s0 = {k: v.detach().clone() for k, v in free.items()}
        for tw in (-0.8, 0.0, 0.8):
            for k, v in free.items():
                v.data.copy_(s0[k])
            free["tw_r"].data.copy_(T_(tw * wide))
            l, _ = go(130, 0.045, 0)
            if best is None or l < best[0]:
                best = (l, {k: v.detach().clone() for k, v in free.items()}, tw)
        for k, v in free.items():
            v.data.copy_(best[1][k])
        l, L = go(iters - 130, 0.022, 0)
    else:
        l, L = go(iters - 130, 0.04, 0)
    with torch.no_grad():
        q = pose()
        k = (0.92 + 0.09 * torch.sigmoid(free["scale"] * 8)).expand(T)
        G, P = rig.fk(q, k)
        A = {n: rig.at(n, G, P, k) for n in rig.pt}
        J = torch.stack([A[n] if n in A else P[n] if n else P["head"] for n in COCO], 1)
        e = (pr(J) - kpt).norm(dim=-1).detach().numpy()
        chk = []
        if hits:
            sw = A["sweet"]
            nn = G["hand_r"] @ T_(rig.rn)
            at = lambda X, k: X[(hi + k).clamp(0, T - 1)]
            S_ = at(sw, 0) * (1 - hfz) + at(sw, 1) * hfz
            N = at(nn, 0) * (1 - hfz) + at(nn, 1) * hfz
            N = N / N.norm(dim=-1, keepdim=True)
            V_ = (at(sw, 1) - at(sw, 0)) * 30
            wr = torch.acos(((mat(free["hand_r"]).diagonal(dim1=-1, dim2=-2).sum(-1) - 1) / 2).clamp(-1, 1))[hi] * 57.3
            el = torch.sigmoid(free["e_r"])[hi] * 150
            PX = (pr(S_) - pr(HC)).norm(dim=-1)
            for m, x in enumerate(hits):
                chk.append(
                    dict(
                        x,
                        at=S_[m].numpy(),
                        px=float(PX[m]),
                        cm=float((S_[m] - HC[m]).norm() * 100),
                        ang=float(torch.rad2deg(torch.acos((N[m] * HN[m]).sum().clamp(-1, 1) * 1 if x["side"] > 0 else (-(N[m] * HN[m]).sum()).clamp(-1, 1)))),
                        v=float(V_[m].norm()),
                        vn_=float((V_[m] * HN[m]).sum()),
                        wrist=float(wr[m]),
                        elbow=float(180 - el[m]),
                        N=N[m].numpy(),
                    )
                )
    if log:
        print(
            tag,
            "%.0fs" % (time.time() - t0),
            "طول %.0fpx" % float(hp),
            "خطأ",
            {n: round(float(np.median(e[:, j])), 1) for n, j in dict(nose=0, shoulder=6, elbow=8, wrist=10, hip=12, knee=14, ankle=16).items()},
            {a: round(v, 2) for a, v in L.items() if v > 0.02},
            flush=True,
        )
        for x in chk:
            print(
                "   ",
                x["f"],
                x["kind"],
                "وجه",
                "يمين" if x["side"] > 0 else "باك",
                f"بعد {x['cm']:.0f}سم ({x['px']:.1f}px) زاوية {x['ang']:.0f}° سرعة المضرب {x['v'] * 3.6:.0f} (المطلوب {x['vn'] * 3.6:.0f}، طلع {x['vn_'] * 3.6:.0f}) معصم {x['wrist']:.0f}° كوع {x['elbow']:.0f}°",
                flush=True,
            )
    return dict(
        G=np.stack([G[b].detach().numpy() for b in MAIN], 1).astype(np.float32),
        P=np.stack([P[b].detach().numpy() for b in MAIN], 1).astype(np.float32),
        scale=float(k[0]),
        err=e.astype(np.float32),
        sweet=A["sweet"].detach().numpy(),
        N=(G["hand_r"] @ T_(rig.rn)).detach().numpy(),
        hits=chk,
        free={k: v.detach().clone() for k, v in free.items()},
    )


PAIR = [0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15]
HM = [0, 4, 5, 6, 1, 2, 3, 7, 8, 9, 10, 14, 15, 16, 11, 12, 13]


def flip(cam, kp, mb, xy, hits):  # اللاعب اليسار: نعكس العالم، نحله كأنه يمين، ونرجع نعكسه وقت الرسم
    S = np.diag([-1.0, 1, 1])
    R = S @ cam["R"] @ S
    t = S @ cam["t"]
    c = dict(cam, R=R, t=t, c=-R.T @ t)
    k = kp[:, PAIR].copy()
    k[..., 0] = 2 * cam["K"][0, 2] - k[..., 0]
    m = mb[:, HM].copy()
    m[..., 0] *= -1
    return c, k, m, xy * [-1, 1], [dict(x, C=x["C"] * [-1, 1, 1], n=x["n"] * [-1, 1, 1]) for x in hits]


def targets(fl, p, xyw, W=None):
    """من مسار الكرة: وش لازم يسوي المضرب في كل ضربة لهذا اللاعب."""
    O = []
    q = 0.36
    for i, (f, pl, kind) in enumerate(fl["H"]):
        if pl != p:
            continue
        S, I = fl["S"][i], fl["S"][i - 1] if i else None
        if S is None:
            continue
        vi = np.array([0, 0, -2.0]) if kind == "Serve" or I is None else I["vin"]
        d = S["v"] - vi
        n = d / np.linalg.norm(d)
        vn = max((S["v"] @ n + q * min(vi @ n, 0)) / (1 + q), 2.5)
        ok = S["err"] < 9 and (kind == "Serve" or (I is not None and I["err"] < 9))
        O.append(dict(i=i, f=int(f), kind=kind, t=float(S["tc"]), C=S["P"], n=n, vn=float(min(vn, 30)), w=1.0, ok=ok, vout=S["v"], vin=vi, side=0))
    return O


from ball import ballpath, ball_at


def cut(d, wa, wb):  # جزء من النقطة: نفس الأوقات بس تبدأ من wa
    return d[wa:wb]


_C = {}


def one(a):
    """لاعب واحد في نافذة. a: (M,ra,wa,wb,p,fl,iters,tag,warm)"""
    M, ra, wa, wb, p, fl, it, tg, warm = a
    torch.set_num_threads(1)
    from flight import lefty
    from body import body

    if "rig" not in _C:
        _C["rig"] = Rig(body(height=1.80))
    if M not in _C:
        Z = np.load(S / f"w/{M}.npz")
        _C[M] = (Z["xy"], world_cam(Z["H"]))
    XY, cam = _C[M]
    mb = np.load(S / f"w/mbr_{M}_{ra}.npz")
    o = wa - fl["a"]
    n = wb - wa
    left = lefty(M, fl.get("ra", ra)) if not __import__("os").environ.get("RIGHT") else None
    k = mb["kp"][o : o + n, p].astype(float)
    if np.isnan(k).any():
        i = np.arange(len(k))
        g = np.isfinite(k).all((1, 2))
        k = np.stack([[np.interp(i, i[g], k[g, j, c]) for c in (0, 1)] for j in range(17)]).transpose(2, 0, 1)
    xy = np.c_[XY[wa:wb, p, 0] - 5, 10 - XY[wa:wb, p, 1]]
    H = [dict(x, t=x["t"] - o) for x in targets(fl, p, xy)]
    H = [x for x in H if 1 <= x["t"] < n - 2]
    m = mb[f"p{p}"][o : o + n]
    c = cam
    fp = p == left
    if fp:
        c, k, m, xy, H = flip(cam, k, m, xy, H)
    for x in H:  # يمين أو باك: من اسم الضربة، واللي بدون اسم من مكان الكرة عن الجسم
        i = int(round(x["t"]))
        W_ = c["R"].T @ (m[i, 4] - m[i, 1])
        X = W_ / np.linalg.norm(W_)
        rel = float(-(x["C"][:2] - xy[i]) @ X[:2] / max(np.linalg.norm(X[:2]), 0.2)) if np.isfinite(xy[i]).all() else 1.0
        x["rel"] = rel
        x["side"] = 1 if x["kind"] in ("Forehand", "Smash", "Serve") else -1 if x["kind"] == "Backhand" else (1 if rel > 0 else -1)
    r = run(_C["rig"], c, k, m, xy, H, iters=it, tag=f"{M}{ra} p{p}{' يسار' if fp else ''}{tg}", warm=warm)
    r["flip"] = fp
    return r


def solve(M, ra, wa=None, wb=None, ps=range(4), iters=520, mp=map, keep=None):
    """wa,wb لقطات أصلية. يرجع قاموس الحركة لكل لاعب، والكرة ثلاثية الأبعاد بعد ما نمررها من نص المضرب."""
    import pickle
    from flight import refine

    fl = pickle.load(open(S / f"w/fl_{M}_{ra}.pkl", "rb"))
    a, b = fl["a"], fl["b"]
    wa = a if wa is None else max(wa, a)
    wb = b if wb is None else min(wb, b)
    ps = list(ps)
    cam = world_cam(np.load(S / f"w/{M}.npz")["H"])
    mir = np.array([-1, 1, 1.0])
    same = keep is not None and keep["a"] == wa and keep["b"] == wb and keep["ra"] == ra
    rest = {p: keep["p"][p] for p in ps if same and p in keep["p"] and not keep["p"][p]["hits"]}
    go = [p for p in ps if p not in rest]
    out = dict(rest)
    out.update(zip(go, mp(one, [(M, ra, wa, wb, p, fl, iters, " ١", None) for p in go])))
    con = {x["i"]: (x["at"] + 0.052 * x["n"]) * (mir if out[p]["flip"] else 1) for p in ps for x in out[p]["hits"]}
    if con:
        fl = refine(fl, cam, con)
        q = [p for p in ps if out[p]["hits"]]
        out.update(zip(q, mp(one, [(M, ra, wa, wb, p, fl, 260, " ٢", out[p]["free"]) for p in q])))
    con = {x["i"]: (x["at"] + 0.052 * x["N"] * x["side"]) * (mir if out[p]["flip"] else 1) for p in ps for x in out[p]["hits"]}
    path = ballpath(fl, con)
    mb = np.load(S / f"w/mbr_{M}_{ra}.npz")
    for p in ps:
        out[p].pop("free", None)
    return dict(M=M, ra=ra, a=wa, b=wb, off=wa - a, ball=mb["ball"][wa - a : wb - a], cam=cam, p=out, main=MAIN, fl=fl, path=path)


if __name__ == "__main__":
    import pickle
    from multiprocessing import get_context

    torch.set_num_threads(1)
    P = int(sys.argv[1])
    mp = map
    if P > 1:
        pool = get_context("spawn").Pool(P)
        mp = lambda f, L: pool.map(f, L, 1)
    for j in sys.argv[2:]:  # M:ra:wa:wb:لاعبين:اسم
        M, ra, wa, wb, ps, name = j.split(":")
        o = S / f"w/old/go_{name}.pkl"
        r = solve(M, int(ra), int(wa) if wa else None, int(wb) if wb else None, [int(c) for c in ps], mp=mp, keep=pickle.load(open(o, "rb")) if o.exists() else None)
        pickle.dump(r, open(S / f"w/go_{name}.pkl", "wb"))
        print("تم", name, r["a"], r["b"], flush=True)
