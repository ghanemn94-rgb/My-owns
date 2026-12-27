"""لقطات "المفروض": كل حركة محترف من قريب، يمين ويسار. python moves.py مقاس_عرض spp جزء عدد [اسم…]  الناتج w/mv/<اسم>/<رقم>.jpg و meta.json"""

import sys
from stage import *
from ball import ball_full

R_ = (3.9, -0.9, 1.2)
L_ = (-3.9, -0.9, 1.2)
MV = dict(
    forehand=(12588, 1, R_),
    backhand=(9778, 0, L_),
    overhead=(3561, 1, (3.9, -1.0, 1.25)),
    forehand_volley=(4931, 0, R_),
    backhand_volley=(10835, 1, L_),
    serve=(8712, 0, R_),
    lob=(3942, 0, L_),
    glass=(1022, 0, (3.9, -1.0, 1.2)),
    advance=(15067, None, None),
    together=(5260, None, None),
    hold=(14857, None, None),
)
JO = dict(knL="calf_l", knR="calf_r", anL="foot_l", anR="foot_r")


class Shot:
    def __init__(s, name, left, w, spp):
        s.F = F = pickle.load(open(f"w/go_m_{name}.pkl", "rb"))
        hit, p, off = MV[name]
        s.w, s.h = w, int(round(w * 562 / 1000))
        s.left = left
        s.swing = p is not None
        mir = np.array([-1, 1, 1.0]) if left else np.ones(3)
        s.mir = mir
        s.t0 = hit - F["a"]
        P = F["p"]
        if s.swing:
            q = P[p]
            S = np.array([-1, 1, 1.0]) if q["flip"] else 1
            s.p = p
            i = slice(max(0, s.t0 - 20), s.t0 + 16)
            o = np.median(q["P"][i, 0] * S, 0) * [1, 1, 0]
            x = next((x for x in q["hits"] if x["f"] == hit), None)
            s.t0 = x["t"]
            s.x = x
            c = (o + np.array(off)) * mir
            up = name == "overhead"
            at = (o + np.array([0, 0.3, 1.12 if up else 0.92])) * mir
            f = 31 if up else 34.5
            s.T = np.arange(4, 113) * 0.5 - 36
        else:
            s.p = 0
            c = np.array([0.0, -17.2, 5.4])
            at = np.array([0, -3.2, 0.3])
            f = 33
            s.T = np.arange(0, 106) * 1.0
        s.c = dict(look(c, at, f, s.w, s.h), clip=2.7 if s.swing and abs(c[0]) > 4.6 else 0.1)
        s.order = [s.p] + [k for k in range(4) if k != s.p]
        s.tag = f"mv_{name}{'_l' if left else ''}_{w}"
        plates(s.c, s.w, s.h, s.tag, 48)
        s.base, s.net = cv2.imread(f"w/{s.tag}_base.png"), cv2.imread(f"w/{s.tag}_net.png", -1)
        s.st = Stage(s.c, s.w, s.h, spp, [WHO[k] for k in s.order], True)
        d = bpy.data.lights.new("fill", "AREA")
        d.size = 3.5
        d.color = (1, 0.96, 0.92)
        L = bpy.data.objects.new("fill", d)
        bpy.context.collection.objects.link(L)
        D = at - c
        dist = np.linalg.norm(D)
        L.location = c - D / dist * 1.0 + np.array([0, 0, 1.6])
        L.rotation_euler = (Vector(at) - L.location).to_track_quat("-Z", "Y").to_euler()
        d.energy = 9.0 * (dist + 1) ** 2 if s.swing else 0

    def pose(s, q, t):
        n = len(q["G"])
        i = int(np.clip(np.floor(t), 1, n - 3))
        u = float(np.clip(t - i, 0, 1))
        P = q["P"]
        h = lambda a, b, c, d: 0.5 * ((2 * b) + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (-a + 3 * b - 3 * c + d) * u**3)
        G = Ro.from_matrix(q["G"][i])
        D = (Ro.from_matrix(q["G"][i + 1]) * G.inv()).as_rotvec()
        return (Ro.from_rotvec(D * u) * G).as_matrix(), h(P[i - 1], P[i], P[i + 1], P[i + 2]), q["scale"], q["flip"] != s.left

    def ball(s, t):
        X = ball_full(s.F, t, MAIN.index("hand_l"), MAIN.index("lowerarm_l"))
        return None if X is None else X * s.mir

    def frame(s, t, path, tmp):
        t = float(t + s.t0)
        X, Y = s.ball(t), s.ball(t - 0.25)
        bl = pv = None
        c = s.c
        PS = [s.pose(s.F["p"][k], t) for k in s.order]
        if X is not None:
            d = (c["R"] @ X + c["t"])[2]
            if d > 0.6:
                dm = (c["R"] @ (PS[0][1][0] * ([-1, 1, 1] if PS[0][3] else [1, 1, 1])) + c["t"])[2]
                hitting = s.swing and abs(t - s.t0) < 1.2
                bl = (
                    pix(c, X[None])[0],
                    max(0.033 * c["K"][0, 0] / d, 2.4 * s.h / 562),
                    -1 if d < dm + 0.05 or (hitting and s.x["side"] * 0 + 1 and d < dm + 0.6) else 1 if X[1] > -20 else 1,
                )
                pv = pix(c, Y[None])[0] if Y is not None and (c["R"] @ Y + c["t"])[2] > 0.6 else None
        im = compose(s.base, s.net, s.st, PS, tmp, bl, pv)
        cv2.imwrite(path, im, [cv2.IMWRITE_JPEG_QUALITY, 95])
        G, P, k, fl = PS[0]
        S = np.array([-1, 1, 1.0]) if fl else np.ones(3)
        o = {a: pix(c, (P[MAIN.index(b)] * S)[None])[0] for a, b in JO.items()}
        M = s.st.men[0].racket_at(G, P, k, fl)
        o["racket"] = pix(c, (M @ [0, 0, 0.2225, 1])[None, :3])[0]
        if bl is not None:
            o["ball"] = bl[0]
        if not s.swing:
            Q = PS[1][1][[MAIN.index("foot_l"), MAIN.index("foot_r")]].mean(0) * (np.array([-1, 1, 1.0]) if PS[1][3] else 1)
            A = P[[MAIN.index("foot_l"), MAIN.index("foot_r")]].mean(0) * S
            o = dict(me=pix(c, A[None])[0], mate=pix(c, Q[None])[0])
        return {a: [round(float(v[0]) * 1000 / s.w, 1), round(float(v[1]) * 1000 / s.w, 1)] for a, v in o.items()}


