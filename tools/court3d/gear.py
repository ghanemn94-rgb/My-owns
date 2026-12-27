"""مضرب بادل بمقاسات الاتحاد الدولي: 45.5 سم طول، 26 عرض، 3.8 سماكة، وخروم 11.5 ملم. وشعار Grow padel عليه وعلى الملعب."""

from court import *
import bmesh
from place import HOME

ART = str(HOME / "art") + "/"
TOP = 0.330


def cat(P, k=8, closed=True):  # منحنى ناعم يمر بالنقاط
    P = np.array(P, float)
    n = len(P)
    o = []
    for i in range(n if closed else n - 1):
        a, b, c, d = (P[(i + j) % n] if closed else P[min(max(i + j, 0), n - 1)] for j in (-1, 0, 1, 2))
        for t in np.linspace(0, 1, k, endpoint=False):
            o.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t**3))
    return o if closed else o + [P[-1]]


RIGHT = [
    (0, 0.330),
    (0.034, 0.3265),
    (0.066, 0.3145),
    (0.095, 0.2925),
    (0.117, 0.2605),
    (0.1285, 0.222),
    (0.1275, 0.184),
    (0.1145, 0.1475),
    (0.0925, 0.1145),
    (0.0695, 0.0865),
    (0.0495, 0.0620),
    (0.0345, 0.0390),
    (0.0258, 0.0190),
    (0.0212, 0.0050),
    (0.0185, -0.0050),
    (0.0120, -0.0085),
    (0, -0.0090),
]


def outline(k=8):
    R = [(x * 0.988, z) for x, z in cat(RIGHT, k, False)]
    return [tuple(p) for p in R] + [(-x, z) for x, z in reversed(R[1:-1])]


def neck(L):
    return [p for p in L if p[1] > 0.008]


def inset(L, d):
    L = np.array(L)
    N = norm2(L)
    return [tuple(p) for p in L - N * d]


THROAT = [
    (0, 0.0900),
    (0.0170, 0.0885),
    (0.0275, 0.0825),
    (0.0268, 0.0735),
    (0.0170, 0.0560),
    (0.0080, 0.0400),
    (0, 0.0340),
    (-0.0080, 0.0400),
    (-0.0170, 0.0560),
    (-0.0268, 0.0735),
    (-0.0275, 0.0825),
    (-0.0170, 0.0885),
]


def holes():
    o = []
    gx, gz = 0.0232, 0.0205
    for j in range(-5, 6):
        for i in range(-5, 6):
            x, z = (i + (0.5 if j % 2 else 0)) * gx, 0.2225 + j * gz
            if abs(x / 0.0905) ** 2.2 + abs((z - 0.2225) / 0.0890) ** 2.2 <= 1.0:
                o.append((x, z))
    return o


def img(m, path, scale, shift, flip=True, rough=None):
    """صورة على الوجهين، ومقروءة من الوجهين."""
    t = m.node_tree
    n, l = t.nodes, t.links
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    sx = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Object"], sx.inputs[0])
    sn = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Normal"], sn.inputs[0])
    sg = n.new("ShaderNodeMath")
    sg.operation = "SIGN"
    l.new(sn.outputs[2], sg.inputs[0])
    mu = n.new("ShaderNodeMath")
    mu.operation = "MULTIPLY"
    l.new(sx.outputs[0], mu.inputs[0])
    if flip:
        l.new(sg.outputs[0], mu.inputs[1])
    else:
        mu.inputs[1].default_value = 1
    c = n.new("ShaderNodeCombineXYZ")
    l.new(mu.outputs[0], c.inputs[0])
    l.new(sx.outputs[1], c.inputs[1])
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (*scale, 1)
    mp.inputs["Location"].default_value = (*shift, 0)
    l.new(c.outputs[0], mp.inputs[0])
    im = n.new("ShaderNodeTexImage")
    im.image = bpy.data.images.load(path, check_existing=True)
    im.extension = "EXTEND"
    im.interpolation = "Smart"
    l.new(mp.outputs[0], im.inputs[0])
    return im


