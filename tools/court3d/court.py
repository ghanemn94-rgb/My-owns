"""ملعب بادل بمقاساته الرسمية ومضرب ولاعبين، ببرنامج Blender. العالم بالمتر: x عرض، y طول (الشبكة عند صفر)، z فوق."""

import math, bpy, numpy as np
from mathutils import Matrix, Vector


def rgb(h, a=1):
    c = [int(h[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(q / 12.92 if q <= 0.04045 else ((q + 0.055) / 1.055) ** 2.4 for q in c) + (a,)


C = dict(
    turf="#76549F",
    out="#1C0C2A",
    line="#F7F3FF",
    ink="#1B0A24",
    net="#160A1E",
    hot="#DDF23F",
    lav="#BDA6E6",
    pale="#D9C9F3",
    steel="#2C1B3B",
    white="#F3EFFA",
    plum="#3A1B4D",
    deep="#6B45A8",
)


def fresh(w=1920, h=1080, spp=64, clear=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    import addon_utils

    addon_utils.enable("cycles", default_set=True)
    s.render.engine = "CYCLES"
    c = s.cycles
    c.device = "CPU"
    c.samples = spp
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.03
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = 5
    c.diffuse_bounces = 2
    c.glossy_bounces = 3
    c.transmission_bounces = 4
    c.transparent_max_bounces = 24
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 4
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    s.render.film_transparent = clear
    s.render.use_persistent_data = True
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA" if clear else "RGB"
    return s


def mat(name, color, rough=0.5, metal=0, spec=0.5, emit=0, alpha=1, coat=0, sss=0, sheen=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = rgb(color) if isinstance(color, str) else color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    b.inputs["Alpha"].default_value = alpha
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Sheen Weight"].default_value = sheen
    if emit:
        b.inputs["Emission Color"].default_value = rgb(color)
        b.inputs["Emission Strength"].default_value = emit
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (1, 0.35, 0.2)
        b.inputs["Subsurface Scale"].default_value = 0.012
    return m


def noise(m, scale, amount, bump=0, dist=0.01, detail=6, stretch=(1, 1, 1), coord="Object"):
    """لون مو سادة وملمس: حبيبات العشب أو القماش."""
    t = m.node_tree
    n = t.nodes
    l = t.links
    b = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    l.new(tc.outputs[coord], mp.inputs[0])
    l.new(mp.outputs[0], nz.inputs["Vector"])
    if amount:
        mx = n.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        mx.inputs[0].default_value = 1
        rm = n.new("ShaderNodeMapRange")
        rm.inputs[1].default_value = 0.3
        rm.inputs[2].default_value = 0.7
        rm.inputs[3].default_value = 1 - amount
        rm.inputs[4].default_value = 1 + amount * 0.6
        l.new(nz.outputs[0], rm.inputs[0])
        src = b.inputs["Base Color"]
        prev = src.links[0].from_socket if src.links else None
        if prev:
            l.new(prev, mx.inputs[6])
        else:
            mx.inputs[6].default_value = src.default_value
        l.new(rm.outputs[0], mx.inputs[7])
        l.new(mx.outputs[2], src)
    if bump:
        bp = n.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = dist
        prev = b.inputs["Normal"].links
        l.new(nz.outputs[0], bp.inputs["Height"])
        (l.new(prev[0].from_socket, bp.inputs["Normal"]) if prev else None)
        l.new(bp.outputs[0], b.inputs["Normal"])
    return m


def mesh(name, v, f, m, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(q) for q in v], [], [tuple(dict.fromkeys(int(i) for i in q)) for q in f])
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    if smooth:
        me.shade_smooth()
    return o


def boxes(name, B, m):
    """كل صندوق: (x0,y0,z0,x1,y1,z1). كلهم في مجسم واحد."""
    B = np.asarray(B, float)
    n = len(B)
    I = np.array([[0, 1, 2], [3, 1, 2], [3, 4, 2], [0, 4, 2], [0, 1, 5], [3, 1, 5], [3, 4, 5], [0, 4, 5]])
    V = B[:, I].reshape(-1, 3)
    Q = np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
    F = (np.arange(n)[:, None, None] * 8 + Q[None]).reshape(-1, 4)
    return mesh(name, V, F, m)


def glassy(name="glass"):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    n, l = t.nodes, t.links
    n.clear()
    o = n.new("ShaderNodeOutputMaterial")
    tr = n.new("ShaderNodeBsdfTransparent")
    tr.inputs[0].default_value = (0.93, 0.95, 0.97, 1)
    gl = n.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.02
    fr = n.new("ShaderNodeFresnel")
    fr.inputs[0].default_value = 1.45
    mx = n.new("ShaderNodeMixShader")
    ge = n.new("ShaderNodeNewGeometry")
    no = n.new("ShaderNodeMath")
    no.operation = "SUBTRACT"
    no.inputs[0].default_value = 1
    l.new(ge.outputs["Backfacing"], no.inputs[1])
    mu = n.new("ShaderNodeMath")
    mu.operation = "MULTIPLY"
    l.new(fr.outputs[0], mu.inputs[0])
    l.new(no.outputs[0], mu.inputs[1])
    l.new(mu.outputs[0], mx.inputs[0])
    l.new(tr.outputs[0], mx.inputs[1])
    l.new(gl.outputs[0], mx.inputs[2])
    l.new(mx.outputs[0], o.inputs[0])
    return m


def turf(m):
    noise(m, 900, 0.16, 0.25, 0.004, 3)
    noise(m, 1.6, 0.10, 0, 0, 4)
    return m


def court(near=True, net=True, walls=True, floor=True, catch=False, around=True):
    M = dict(
        turf=turf(mat("turf", C["turf"], 0.95, spec=0.08)),
        out=noise(mat("out", C["out"], 0.85, spec=0.2), 60, 0.2, 0.1),
        line=noise(mat("line", C["line"], 0.9, spec=0.15), 900, 0.08),
        steel=mat("steel", C["steel"], 0.38, 0.6),
        wire=mat("wire", "#3B2850", 0.45, 0.5),
        net=mat("net", C["net"], 0.8),
        tape=mat("tape", C["line"], 0.7),
        glass=glassy(),
        lamp=mat("lamp", "#FFF6E6", emit=26),
    )
    f = lambda x0, y0, x1, y1, z: (x0, y0, z - 0.002, x1, y1, z)
    if floor:
        o = boxes("floor", [(-5, -10, -0.05, 5, 10, 0)], M["turf"])
        o.is_shadow_catcher = catch
        if not catch:
            w = 0.025
            boxes(
                "lines",
                [f(-5, 6.95 - w, 5, 6.95 + w, 0.0042), f(-5, -6.95 - w, 5, -6.95 + w, 0.0042), f(-w, 0.0, w, 7.15, 0.003), f(-w, -7.15, w, 0.0, 0.003)],
                M["line"],
            )
            if around:
                boxes("ground", [(-60, -60, -0.12, 60, 90, -0.055)], M["out"])
    if walls:
        P, G, Wr = [], [], []
        r = 0.035

        def post(x, y, h):
            P.append((x - r, y - r, 0, x + r, y + r, h))

        def rail(x0, y0, x1, y1, z):
            P.append((min(x0, x1) - r * 0.7, min(y0, y1) - r * 0.7, z - r * 0.7, max(x0, x1) + r * 0.7, max(y0, y1) + r * 0.7, z + r * 0.7))

        def wires(x0, y0, x1, y1, z0, z1, g=0.055, t=0.0018):
            L = max(abs(x1 - x0), abs(y1 - y0))
            n = int(L / g)
            for i in range(n + 1):
                x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
                Wr.append((x - t, y - t, z0, x + t, y + t, z1))
            for z in np.arange(z0, z1 + 1e-6, g):
                Wr.append((min(x0, x1) - t, min(y0, y1) - t, z - t, max(x0, x1) + t, max(y0, y1) + t, z + t))

        for e in (1, -1) if near else (1,):
            y = e * 10.02
            for x in (-5.02, -3, -1, 1, 3, 5.02):
                post(x, y + e * 0.03, 4)
            G += [(a + 0.02, y - 0.006, 0.02, a + 1.98, y + 0.006, 3) for a in (-5, -3, -1, 1, 3)]
            wires(-5, y, 5, y, 3.03, 4)
            rail(-5, y, 5, y, 3.02)
            rail(-5, y, 5, y, 4)
        for x in (-5.02, 5.02):
            for e in (1, -1) if near else (1, -1):
                if not near and e == -1:
                    pass
                ya, yb, yc = e * 10, e * 8, e * 6
                q = lambda a, b, h: (x - 0.006, min(a, b) + 0.02, 0.02, x + 0.006, max(a, b) - 0.02, h)
                G += [q(ya, yb, 3), q(yb, yc, 2)]
                wires(x, yb, x, yc, 2.03, 3) if 0 else None
                for y, h in ((yb, 4), (yc, 3), (e * 4, 3), (e * 2, 3), (e * 0.9, 3)):
                    post(x, y, h)
                wires(x, ya, x, yb, 3.03, 4)
                rail(x, ya, x, yb, 4)
                rail(x, ya, x, yb, 3.02)
                wires(x, yb, x, yc, 2.03, 3)
                rail(x, yb, x, yc, 2.02)
                rail(x, yb, x, e * 0.9, 3)
                wires(x, yc, x, e * 0.9, 0.03, 3)
        boxes("posts", P, M["steel"])
        boxes("glass", G, M["glass"])
        boxes("fence", Wr, M["wire"])
    if net:
        netting(M)
    return M


def netting(M):
    h = lambda x: 0.88 + 0.04 * (abs(x) / 5) ** 2
    W = []
    g = 0.045
    t = 0.0013
    for x in np.arange(-4.95, 4.96, g):
        W.append((x - t, -t, 0.02, x + t, t, h(x) - 0.05))
    for k in range(19):
        z = 0.03 + k * g
        for a in np.arange(-5, 5, 0.5):
            W.append((a, -t, z - t, a + 0.5, t, z + t)) if z < h(a) - 0.05 else None
    boxes("net", W, M["net"])
    X = np.linspace(-5, 5, 41)
    V, F = [], []
    for x in X:
        for z, y in ((h(x) - 0.055, -0.009), (h(x) - 0.055, 0.009), (h(x), 0.009), (h(x), -0.009)):
            V.append((x, y, z))
    for i in range(len(X) - 1):
        for k in range(4):
            F.append((i * 4 + k, i * 4 + (k + 1) % 4, (i + 1) * 4 + (k + 1) % 4, (i + 1) * 4 + k))
    mesh("tape", V, F, M["tape"])
    boxes("strap", [(-0.025, -0.008, 0, 0.025, 0.008, 0.88)], M["tape"])
    boxes("netposts", [(-5.0, -0.04, 0, -4.94, 0.04, 0.95), (4.94, -0.04, 0, 5.0, 0.04, 0.95)], M["steel"])


def lights(power=1.0, world="#2B1038", amb=0.6, lamps=True, M=None):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = rgb(world)
    w.node_tree.nodes["Background"].inputs[1].default_value = amb
    for x in (-6.2, 6.2):
        for y in (-7, 7):
            d = bpy.data.lights.new("l", "AREA")
            d.energy = 1500 * power
            d.size = 0.9
            d.size_y = 0.5
            d.shape = "RECTANGLE"
            d.color = (1, 0.965, 0.90)
            o = bpy.data.objects.new("l", d)
            bpy.context.collection.objects.link(o)
            o.location = (x, y, 7.2)
            o.rotation_euler = (Vector((0 - x * 0.1, y * 0.35, 0)) - o.location).to_track_quat("-Z", "Y").to_euler()
            if lamps and M:
                boxes("mast", [(x - 0.05, y - 0.05, 0, x + 0.05, y + 0.05, 7.1)], M["steel"])
                b = boxes("lampbox", [(-0.42, -0.2, -0.03, 0.42, 0.2, 0.03)], M["lamp"])
                b.location = (x, y, 7.27)
                b.rotation_euler = o.rotation_euler
                b.visible_shadow = False


def cam(loc, look=None, f=35, K=None, R=None, dof=None, fstop=2.8, sensor=36):
    d = bpy.data.cameras.new("c")
    o = bpy.data.objects.new("c", d)
    bpy.context.collection.objects.link(o)
    s = bpy.context.scene
    s.camera = o
    d.sensor_width = sensor
    d.sensor_fit = "HORIZONTAL"
    d.clip_end = 500
    if K is not None:
        d.lens = K[0, 0] / s.render.resolution_x * sensor
        m = np.eye(4)
        m[:3, :3] = (np.diag([1, -1, -1.0]) @ R).T
        m[:3, 3] = loc
        o.matrix_world = Matrix(m.tolist())
    else:
        d.lens = f
        o.location = loc
        o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if dof:
        d.dof.use_dof = True
        d.dof.focus_distance = dof
        d.dof.aperture_fstop = fstop
    return o


def venue(M, seed=3):
    """اللي حول الملعب: ملاعب ثانية بعيدة وكشافاتها، ومدرجات غامقة."""
    rnd = np.random.default_rng(seed)
    t2 = mat("turf2", C["turf"], 0.95)
    far = []
    L = []
    F = []
    P = []
    for cx, cy in ((-16, 4), (16, 4), (-16, 30), (0, 30), (16, 30), (-32, 18), (32, 18), (-32, -8), (32, -8), (-16, -22), (16, -22), (0, 56), (-20, 56), (20, 56)):
        far.append((cx - 5, cy - 10, -0.05, cx + 5, cy + 10, -0.004))
        w = 0.03
        for y in (-6.95, 6.95):
            L.append((cx - 5, cy + y - w, -0.004, cx + 5, cy + y + w, 0.0))
        L.append((cx - w, cy - 7, -0.004, cx + w, cy + 7, 0.0))
        L.append((cx - 5, cy - 0.02, 0.82, cx + 5, cy + 0.02, 0.88))
        for x in (-5, 5):
            for y in np.arange(-10, 10.1, 2):
                F.append((cx + x - 0.03, cy + y - 0.03, 0, cx + x + 0.03, cy + y + 0.03, 4 if abs(y) > 7.9 else 3))
            F.append((cx + x - 0.03, cy - 10, 2.97, cx + x + 0.03, cy + 10, 3.03))
        for y in (-10, 10):
            for x in np.arange(-5, 5.1, 2):
                F.append((cx + x - 0.03, cy + y - 0.03, 0, cx + x + 0.03, cy + y + 0.03, 4))
            F.append((cx - 5, cy + y - 0.03, 3.97, cx + 5, cy + y + 0.03, 4.03))
            F.append((cx - 5, cy + y - 0.03, 2.97, cx + 5, cy + y + 0.03, 3.03))
        for x in (-6.2, 6.2):
            for y in (-7, 7):
                F.append((cx + x - 0.05, cy + y - 0.05, 0, cx + x + 0.05, cy + y + 0.05, 7.2))
                P.append((cx + x - 0.4, cy + y - 0.1, 7.1, cx + x + 0.4, cy + y + 0.1, 7.32))
        d = bpy.data.lights.new("far", "AREA")
        d.energy = 420
        d.size = 7
        d.color = (1, 0.95, 0.9)
        o = bpy.data.objects.new("far", d)
        bpy.context.collection.objects.link(o)
        o.location = (cx, cy, 7)
        o.visible_camera = False
        o.visible_glossy = False
    boxes("far", far, t2)
    boxes("farl", L, M["line"])
    boxes("farf", F, M["steel"])
    boxes("farp", P, mat("lamp2", "#FFF3E0", emit=9))


def ball(loc, r=0.033):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=r, location=loc)
    o = bpy.context.object
    o.data.shade_smooth()
    m = noise(mat("ball", C["hot"], 0.95, sheen=1, spec=0.1), 700, 0.12, 0.5, 0.002, 3, coord="Object")
    o.data.materials.append(m)
    P = []
    for i in range(97):
        t = 2 * math.pi * i / 96
        q = Vector((math.cos(t) + 0.35 * math.cos(3 * t) * 0.0, 0, 0))
        a = 0.44
        x, y, z = a * 2 * math.cos(t) - a * 0.0, (1 - a) * 0, 0
        k = 0.75
        u = (k * math.cos(t) + (1 - k) * math.cos(3 * t), k * math.sin(t) - (1 - k) * math.sin(3 * t), 2 * math.sqrt(k * (1 - k)) * math.sin(2 * t))
        P.append(Vector(u) * r * 1.004)
    cu = bpy.data.curves.new("seam", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r * 0.035
    sp = cu.splines.new("POLY")
    sp.points.add(len(P) - 1)
    [setattr(sp.points[i], "co", (*p, 1)) for i, p in enumerate(P)]
    so = bpy.data.objects.new("seam", cu)
    bpy.context.collection.objects.link(so)
    so.parent = o
    cu.materials.append(mat("seam", "#F3EFFA", 0.9))
    return o


def racket(fine=True, color=None):
    """مضرب بادل واقف: الوجه على محور y، واليد تحت. الأصل عند نهاية اليد من فوق. 45.5 سم، وعرضه 26، وسمكه 3.8."""
    m = mat("face", color or C["lav"], 0.34, spec=0.5, coat=0.35)
    rim = mat("rim", C["ink"], 0.3, coat=0.6)
    gr = noise(mat("grip", "#F3EFFA", 0.85), 60, 0.1, 0.3, 0.002, stretch=(1, 1, 6))
    grp = bpy.data.objects.new("racket", None)
    bpy.context.collection.objects.link(grp)
    n = 96
    cy, a, b = 0.215, 0.130, 0.140
    out = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x, z = a * math.sin(t), cy + b * math.cos(t)
        if z < cy:
            x *= 1 - 0.0 * ((cy - z) / b) ** 2
        out.append((x, z))
    # عنق المضرب: ينزل من الوجه لليد
    low = [(x, z) for x, z in out if z > cy - b * 0.80]
    k = next(i for i in range(len(low)) if low[i][0] > 0 and low[i + 1][1] < low[i][1] and low[i + 1][0] < 0 or i == len(low) - 2) if 0 else None
    R = [(a * math.sin(t), cy + b * math.cos(t)) for t in np.linspace(0, 2.42, 60)]
    s = np.linspace(0, 1, 14)[1:]
    x0, z0 = R[-1]
    p1 = (x0 - 0.030, z0 - 0.024)
    nk = [((1 - q) ** 2 * x0 + 2 * q * (1 - q) * p1[0] + q * q * 0.0165, (1 - q) ** 2 * z0 + 2 * q * (1 - q) * p1[1] + q * q * 0.012) for q in s]
    right = R + nk
    outline = right + [(-x, z) for x, z in reversed(right[1:])]

    def curve(name, loops, ext, bev, mt):
        cu = bpy.data.curves.new(name, "CURVE")
        cu.dimensions = "2D"
        cu.fill_mode = "BOTH"
        cu.extrude = ext
        cu.bevel_depth = bev
        cu.bevel_resolution = 3 if fine else 1
        for L in loops:
            sp = cu.splines.new("POLY")
            sp.points.add(len(L) - 1)
            [setattr(sp.points[i], "co", (x, z, 0, 1)) for i, (x, z) in enumerate(L)]
            sp.use_cyclic_u = True
        cu.materials.append(mt)
        o = bpy.data.objects.new(name, cu)
        bpy.context.collection.objects.link(o)
        o.rotation_euler = (math.pi / 2, 0, 0)
        o.parent = grp
        return o

    circ = lambda x, z, r, k=20 if fine else 8: [(x + r * math.cos(2 * math.pi * i / k), z + r * math.sin(2 * math.pi * i / k)) for i in range(k)]
    holes = []
    g = 0.0235
    for j in range(-5, 6):
        for i in range(-5, 6):
            x, z = (i + (0.5 if j % 2 else 0)) * g, cy + 0.012 + j * g * 0.88
            if (x / a) ** 2 + ((z - cy) / b) ** 2 < 0.62 and not (abs(x) < 0.0):
                holes.append(circ(x, z, 0.0055))
    th = [(0, 0.098), (0.030, 0.080), (0.0245, 0.060), (0.0085, 0.036), (0, 0.032), (-0.0085, 0.036), (-0.0245, 0.060), (-0.030, 0.080)]

    def spl(P, k=6):
        P = np.array(P)
        n = len(P)
        o = []
        [
            o.append(
                tuple(
                    0.5
                    * (
                        (2 * P[i])
                        + (P[(i + 1) % n] - P[i - 1]) * t
                        + (2 * P[i - 1] - 5 * P[i] + 4 * P[(i + 1) % n] - P[(i + 2) % n]) * t * t
                        + (-P[i - 1] + 3 * P[i] - 3 * P[(i + 1) % n] + P[(i + 2) % n]) * t**3
                    )
                )
            )
            for i in range(n)
            for t in np.linspace(0, 1, k, endpoint=False)
        ]
        return o

    thr = spl(th)
    shrink = lambda L, d: [(x - d * nx, z - d * nz) for (x, z), (nx, nz) in zip(L, norm2(L))]
    curve("core", [shrink(outline, 0.004), thr] + holes, 0.0145, 0.0035, m)
    curve("frame", [outline, shrink(outline, 0.0125)], 0.0120, 0.0055, rim)
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.0162, depth=0.128, location=(0, 0, -0.052))
    h = bpy.context.object
    h.scale = (1, 0.88, 1)
    h.data.materials.append(gr)
    h.parent = grp
    h.data.shade_smooth()
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.0185, depth=0.016, location=(0, 0, -0.122))
    q = bpy.context.object
    q.data.materials.append(rim)
    q.parent = grp
    q.data.shade_smooth()
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.0178, depth=0.010, location=(0, 0, 0.012))
    q = bpy.context.object
    q.data.materials.append(rim)
    q.parent = grp
    q.data.shade_smooth()
    return grp


def norm2(L):
    L = np.array(L)
    d = np.roll(L, -1, 0) - np.roll(L, 1, 0)
    n = np.c_[-d[:, 1], d[:, 0]]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    c = L.mean(0)
    s = np.sign(((L - c) * n).sum(1).sum())
    return n * s


def shoot(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