def ship():
    """اللقطات الجاهزة إلى web/static/moves، والعلامات إلى padel/benchmark/moves.json."""
    import subprocess
    from pathlib import Path

    R = Path(__file__).resolve().parents[2]
    O = R / "web/static/moves"
    J = R / "padel/benchmark/moves.json"
    SW = ["knL", "knR", "anL", "anR", "racket", "ball"]
    CT = ["me", "mate"]
    O.mkdir(exist_ok=True)
    out = dict(source=json.loads(J.read_text())["source"], fps=60, hit=68, marks=dict(swing=SW, court=CT), points={})
    for d in sorted(Path("w/mv").iterdir()):
        if not (d / "pt.json").exists():
            continue
        P = json.loads((d / "pt.json").read_text())
        N = len(P)
        k = CT if d.name in ("advance", "together", "hold") else SW
        if N < 106:
            print("ناقص", d.name, N)
            continue
        row = lambda q: None if any(q.get(j) is None for j in k if j != "ball") else [round(c) for j in k for c in (q.get(j) or [-99, -99])[:2]]
        out["points"][d.name] = [row(P[str(i)]) for i in range(N)]
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-framerate",
                "30" if k is CT else "60",
                "-i",
                str(d / "%03d.jpg"),
                "-c:v",
                "libx264",
                "-preset",
                "veryslow",
                "-crf",
                "24",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                "-an",
                str(O / f"{d.name}.mp4"),
            ],
            check=True,
        )
    J.write_text(json.dumps(out, separators=(",", ":")))


if __name__ == "__main__" and sys.argv[1:] == ["ship"]:
    ship()
elif __name__ == "__main__":
    w, spp, part, n = map(int, sys.argv[1:5])
    N = sys.argv[5:] or [a + b for a in MV for b in ("", "-l") if not (b and MV[a][1] is None)]
    C = {}
    for nm in N:
        nm, _, sel = nm.partition("@")
        s = Shot(nm.removesuffix("-l"), nm.endswith("-l"), w, spp)
        os.makedirs(f"w/mv/{nm}", exist_ok=True)
        idx = [int(x) for x in sel.split(",")] if sel else range(part, len(s.T), n)
        t = time.time()
        pj = f"w/mv/{nm}/pt.json"
        J = {int(a): b for a, b in json.load(open(pj)).items()} if os.path.exists(pj) and not sel else {}
        for i in idx:
            if i in J:
                continue
            J[i] = s.frame(s.T[i], f"w/mv/{nm}/{i:03d}.jpg", f"w/mv/_{part}{nm}.png")
            json.dump(J, open(pj, "w"))
        print("تم", nm, len(J), "%.2f ث/لقطة" % ((time.time() - t) / max(1, len(J))), flush=True)