def plate(name, loops, half, bev, mt, k=3):
    loops = [inset(L, bev * (1 if i == 0 else -1)) for i, L in enumerate(loops)]
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude = half - bev
    cu.bevel_depth = bev
    cu.bevel_resolution = k
    for L in loops:
        sp = cu.splines.new("POLY")
        sp.points.add(len(L) - 1)
        [setattr(sp.points[i], "co", (x, z, 0, 1)) for i, (x, z) in enumerate(L)]
        sp.use_cyclic_u = True
    cu.materials.append(mt)
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    bpy.data.objects.remove(o)
    q = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(q)
    q.rotation_euler = (math.pi / 2, 0, 0)
    me.shade_smooth() if hasattr(me, "shade_smooth") else None
    me.attributes.new("sharp_face", "BOOLEAN", "FACE") if 0 else None
    return q


def crease(o, ang=32):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(ang))
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(o.data)
    bm.free()


sg = lambda v, k: math.copysign(abs(v) ** (2 / k), v)


def racket(fine=True, color=None):
    grp = bpy.data.objects.new("racket", None)
    bpy.context.collection.objects.link(grp)
    k = 8 if fine else 4
    O = outline(k)
    circ = lambda x, z, r, n=28 if fine else 10: [(x + r * math.cos(2 * math.pi * i / n), z + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    T = [tuple(p) for p in cat(THROAT, k)]
    f = mat("face", "#A98BDD", 0.42, spec=0.45, coat=0.25)
    im = img(f, ART + ("face.png" if fine else "face-far.png"), (1 / 0.28, 1 / 0.36), (0.5, 0.01 / 0.36))
    f.node_tree.links.new(im.outputs[0], f.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    rim = mat("rim", "#1A0A22", 0.30, coat=0.7)
    band = mat("band", "#2A0F33", 0.55)
    gr = mat("grip", "#F1ECF8", 0.82, spec=0.2)
    dark = mat("dark", "#140819", 0.6)
    core = plate("core", [neck(inset(O, 0.0065)), inset(T, -0.0055)] + [circ(x, z, 0.00575) for x, z in holes()], 0.0182, 0.0008, f, 1)
    core.parent = grp
    crease(core)
    fr = plate("frame", [O, neck(inset(O, 0.0125))], 0.0190, 0.0050, rim, 4 if fine else 2)
    fr.parent = grp
    crease(fr, 50)
    th = plate("throat", [inset(T, -0.0072), T], 0.0188, 0.0032, rim, 3 if fine else 1)
    th.parent = grp
    crease(th, 50)
    # واقي الحافة من فوق
    R = [p for p in O if p[1] > 0.205]
    i0 = next(i for i, p in enumerate(O) if p[1] <= 0.205)
    A = O[:i0]
    B = [p for p in O[len(O) - i0 + 1 :]]
    arc = B + A
    N = np.array(arc)
    d = np.gradient(N, axis=0)
    nn = np.c_[-d[:, 1], d[:, 0]]
    nn /= np.linalg.norm(nn, axis=1, keepdims=True)
    nn *= np.sign((nn * (N - [0, 0.2])).sum(1, keepdims=True))
    loop = [tuple(p) for p in N + nn * 0.0016] + [tuple(p) for p in (N - nn * 0.0015)[::-1]]
    bp = plate("bump", [loop], 0.0128, 0.0012, band, 1)
    bp.parent = grp
    crease(bp, 50)
    # اليد: ثمانية أضلاع مدورة، ولفّة الشريط
    nz, na = (150, 32) if fine else (30, 12)
    L0 = 0.1245
    V = []
    F = []
    for i in range(nz):
        s = i / (nz - 1)
        z = 0.004 - s * L0
        w = (z / 0.0235) % 1
        lap = 0.0007 * (1 - w) ** 3 + 0.0003 * w
        taper = 1 + 0.10 * max(0, (s - 0.86) / 0.14) ** 2 - 0.03 * s
        for j in range(na):
            a = 2 * math.pi * j / na
            ww = ((z + 0.0235 * j / na) / 0.0235) % 1
            lap = 0.0010 * math.exp(-(((ww) / 0.16) ** 2)) + 0.0010 * math.exp(-(((1 - ww) / 0.05) ** 2))
            r = (0.0156 + lap) * taper * (1 + 0.018 * math.cos(8 * a))
            V.append((r * math.cos(a) * 1.03, r * math.sin(a) * 0.96, z))
    F = [(i * na + j, i * na + (j + 1) % na, (i + 1) * na + (j + 1) % na, (i + 1) * na + j) for i in range(nz - 1) for j in range(na)]
    h = mesh("gripm", V, F, gr, True)
    h.parent = grp
    if fine:
        noise(gr, 900, 0.06, 0.25, 0.0008, 3)

    def ring(z0, z1, r0, r1, mt, n=40 if fine else 12, bev=0.0015, ky=0.95, sq=2):
        P = [(r0 - bev, z0), (r0, z0 - bev), (r1, z1 + bev), (r1 - bev, z1)]
        V = [(0, 0, z0)] + [(r * sg(math.cos(2 * math.pi * j / n), sq), r * sg(math.sin(2 * math.pi * j / n), sq) * ky, z) for r, z in P for j in range(n)] + [(0, 0, z1)]
        F = (
            [(0, 1 + j, 1 + (j + 1) % n) for j in range(n)]
            + [(1 + i * n + j, 1 + (i + 1) * n + j, 1 + (i + 1) * n + (j + 1) % n, 1 + i * n + (j + 1) % n) for i in range(3) for j in range(n)]
            + [(1 + 4 * n, 1 + 3 * n + (j + 1) % n, 1 + 3 * n + j) for j in range(n)]
        )
        o = mesh("ring", V, F, mt, True)
        crease(o, 40)
        o.parent = grp
        return o

    ring(0.0105, -0.0120, 0.0236, 0.0196, dark, ky=0.79, sq=3.2, bev=0.0020)
    ring(-0.1172, -0.1228, 0.0186, 0.0178, dark, bev=0.0022)
    if fine:  # حبل المعصم
        cu = bpy.data.curves.new("cord", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = 0.0016
        cu.bevel_resolution = 3
        P = cat(
            [
                (0, 0, -0.120),
                (0.012, 0.004, -0.142),
                (0.026, 0.010, -0.178),
                (0.018, 0.014, -0.214),
                (-0.002, 0.012, -0.224),
                (-0.020, 0.008, -0.208),
                (-0.022, 0.004, -0.172),
                (-0.009, 0.000, -0.140),
            ],
            10,
        )
        sp = cu.splines.new("POLY")
        sp.points.add(len(P) - 1)
        [setattr(sp.points[i], "co", (*p, 1)) for i, p in enumerate(P)]
        sp.use_cyclic_u = True
        cu.materials.append(dark)
        o = bpy.data.objects.new("cord", cu)
        bpy.context.collection.objects.link(o)
        o.parent = grp
        o.name = "cord"
    return grp


def decal(name, path, p, right, up, w, rough=0.8, alpha=1, shade=True):
    """ملصق الشعار: على الأرض أو الزجاج."""
    r, u = Vector(right).normalized(), Vector(up).normalized()
    h = w * 503 / 2560
    p = Vector(p)
    V = [p - r * w / 2 - u * h / 2, p + r * w / 2 - u * h / 2, p + r * w / 2 + u * h / 2, p - r * w / 2 + u * h / 2]
    m = mat(name, "#FFFFFF", rough, spec=0.15)
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    im = t.nodes.new("ShaderNodeTexImage")
    im.image = bpy.data.images.load(path, check_existing=True)
    im.extension = "CLIP"
    uv = t.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    t.links.new(uv.outputs[0], im.inputs[0])
    t.links.new(im.outputs[0], b.inputs["Base Color"])
    mu = t.nodes.new("ShaderNodeMath")
    mu.operation = "MULTIPLY"
    mu.inputs[1].default_value = alpha
    t.links.new(im.outputs[1], mu.inputs[0])
    t.links.new(mu.outputs[0], b.inputs["Alpha"])
    o = mesh(name, [tuple(v) for v in V], [(0, 1, 2, 3)], m)
    uvl = o.data.uv_layers.new(name="UVMap")
    [setattr(uvl.data[i], "uv", q) for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)))]
    o.visible_shadow = shade
    return o


def logos(floor=True, glass=True, far=False):
    if floor:
        decal("lf", ART + "floor.png", (0, -8.42, 0.0045), (1, 0, 0), (0, 1, 0), 4.6, 0.95, 0.92)
    if far:
        decal("lf", ART + "floor.png", (0, 8.42, 0.0045), (1, 0, 0), (0, 1, 0), 4.6, 0.95, 0.92)
    if glass:
        decal("lg", ART + "glass.png", (0, 9.93, 2.30), (1, 0, 0), (0, 0, 1), 4.0, 0.4, 0.92)
