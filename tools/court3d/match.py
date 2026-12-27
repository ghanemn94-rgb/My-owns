"""يرسم مباراة النموذج بلاعبين مجسمين. PART=clip|rest python match.py مقاس spp جزء عدد_الأجزاء [لقطات فيديو…]  الناتج w/fr/<لقطة>.jpg"""

import sys
from data import CLIPS as CUTS
from stage import *
from ball import ball_full

HL, AL = MAIN.index("hand_l"), MAIN.index("lowerarm_l")
D = json.load(open("w/demo.json"))
CLIPS = {k: (round(a * 30), min(round(b * 30), len(D["plan"]))) for k, (a, b) in CUTS.items()}
GO = dict(c01="d0", c02="d1", c04="d2", c05="d3", c06="d4", c07="d5")
RALLY = {0: "d0", 1: "d30", 2: "d31", 3: "d33", 4: "d34", 5: "d35", 6: "d36", 7: "d37", 8: "d1"}
EDGE = 6


def source():
    """كل لقطة في الفيديو: قائمة (نافذة، وقت اللاعبين، وقت الكرة، وزنها). عند أطراف المقاطع نمزج نافذتين عشان ما تنقز الحركة."""
    P = D["plan"]
    O = {}
    k = -1
    own = {}
    for c, (i, j) in CLIPS.items():
        own.update({n: GO[c] for n in range(i, j)})
    for n, f in enumerate(P):
        if f >= 0 and (n == 0 or P[n - 1] < 0):
            k += 1
        if f >= 0:
            last, at = f, n
            O[n] = [(own.get(n, RALLY[k]), float(max(f, 3870)) if k == 8 else float(f), float(f), 1.0)]
        else:
            u = min(1, (n - at) / 40)
            O[n] = [(RALLY[k] if n not in own or own[n] in ("d0", "d1") else own[n], last + 17 * (1 - (1 - u) ** 2.6), float(last + n - at), 1.0)]
        if k == 8 and f < 0:
            q = n - at - 21
            O[n] = [
                ("d1", float(last + n - at) if q <= 0 else last + 21 + 7 * (1 - (1 - min(1, q / 40)) ** 2.6), float(last + n - at), 1.0)
            ]  # بعد آخر نقطة التصوير الأصلي يكمل
    i, n0 = CLIPS["c02"][0], next(n for n in range(CLIPS["c02"][0], len(P)) if P[n] >= 0)
    for n in range(i, n0):
        f = float(max(P[n0] - (n0 - n), 3870))
        O[n] = [("d1", f, f, 1.0)]
    for c, (i, j) in CLIPS.items():
        if GO[c] in ("d0", "d1"):
            continue
        for e, sg in ((i, -1), (j - 1, 1)):
            for q in range(1, EDGE):
                n = e + sg * q
                if 0 <= n < len(P) and P[n] >= 0 and O[n][0][0] != GO[c]:
                    w = 1 - q / EDGE
                    g, t, b, _ = O[n][0]
                    O[n] = [(g, t, b, 1 - w), (GO[c], t, b, w)]
    return O


class Match:
    def __init__(s, k, spp=10):
        s.go = {}
        c = dict(s.load("d5")["cam"])
        K = np.array(c["K"]).copy()
        K[:2] *= k
        s.c = dict(c, K=K)
        s.w, s.h = int(1920 * k), int(1080 * k)
        s.tag = f"wide{s.h}"
        plates(s.c, s.w, s.h, s.tag)
        s.base, s.net = cv2.imread(f"w/{s.tag}_base.png"), cv2.imread(f"w/{s.tag}_net.png", -1)
        s.st = Stage(s.c, s.w, s.h, spp, WHO, os.environ.get("SUB", "1") == "1")

    def load(s, g):
        if g not in s.go:
            s.go[g] = pickle.load(open(f"w/go_{g}.pkl", "rb"))
        return s.go[g]

    def pose(s, q, t):
        i = int(np.clip(np.floor(t), 0, len(q["G"]) - 2))
        u = float(np.clip(t - i, 0, 1))
        P = q["P"]
        G = (
            q["G"][i]
            if u < 1e-3
            else (Ro.from_rotvec((Ro.from_matrix(q["G"][i + 1]) * Ro.from_matrix(q["G"][i]).inv()).as_rotvec() * u) * Ro.from_matrix(q["G"][i])).as_matrix()
        )
        return G, P[i] * (1 - u) + P[i + 1] * u, q["scale"], q["flip"]

    def mix(s, A, B, w):
        """وضعين لنفس اللاعب: ندمج دوران العظام ومكانها."""
        if A[3] != B[3]:
            return A if w < 0.5 else B
        ra, rb = Ro.from_matrix(A[0]), Ro.from_matrix(B[0])
        return (Ro.from_rotvec((rb * ra.inv()).as_rotvec() * w) * ra).as_matrix(), A[1] * (1 - w) + B[1] * w, A[2], A[3]

    def ballat(s, L, dt=0):
        X = [(ball_full(s.load(g), b - dt - s.load(g)["a"], HL, AL), w) for g, _, b, w in L]
        X = [(x, w) for x, w in X if x is not None]
        return None if not X else sum(x * w for x, w in X) / sum(w for _, w in X)

    def frame(s, L, path, tmp):
        PS = [[s.pose(s.load(g)["p"][p], t - s.load(g)["a"]) for p in range(4)] for g, t, _, _ in L]
        X, Y = s.ballat(L), s.ballat(L, 0.5)
        bl = pv = None
        if len(PS) > 1:
            PS[0] = [s.mix(a, b, L[1][3]) for a, b in zip(*PS)]
        if X is not None:
            d = (s.c["R"] @ X + s.c["t"])[2]
            bl = (pix(s.c, X[None])[0], max(0.040 * s.c["K"][0, 0] / d, 2.6 * s.h / 1080), -1 if X[1] < 0 else 1)
            pv = pix(s.c, Y[None])[0] if Y is not None else None
        key = [(g, round(t, 3)) for g, t, _, _ in L]
        st = s.st
        if getattr(s, "key", None) != key:
            s.got = Stage.frame(st, PS[0], tmp)
            s.key = key
        st.frame = lambda *_: s.got
        im = compose(s.base, s.net, st, PS[0], tmp, bl, pv)
        cv2.imwrite(path, im, [cv2.IMWRITE_JPEG_QUALITY, 96])


if __name__ == "__main__":
    k, spp, part, n = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    O = source()
    L = [int(x) for x in sys.argv[5:]] or [
        v for v in sorted(O) if os.environ.get("PART", "all") in ("all", "clip" if any(i <= v < j for i, j in CLIPS.values()) else "rest")
    ][part::n]
    os.makedirs("w/fr", exist_ok=True)
    m = Match(k, spp)
    t = time.time()
    c = 0
    r = int(len(L) * float(os.environ.get("ROT", "0")))
    L = L[r:] + L[:r]  # كل عامل يبدأ من مكان، والموجود ينترك
    for v in L:
        p = f"w/fr/{v:05d}.jpg"
        if os.path.exists(p) and len(sys.argv) <= 5:
            continue
        if any(not os.path.exists(f"w/go_{g}.pkl") for g, *_ in O[v]):
            continue
        m.frame(O[v], p, f"w/fr/_{os.getpid()}.png")
        c += 1
        if c % 50 == 0 or len(L) < 9:
            print(c, len(L), "%.2f ث/لقطة" % ((time.time() - t) / c), flush=True)
    print("DONE", part, flush=True)
