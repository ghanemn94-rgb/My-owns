"""صور الموقع من نفس الملعب. python pictures.py اسم مقاس(1=كامل) spp"""

import sys
from stage import *
import gear


def light(p, to, e, s, col=(1, 0.96, 0.92)):
    d = bpy.data.lights.new("k", "AREA")
    d.energy = e
    d.size = s
    d.color = col
    o = bpy.data.objects.new("k", d)
    bpy.context.collection.objects.link(o)
    o.location = p
    o.rotation_euler = (Vector(to) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
    o.visible_camera = False
    o.visible_glossy = False
    o.visible_transmission = False
    return o


def scene(w, h, spp, K, near=False, dof=None, fstop=2.8, logos=True):
    fresh(w, h, spp)
    M = court(near=near, net=True)
    venue(M)
    lights(M=M)
    if logos:
        gear.logos(glass=logos != 2, floor=logos != 3)  # 3: الكتابة على الأرض تنغطي بكلام الصفحة، فنكتفي بالزجاج
    cam(K["c"], K=K["K"], R=K["R"], dof=dof, fstop=fstop)
    return M


def shoot_(n, k):
    shoot(f"w/site_{n}_raw.png")
    glow(f"w/site_{n}_raw.png", f"w/site_{n}.png", k)


def grass(x0, y0, x1, y1, white=(), n=30000, kids=8, h=0.0065):
    """عشب صناعي قصير قدام الكاميرا. white: مستطيلات الخطوط البيضاء."""

    def patch(name, boxes_, col, k):
        v, f = [], []
        for a, b, c, d in boxes_:
            i = len(v)
            v += [(a, b, 0.0035), (c, b, 0.0035), (c, d, 0.0035), (a, d, 0.0035)]
            f.append((i, i + 1, i + 2, i + 3))
        m = mat(name, col, 0.8, spec=0.1)
        noise(m, 9, 0.10, 0, 0.01, 3, (1, 1, 1))
        o = mesh(name, v, f, m)
        bpy.context.view_layer.objects.active = o
        q = o.modifiers.new("g", "PARTICLE_SYSTEM")
        p = o.particle_systems[0].settings
        o.particle_systems[0].seed = 3
        area = sum((c - a) * (d - b) for a, b, c, d in boxes_)
        p.type = "HAIR"
        p.count = int(n * area * k)
        p.hair_length = h
        p.hair_step = 3
        p.use_advanced_hair = True
        p.brownian_factor = 0.0035
        p.factor_random = 0.004
        p.length_random = 0.35
        p.child_type = "INTERPOLATED"
        p.rendered_child_count = kids
        p.child_percent = 1
        p.child_length = 1
        p.root_radius = 0.55
        p.tip_radius = 0.12
        p.radius_scale = 0.0011
        p.material = 1
        p.clump_factor = 0.25
        p.roughness_2 = 0.004
        p.roughness_endpoint = 0.004

    Y = [(x0, y0, x1, y1)]
    for a, b, c, d in white:
        Y = [r for q in Y for r in ((q[0], q[1], a, q[3]), (c, q[1], q[2], q[3])) if r[2] > r[0]]
    patch("gr", Y, "#CBB4EE", 1)
    if white:
        patch("gw", white, "#FFFFFF", 1.2)


def phone(M, at, face):
    """جوال أفقي على حامل ثلاثي، وشاشته تعرض الملعب."""
    x, y, z = at
    b = boxes("ph", [(-0.079, -0.0045, -0.038, 0.079, 0.0045, 0.038)], mat("ph", "#120818", 0.3, coat=0.5))
    b.location = at
    q = b.modifiers.new("b", "BEVEL")
    q.width = 0.006
    q.segments = 4
    s = mesh(
        "scr",
        [(-0.072, -0.0052, -0.0335), (0.072, -0.0052, -0.0335), (0.072, -0.0052, 0.0335), (-0.072, -0.0052, 0.0335)],
        [(0, 1, 2, 3)],
        None or mat("scr", "#000000", 0.3),
    )
    s.location = at
    u = s.data.uv_layers.new(name="UVMap")
    [setattr(u.data[i], "uv", c) for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)))]
    m = s.data.materials[0]
    N = m.node_tree.nodes
    L = m.node_tree.links
    t = N.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.abspath(face))
    b_ = next(n for n in N if n.type == "BSDF_PRINCIPLED")
    L.new(t.outputs[0], b_.inputs["Emission Color"])
    b_.inputs["Emission Strength"].default_value = 1.0
    b_.inputs["Base Color"].default_value = (0, 0, 0, 1)
    k = mat("tri", "#1A0F24", 0.4, coat=0.3)
    boxes(
        "cl",
        [
            (x - 0.022, y - 0.012, z - 0.058, x + 0.022, y + 0.012, z - 0.036),
            (x - 0.013, y - 0.013, z - 0.40, x + 0.013, y + 0.013, z - 0.055),
            (x - 0.02, y - 0.02, z - 0.46, x + 0.02, y + 0.02, z - 0.40),
        ],
        k,
    )
    for i in range(3):
        a = math.radians(90 + 120 * i + 0)
        p = Vector((x, y, z - 0.43))
        e = Vector((x + 0.38 * math.cos(a), y + 0.38 * math.sin(a), 0))
        d = e - p
        bpy.ops.mesh.primitive_cylinder_add(radius=0.0105, depth=d.length, location=(p + e) / 2, rotation=d.to_track_quat("Z", "Y").to_euler())
        bpy.context.object.data.materials.append(k)
        bpy.context.object.data.shade_smooth()


