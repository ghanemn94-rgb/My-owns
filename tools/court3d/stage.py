"""يرسم اللاعبين والكرة فوق الملعب الثابت. الملعب مرة وحدة بجودة عالية، واللاعبين لكل لقطة."""

import sys, time, pickle, json, os
from court import *
from kit import *
import gear
from scipy.spatial.transform import Rotation as Ro

GRIP = math.radians(28)
HOLD = 0.0775
WHO = [
    dict(
        muscle=0.72,
        weight=0.52,
        race=dict(caucasian=0.45, african=0.3, asian=0.25),
        shirt="#F3EFFA",
        shorts="#26102F",
        skin="#B27F5C",
        hair="#120A0C",
        shoe="#8F6FD0",
        sock="#F3EFFA",
    ),
    dict(
        muscle=0.65,
        weight=0.62,
        race=dict(caucasian=0.6, african=0.2, asian=0.2),
        shirt="#7E57C2",
        shorts="#F1ECF8",
        skin="#C08D68",
        hair="#1A100E",
        shoe="#2A0F33",
        sock="#F3EFFA",
    ),
    dict(
        muscle=0.7,
        weight=0.45,
        race=dict(caucasian=0.5, african=0.2, asian=0.3),
        shirt="#2B1236",
        shorts="#2B1236",
        skin="#C4926E",
        hair="#1A100E",
        shoe="#F3EFFA",
        sock="#2B1236",
    ),
    dict(
        muscle=0.75,
        weight=0.5,
        race=dict(caucasian=0.3, african=0.5, asian=0.2),
        shirt="#2B1236",
        shorts="#F1ECF8",
        skin="#8A5C40",
        hair="#0D0708",
        shoe="#F3EFFA",
        sock="#F3EFFA",
    ),
]


class Man:
    def __init__(s, look, fine=True):
        s.B = body(height=1.80, muscle=look["muscle"], weight=look["weight"], race=look["race"])
        s.parts, s.rest = dress(s.B)
        s.obs = []
        for p in s.parts:
            n = p["name"]
            col = look.get(n)
            m = (
                mat(n, col, 0.52, sss=0.12, spec=0.35)
                if n == "skin"
                else mat(n, look["shirt"], 0.82, spec=0.15, sheen=0.35)
                if n == "shirt"
                else mat(n, look["shorts"], 0.78, spec=0.18, sheen=0.3)
                if n == "shorts"
                else mat(n, look["hair"], 0.62, spec=0.35)
                if n == "hair"
                else mat(n, "#EFE9E6", 0.2)
                if n == "eye"
                else mat(n, look["sock"], 0.9)
                if n == "sock"
                else mat(n, "#F3EFFA", 0.6)
                if n == "sole"
                else mat(n, look["shoe"], 0.45)
            )
            if n in ("shirt", "shorts"):
                noise(m, 7, 0.10, 0.55, 0.05, 3, (1, 1, 0.55), "UV" if 0 else "Object")
                noise(m, 420, 0.05, 0.2, 0.002, 2)
            if n == "skin":
                noise(m, 14, 0.08, 0.0)
                noise(m, 300, 0.05, 0.15, 0.0015, 2)
            if n == "hair":
                noise(m, 160, 0.5, 0.9, 0.01, 3, (1, 1, 0.25))
            o = mesh(n, p["v"], p["f"], m, True)
            if n in ("shirt", "shorts"):
                q = o.modifiers.new("t", "SOLIDIFY")
                q.thickness = 0.004
                q.offset = -1
            if n != "eye" and fine:
                q = o.modifiers.new("s", "SUBSURF")
                q.levels = q.render_levels = 1
            s.obs.append(o)
        ix = {b: i for i, b in enumerate(s.B["bones"])}
        h = s.B["head"]
        u = lambda v: v / np.linalg.norm(v)
        th = u(h[ix["index_01_r"]] - h[ix["pinky_01_r"]])
        fw = u(h[ix["middle_01_r"]] - h[ix["hand_r"]])
        palm = u(np.cross(fw, th))
        a = u(0.42 * fw + 0.9 * th)
        g = h[ix["hand_r"]] + 0.075 * fw + 0.02 * palm
        n = u(palm - np.dot(palm, a) * a)
        f_ = u(fw - np.dot(fw, a) * a)
        n = u(np.cos(GRIP) * n - np.sin(GRIP) * f_)
        s.hand = MAIN.index("hand_r")
        s.g = g
        s.M = np.stack([np.cross(n, a), n, a], -1)
        s.rk = gear.racket(fine)

    def verts(s, p, G, P, k, flip=False):
        v = skin(p, s.rest, G, P, k).astype(np.float32)
        return v * np.array([-1, 1, 1], np.float32) if flip else v

    def put(s, G, P, k, flip=False):
        for o, p in zip(s.obs, s.parts):
            o.data.vertices.foreach_set("co", skin(p, s.rest, G, P, k).astype(np.float32).ravel())
            o.data.update()
            o.scale = (-1 if flip else 1, 1, 1)
        s.rk.matrix_world = Matrix(s.racket_at(G, P, k, flip).tolist())

    def racket_at(s, G, P, k, flip=False):
        j = s.hand
        R = G[j] @ s.M
        o = (s.g - s.rest[j]) @ G[j].T * k + P[j] + R[:, 2] * HOLD
        if flip:
            S = np.array([-1.0, 1, 1])
            n, a = R[:, 1] * S, R[:, 2] * S
            R = np.stack([np.cross(n, a), n, a], -1)
            o = o * S
        M = np.eye(4)
        M[:3, :3] = R
        M[:3, 3] = o
        return M

    def show(s, on):
        for o in s.obs + list(s.rk.children):
            o.hide_render = not on


