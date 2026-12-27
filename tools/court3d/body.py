"""لاعب من مجسم MakeHuman المفتوح (CC0): الجسم، والقميص والشورت من شكل الملابس اللي فيه، والعظام والأوزان. بالمتر، z فوق، ووجهه على -y."""

import gzip, json, numpy as np
from pathlib import Path
from scipy.sparse import csr_matrix
from place import HOME

D = HOME / "mpfb/src/mpfb/data"


def obj():
    V, F, G, UV, FU = [], [], [], [], []
    g = ""
    for l in open(D / "3dobjs/base.obj"):
        p = l.split()
        if not p:
            continue
        if p[0] == "v":
            V.append([float(q) for q in p[1:4]])
        elif p[0] == "vt":
            UV.append([float(q) for q in p[1:3]])
        elif p[0] == "g":
            g = p[1]
        elif p[0] == "f":
            q = [r.split("/") for r in p[1:]]
            i = [int(r[0]) - 1 for r in q]
            u = [int(r[1]) - 1 if len(r) > 1 and r[1] else 0 for r in q]
            if len(i) == 3:
                i.append(i[2])
                u.append(u[2])
            F.append(i)
            FU.append(u)
            G.append(g)
    return np.array(V), np.array(F), np.array(G), np.array(UV), np.array(FU)


_O = None


def base():
    global _O
    if _O is None:
        _O = obj()
    return _O


def target(v, name, k):
    t = np.array([[float(q) for q in l.split()] for l in gzip.open(D / f"targets/{name}.target.gz", "rt") if l.strip() and l[0] != "#"])
    if len(t):
        v[t[:, 0].astype(int)] += k * t[:, 1:]


def body(sex="male", muscle=0.7, weight=0.5, tall=0.5, race=dict(caucasian=0.5, african=0.25, asian=0.25), height=None, extra={}):
    V, F, G, UV, FU = base()
    v = V.copy()
    mac = "macrodetails/"
    for r, k in race.items():
        target(v, f"{mac}{r}-{sex}-young", k)
    hi = max(0, (muscle - 0.5) * 2)
    M = {"averagemuscle": 1 - hi, "maxmuscle": hi}
    hw = (weight - 0.5) * 2
    Wt = {"averageweight": 1 - abs(hw), ("maxweight" if hw > 0 else "minweight"): abs(hw)}
    for a, x in M.items():
        for b, y in Wt.items():
            if x * y:
                target(v, f"{mac}universal-{sex}-young-{a}-{b}", x * y)
                target(v, f"{mac}height/{sex}-young-{a}-{b}-{'maxheight' if tall > 0.5 else 'minheight'}", x * y * abs(tall - 0.5) * 2) if tall != 0.5 else None
            if x * y:
                target(v, f"{mac}proportions/{sex}-young-{a}-{b}-idealproportions", x * y * 0.6)
    for n, k in extra.items():
        target(v, n, k)
    rig = json.load(open(D / "rigs/standard/rig.game_engine.json"))
    W = json.load(open(D / "rigs/standard/weights.game_engine.json"))["weights"]
    at = lambda h: v[np.unique(F[G == h["cube_name"]])].mean(0) if h["strategy"] == "CUBE" else v[h["vertex_indices"]].mean(0)
    order = []

    def add(b):
        order.append(b)
        [add(c) for c in rig if rig[c]["parent"] == b]

    add("Root")
    head = np.array([at(rig[b]["head"]) for b in order])
    tail = np.array([at(rig[b]["tail"]) for b in order])
    par = np.array([order.index(rig[b]["parent"]) if rig[b]["parent"] else -1 for b in order])
    m = np.zeros((len(v), len(order)), np.float32)
    for j, b in enumerate(order):
        if W.get(b):
            q = np.array(W[b])
            m[q[:, 0].astype(int), j] = q[:, 1]
    m /= np.maximum(m.sum(1, keepdims=True), 1e-6)
    turn = lambda q: np.c_[q[:, 0], -q[:, 2], q[:, 1]]  # y فوق صارت z فوق
    v, head, tail = turn(v) / 10, turn(head) / 10, turn(tail) / 10
    b = np.unique(F[G == "body"])
    lo = v[b, 2].min()
    k = (height / (v[b, 2].max() - lo)) if height else 1
    fix = lambda q: (q - [0, 0, lo]) * k
    return dict(v=fix(v), F=F, G=G, uv=UV, FU=FU, bones=order, head=fix(head), tail=fix(tail), par=par, w=m)


def pick(B, keep):
    """جزء من الوجوه لحاله، بترقيم جديد."""
    f = B["F"][keep]
    i, inv = np.unique(f, return_inverse=True)
    return i, inv.reshape(f.shape), B["FU"][keep]


def normals(v, f):
    n = np.cross(v[f[:, 2]] - v[f[:, 0]], v[f[:, 3]] - v[f[:, 1]])
    o = np.zeros_like(v)
    for k in range(4):
        np.add.at(o, f[:, k], n)
    return o / np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-9)


def adj(n, f):
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 3]], f[:, [3, 0]]])
    e = e[e[:, 0] != e[:, 1]]
    A = csr_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n))
    A.data[:] = 1
    return A


def smooth(x, f, times, k=0.5):
    A = adj(len(x), f)
    d = np.asarray(A.sum(1))
    x = x.copy()
    for _ in range(times):
        x = x * (1 - k) + k * (A @ x) / np.maximum(d, 1)
    return x