BACK = dict(
    b1=((1024, 1152), (0.9, -8.9, 1.55), (-0.6, 10), 50, 0.50, 1.6, 1.6),
    b2=((768, 1392), (0.7, -9.0, 1.5), (-0.5, 10), 40, 0.42, 2.2, 2.4),
    b3=((1408, 832), (-1.5, -9.2, 1.5), (1.2, 6), 27, 0.40, 2.6, 2.8),
)
if __name__ == "__main__":
    n, k, spp = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
    t = time.time()
    S = lambda w, h: (int(w * k), int(h * k))
    if n == "court":
        w, h = S(1080, 1828)
        scene(w, h, spp, look((0, -12.9, 3.55), (0, -1.5, 2.35), 30, w, h), logos=3)
        b = ball((1.35, -7.35, 0.033))
        b.rotation_euler = (0.4, 0.3, 0.5)
    if n == "court-wide":
        w, h = S(1920, 1134)
        scene(w, h, spp, look((0, -14.6, 3.0), (0, -1.0, 1.35), 25, w, h), logos=3)
        b = ball((2.6, -9.3, 0.033))
        b.rotation_euler = (0.4, 0.3, 0.5)
    if n == "racket":
        w, h = S(1152, 896)
        X = 0.62
        K = look((X + 0.52, -1.62, 0.40), (X + 0.07, -0.05, 0.245), 58, w, h)
        M = scene(w, h, spp, K, dof=1.62, fstop=3.2, logos=False)
        g = gear.racket(True)
        [bpy.data.objects.remove(q, do_unlink=True) for q in list(g.children) if q.name.startswith("cord")]
        a = math.radians(11)
        g.location = (X, -0.118 + 0.1228 * math.sin(a), 0.1228 * math.cos(a) + 0.001)
        g.rotation_euler = (-a, 0, math.radians(6))
        b = ball((X + 0.215, -0.17, 0.033))
        b.rotation_euler = (0.4, 0.3, 0.9)
        light((X - 0.9, -1.5, 1.3), (X, 0, 0.2), 4.2, 0.5)
        light((X + 1.0, -0.5, 0.8), (X, 0, 0.25), 2.4, 0.4, (0.8, 0.7, 1))
    if n == "wall":
        w, h = S(1152, 896)
        K = look((2.7, 4.3, 1.15), (0.17, 10, 1.60), 29, w, h)
        M = scene(w, h, spp, K, dof=2.4, fstop=6.3, logos=3)
        p = np.array(K["c"]) + K["R"].T @ (np.linalg.inv(K["K"]) @ [0.29 * w, 0.22 * h, 1]) * 1.45
        b = ball(tuple(p), 0.033)
        b.rotation_euler = (0.4, 0.3, 0.5)
        light((p[0] + 0.9, p[1] - 0.9, p[2] + 1.0), tuple(p), 5, 0.5)  # الشعار بين العنوان والرقم، والكرة فوق يسار
    if n == "film":
        w, h = S(896, 1152)
        K = look((0.30, -11.62, 1.66), (-0.02, -7.0, 0.55), 29, w, h)
        M = scene(w, h, spp, K, near=True, dof=0.80, fstop=8)
        phone(M, (0.14, -10.86, 1.50), "w/screen.png")
        light((-0.8, -11.9, 2.4), (0.14, -10.86, 1.3), 5, 0.6)
    # الملعب ورا الكوتش: الكاميرا بارتفاع ذقنه، وخط الأفق في نفس مكانه بالصورة
    if n in BACK:
        (w, h), c, to, f, hz, d, fs = BACK[n]
        w, h = S(w, h)
        p = math.atan((0.5 - hz) * h / (f * w / 36))
        D = math.dist(c[:2], to)
        scene(w, h, spp, look(c, (*to, c[2] - D * math.tan(p)), f, w, h), dof=d, fstop=fs, logos=1 if n == "b3" else 2)
    shoot_(n, 0.9)
    print("تم", n, w, h, round(time.time() - t), flush=True)