def border(s, box):
    r = s.render
    r.use_border = True
    r.use_crop_to_border = True
    W, H = r.resolution_x, r.resolution_y
    x0, y0, x1, y1 = box
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0 / W, x1 / W, 1 - y1 / H, 1 - y0 / H


def pix(c, X):
    q = np.asarray(X) @ c["R"].T + c["t"]
    q = q @ c["K"].T
    return q[..., :2] / q[..., 2:]


import cv2

LIGHT = [(x, y, 7.2) for x in (-6.2, 6.2) for y in (-7, 7)]
PX = 60
PAD = 1.0


def lamp(M):  # كم يوصل من كل كشاف لكل نقطة على الأرض
    ny, nx = int((20 + 2 * PAD) * PX), int((10 + 2 * PAD) * PX)
    X, Y = np.meshgrid((np.arange(nx) + 0.5) / PX - 5 - PAD, 10 + PAD - (np.arange(ny) + 0.5) / PX)
    E = []
    for x, y, z in LIGHT:
        aim = np.array([-x * 0.1, y * 0.35, 0]) - [x, y, z]
        aim /= np.linalg.norm(aim)
        d = np.stack([X - x, Y - y, np.full_like(X, -z)], -1)
        r = np.linalg.norm(d, axis=-1)
        E.append(np.maximum((d @ aim) / r, 0) * (z / r) / r**2)
    return np.array(E)


def shade(men, E, extra=(), amb=0.16):
    """ظل اللاعبين على الأرض من كل كشاف: قريب من الجسم حاد، وبعيد عنه ناعم."""
    ny, nx = E.shape[1:]
    tot = E.sum(0)
    tot = tot + amb * tot.mean()
    F = np.ones((ny, nx), np.float32)
    for li, (x, y, z) in enumerate(LIGHT):
        O = np.zeros((ny, nx), np.float32)
        for lo, hi, sg in ((0, 0.35, 0.010), (0.35, 1.0, 0.034), (1.0, 3.5, 0.075)):
            m = np.zeros((ny, nx), np.uint8)
            for V, Q in men:
                h = V[Q][:, :, 2].mean(1)
                q = Q[(h >= lo) & (h < hi)]
                if len(q):
                    k = z / np.maximum(z - V[:, 2], 0.5)
                    px = np.c_[(x + (V[:, 0] - x) * k + 5 + PAD) * PX, (10 + PAD - (y + (V[:, 1] - y) * k)) * PX]
                    [cv2.fillConvexPoly(m, p, 255, cv2.LINE_AA, 4) for p in (px[q] * 16).astype(np.int32)] if False else fill(m, (px[q] * 16).astype(np.int32))
            O = 1 - (1 - O) * (1 - cv2.GaussianBlur(m, (0, 0), sg * PX + 0.4).astype(np.float32) / 255)
        F -= O * (E[li] / tot)
    for x, y, z in extra:
        pass
    return np.clip(F, 0, 1)


def fill(m, P):
    for p in P:
        cv2.fillConvexPoly(m, p, 255, cv2.LINE_AA, 4)


def floorH(c):
    A = np.array([[1 / PX, 0, -5 - PAD + 0.5 / PX], [0, -1 / PX, 10 + PAD - 0.5 / PX], [0, 0, 1]])
    P = c["K"] @ np.c_[c["R"][:, 0], c["R"][:, 1], c["t"]]
    return P @ A


class Stage:
    """مشهد اللاعبين: الأرض ما تنشاف بس تعكس لونها عليهم."""

    def __init__(s, c, w=1920, h=1080, spp=16, who=WHO, sub=True, fine=False):
        s.c, s.w, s.h = c, w, h
        s.s = fresh(w, h, spp, True)
        q = s.s.cycles
        q.adaptive_threshold = 0.05
        q.max_bounces = 2
        q.diffuse_bounces = 1
        q.glossy_bounces = 1
        q.denoising_prefilter = "FAST"
        M = court(near=False, net=False, walls=False, floor=False)
        o = boxes("f", [(-5, -10, -0.05, 5, 10, 0)], mat("t", C["turf"], 0.95))
        o.visible_camera = False
        o.visible_shadow = False
        lights(M=M, lamps=False)
        cam(c["c"], K=c["K"], R=c["R"])
        s.men = [Man(x, sub) for x in who]
        s.E = lamp(M)
        s.FH = floorH(c)

    def frame(s, poses, path):
        """poses: لكل لاعب (G,P,k) أو None. يرجع صورة اللاعبين، وظلهم، ومكان القريبين."""
        V = []
        pts = []
        for m, p in zip(s.men, poses):
            m.show(p is not None)
            if p is None:
                V.append(None)
                continue
            m.put(*p)
            vs = [(m.verts(q, *p), q["f"]) for q in m.parts if q["name"] not in ("eye", "hair")]
            n = 0
            A, B = [], []
            for v, f in vs:
                A.append(v)
                B.append(f + n)
                n += len(v)
            T = np.array(m.rk.matrix_world)
            a = np.linspace(0, 2 * np.pi, 24, endpoint=False)
            D = np.c_[0.13 * np.sin(a), np.zeros(24), 0.205 + 0.125 * np.cos(a), np.ones(24)] @ T.T
            g = np.array([[-0.016, 0, -0.12, 1], [0.016, 0, -0.12, 1], [0.016, 0, 0.08, 1], [-0.016, 0, 0.08, 1]]) @ T.T
            A += [D[:, :3], g[:, :3]]
            B += [np.array([[n, n + i, n + i + 1, n + i + 1] for i in range(1, 23)]), np.array([[0, 1, 2, 3]]) + n + 24]
            V.append((np.concatenate(A), np.concatenate(B)))
            pts.append(pix(s.c, V[-1][0]))
        q = np.concatenate(pts)
        b = [int(max(0, q[:, 0].min() - 8)), int(max(0, q[:, 1].min() - 8)), int(min(s.w, q[:, 0].max() + 9)), int(min(s.h, q[:, 1].max() + 9))]
        border(s.s, b)
        shoot(path)
        im = cv2.imread(str(path), -1)
        full = np.zeros((s.h, s.w, 4), np.uint8)
        full[b[1] : b[1] + im.shape[0], b[0] : b[0] + im.shape[1]] = im
        F = cv2.warpPerspective(shade([v for v in V if v], s.E), s.FH, (s.w, s.h), flags=cv2.INTER_LINEAR, borderValue=1.0)
        return full, F, V

    def near(s, V):
        m = np.zeros((s.h, s.w), np.uint8)
        for v in V:
            if v and v[0][:, 1].mean() < 0:
                fill(m, (pix(s.c, v[0])[v[1]] * 16).astype(np.int32))
        return cv2.dilate(m, np.ones((3, 3), np.uint8))


def over(a, b, m=None):
    k = b[..., 3:].astype(np.float32) / 255
    k = k * (m[..., None] if m is not None else 1)
    return a * (1 - k) + b[..., :3] * k


def put_ball(im, xy, r, prev=None, col=(63, 242, 221)):
    """كرة مع أثر حركة خفيف."""
    k = max(8, int(np.linalg.norm(xy - prev) * 0.5 / max(r * 0.5, 1)) + 2) if prev is not None else 1
    S = 1 << 4
    P = [xy] if prev is None else [xy + (prev - xy) * t for t in np.linspace(0.5, 0, k)]
    acc = np.zeros(im.shape[:2], np.float32)
    sh = np.zeros_like(acc)
    for p in P:
        m = np.zeros(im.shape[:2], np.uint8)
        cv2.circle(m, tuple(int(v * S) for v in p), int(r * S), 255, -1, cv2.LINE_AA, 4)
        acc += m / 255.0 / len(P)
    m = np.zeros(im.shape[:2], np.uint8)
    cv2.circle(m, tuple(int(v * S) for v in xy + [r * 0.12, r * 0.3]), int(r * 0.8 * S), 255, -1, cv2.LINE_AA, 4)
    dark = cv2.GaussianBlur(m, (0, 0), max(0.6, r * 0.35)) / 255.0
    c = np.array(col, np.float32)
    acc = np.clip(acc * 1.25, 0, 1)[..., None]
    return im * (1 - acc) + (c * (1 - 0.32 * dark[..., None])) * acc


def compose(base, net, st, poses, path, ball=None, prev=None):
    im, sh, V = st.frame(poses, path)
    b = base.astype(np.float32) * (sh[..., None] ** 0.55)
    n = st.near(V)[..., None] / 255.0
    far = over(b, im, 1 - n[..., 0])
    far = over(far, net)
    if ball is not None and ball[2] >= 0:
        far = put_ball(far, ball[0], ball[1], prev)
    o = over(far, im, n[..., 0])
    if ball is not None and ball[2] < 0:
        o = put_ball(o, ball[0], ball[1], prev)
    return np.clip(o, 0, 255).astype(np.uint8)


def look(c, at, f, w, h):
    c, at = np.array(c, float), np.array(at, float)
    z = at - c
    z /= np.linalg.norm(z)
    x = np.cross(z, [0, 0, 1])
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    R = np.stack([x, y, z])
    return dict(K=np.array([[f * w / 36, 0, w / 2], [0, f * w / 36, h / 2], [0, 0, 1.0]]), R=R, t=-R @ c, c=c)


def glow(p, q, k=1.0):
    im = cv2.imread(p).astype(np.float32)
    h = im.shape[0]
    b = np.clip(im.min(2) - 215, 0, 40)[..., None] / 40 * im
    g = sum(w * cv2.GaussianBlur(b, (0, 0), h * s) for w, s in ((0.55, 0.006), (0.5, 0.02), (0.6, 0.06)))
    o = 255 - (255 - im) * (255 - np.clip(g * k, 0, 255)) / 255
    o += np.random.default_rng(0).normal(0, 1.1, o.shape[:2])[..., None]
    cv2.imwrite(q, np.clip(o, 0, 255).astype(np.uint8))


def setcam(c):
    return cam(c["c"], K=c["K"], R=c["R"])


def plates(c, w, h, tag, spp=128):
    if os.path.exists(f"w/{tag}_net.png"):
        return
    t = time.time()
    fresh(w, h, spp)
    M = court(near=False, net=False)
    venue(M)
    lights(M=M)
    gear.logos()
    setcam(c)
    bpy.context.scene.camera.data.clip_start = c.get("clip", 0.1)
    shoot(f"w/{tag}_base.png")
    fresh(w, h, 64, True)
    M = court(near=False, net=True, walls=False, floor=False)
    lights(M=M, lamps=False)
    setcam(c)
    bpy.context.scene.cycles.use_denoising = False
    shoot(f"w/{tag}_net.png")
    print("plate", round(time.time() - t), flush=True)
