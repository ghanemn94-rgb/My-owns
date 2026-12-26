"""وجه الكوتش: صورة وحدة تتحرك مع الصوت. يشتغل داخل بيئة الاستوديو، على المعالج.

الحركة من Ditto والرسم من شبكات LivePortrait اللي داخله (ملفات ONNX، Apache 2.0). ما نستخدم أجزاء InsightFace اللي معه لأن رخصتها غير تجارية:
صورة الكوتش ثابتة، فمكان وجهه محفوظ عندنا في face.json وما نحتاج كاشف وجوه.
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import cv2
import numpy as np
import onnx
import onnxruntime as ort
import torch
import torch.nn.functional as F

sys.modules["openvino_telemetry"] = None      # ترسل إحصائيات استخدام لقوقل، وما نبيها
import openvino as ov  # noqa: E402

HERE = Path(__file__).parent
FPS, SEQ, LAP = 25, 80, 10
GET = [("digital-avatar/ditto-talkinghead", "e4a2f60328ee7c32af585ac4b3cce299e4c8e254", n) for n in [f"ditto_onnx/{n}.onnx" for n in ("appearance_extractor", "motion_extractor", "lmdm_v0.4_hubert", "stitch_network", "warp_network_ori", "decoder")] + ["ditto_pytorch/aux_models/hubert_streaming_fix_kv.onnx"]]
LIP, EYE = [6, 12, 14, 17, 19, 20], [11, 13, 15, 16, 18]
KEYS = (("scale", 1), ("pitch", 66), ("yaw", 66), ("roll", 66), ("t", 3), ("exp", 63))
N = "/dense_motion_network/"


def degree(v: np.ndarray) -> np.ndarray:
    """66 خانة احتمالات تصير زاوية."""
    p = np.exp(v - v.max(-1, keepdims=True))
    return (p / p.sum(-1, keepdims=True) * np.arange(66)).sum(-1) * 3 - 97.5


def points(kp: np.ndarray, pose: np.ndarray, exp: np.ndarray, t: np.ndarray, scale: float) -> np.ndarray:
    """نقاط الوجه بعد دوران الرأس والتعبير."""
    a, b, c = np.radians(pose)
    X = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    Y = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    Z = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    p = (kp @ (Z @ Y @ X).T + exp) * scale
    p[:, :2] += t[:2]
    return p.astype(np.float32)


class Face:
    def __init__(self, models: Path, threads: int = 4):
        torch.set_num_threads(threads)
        torch.set_grad_enabled(False)
        self.m, self.threads = models, threads
        o = ort.SessionOptions()
        o.intra_op_num_threads = threads
        self.run = lambda name, **k: ort.InferenceSession(str(models / name), o, providers=["CPUExecutionProvider"]).run(None, k)
        self.opts = o
        self.c = dict(np.load(HERE / "motion.npz"))
        self.at = json.loads((HERE / "face.json").read_text())
        self.photo = cv2.imread(str(HERE / self.at["photo"]))
        x, y, w = self.at["crop"]
        self.crop = self.photo[y:y + w, x:x + w]
        small = cv2.resize(self.crop, (256, 256), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32).transpose(2, 0, 1)[None] / 255
        d = dict(zip(("pitch", "yaw", "roll", "t", "exp", "scale", "kp"), self.run("ditto_onnx/motion_extractor.onnx", image=small)))
        self.kp, self.exp, self.t, self.scale = d["kp"].reshape(21, 3), d["exp"].reshape(21, 3), d["t"][0], float(d["scale"][0, 0])
        self.pose = np.array([degree(d[k])[0] for k in ("pitch", "yaw", "roll")])
        self.src = points(self.kp, self.pose, self.exp, self.t, self.scale)
        self.feature = self.run("ditto_onnx/appearance_extractor.onnx", image=small)[0]

    # ---- من الصوت إلى الحركة
    def hear(self, x: np.ndarray) -> np.ndarray:
        """خصائص الصوت لكل لقطة (16 كيلو)."""
        n, size = math.ceil(len(x) * FPS / 16000), 6480
        p = np.concatenate([np.zeros(size - 4480, np.float32), x.astype(np.float32), np.zeros(size, np.float32)])
        s = ort.InferenceSession(str(self.m / GET[-1][2]), self.opts, providers=["CPUExecutionProvider"])
        out = [s.run(None, {"input_values": p[i * 640:i * 640 + size][None]})[0][-14:-4].reshape(5, 2, 1024).mean(1) for i in range(0, n, 5)]
        return np.concatenate(out)[:n]

    def move(self, x: np.ndarray, seed: int = 0, steps: int = 25) -> np.ndarray:
        """حركة الرأس والوجه لكل لقطة، 265 رقم."""
        rng, c, h = np.random.default_rng(seed), self.c, self.hear(x)
        n = len(h)
        fixed = np.concatenate([c["eye_open"], c["eye_ball"], c["sc"]])
        cond = np.concatenate([h, c["emo"][np.arange(n) % len(c["emo"])], np.tile(fixed, (n, 1))], 1).astype(np.float32)
        b = np.arange(1001) / 1000 + 8e-3
        a = np.cos(b / (1 + 8e-3) * np.pi / 2) ** 2
        ac = np.cumprod(1 - np.clip(1 - a[1:] / a[:-1], 0, 0.999))
        T = np.linspace(-1, 999, steps + 1).astype(int)[::-1]
        net = ort.InferenceSession(str(self.m / "ditto_onnx/lmdm_v0.4_hubert.onnx"), self.opts, providers=["CPUExecutionProvider"])
        first, out = c["first"][None].astype(np.float32), None
        for i in range(0, n, SEQ - LAP):
            q = cond[i:i + SEQ]
            q = np.concatenate([q, np.repeat(q[-1:], SEQ - len(q), 0)])[None]
            f = first.copy()
            if out is not None:
                f[0, :202] = out[i - 1, :202]        # نكمل من وين وقف الرأس
            y = rng.standard_normal((1, SEQ, 265)).astype(np.float32)
            for t, u in zip(T[:-1], T[1:]):
                e, y0 = net.run(None, dict(x=y, cond_frame=f, cond=q, time_cond=np.array([t], np.int64)))
                if u < 0:
                    y = y0
                    break
                s = math.sqrt((1 - ac[t] / ac[u]) * (1 - ac[u]) / (1 - ac[t]))
                y = (y0 * math.sqrt(ac[u]) + math.sqrt(1 - ac[u] - s * s) * e + s * rng.standard_normal(y.shape)).astype(np.float32)
            if out is None:
                out = y[0]
            else:
                w = np.arange(LAP)[:, None] / LAP
                out = np.concatenate([out[:-LAP], out[-LAP:] * (1 - w) + y[0, :LAP] * w, y[0, LAP:]])
        out = out[:n]
        g = np.pad(out, ((1, 1), (0, 0)), "edge")
        out[:, :202] = ((g[:-2] + g[1:-1] + g[2:]) / 3)[:, :202]      # الرأس أهدى، والفم زي ما هو
        return np.clip(out, c["lo"], c["hi"])

    def pose_all(self, M: np.ndarray, quiet: np.ndarray, press: np.ndarray, seed: int = 0, calm: float = 0.8) -> np.ndarray:
        """نقاط الوجه لكل لقطة. quiet: لقطات السكوت (الفم مطبق)، press: كم تنطبق الشفايف للميم والباء."""
        i, V = 0, {}
        for k, w in KEYS:
            V[k], i = M[:, i:i + w], i + w
        ang = np.stack([degree(V[k]) for k in ("pitch", "yaw", "roll")], 1)
        ang = self.pose + calm * (ang - np.median(ang, 0))
        t = self.t + calm * (V["t"] - np.median(V["t"], 0))
        e = V["exp"].reshape(-1, 21, 3)
        rest = np.median(e[quiet] if quiet.sum() > 3 else e[:1], 0)
        lip = (e - rest)[:, LIP] * (1 - press)[:, None, None]
        rng, blink, b = random.Random(seed), np.zeros((len(M), 63)), self.c["blink"]
        k = rng.randint(30, 60)
        while k + len(b) < len(M):
            blink[k:k + len(b)] = b
            k += len(b) + rng.randint(55, 100)
        out = []
        for j in range(len(M)):
            x = self.exp.copy()
            x[LIP] += lip[j]
            x[EYE] += blink[j].reshape(21, 3)[EYE]
            dx, dy = 0.26 * (ang[j, 1] - self.pose[1]), 0.28 * (ang[j, 0] - self.pose[0])       # العين تبقى على الكاميرا والرأس يتحرك
            x[11, 0] += dx * (0.0007 if dx > 0 else 0.001)
            x[15, 0] += dx * (0.001 if dx > 0 else 0.0007)
            x[[11, 15], 1] -= dy * 0.001
            out.append(points(self.kp, ang[j], x, t[j], self.scale))
        s = ort.InferenceSession(str(self.m / "ditto_onnx/stitch_network.onnx"), self.opts, providers=["CPUExecutionProvider"])
        return np.concatenate([s.run(None, dict(kp_source=self.src[None], kp_driving=p[None]))[0] for p in out])

    # ---- الرسم
    def open(self) -> None:
        """يجهز الشبكات للرسم. أول مرة يقسمها ويحفظها، لأن OpenVINO ما يعرف grid_sample ثلاثي الأبعاد فنسويه بـtorch."""
        home = self.m / "cut-1"
        if not (home / "ok").exists():
            home.mkdir(exist_ok=True)
            _cut(self.m / "ditto_onnx/warp_network_ori.onnx", home)
            (home / "ok").touch()
        core = ov.Core()
        k = {"INFERENCE_PRECISION_HINT": "bf16" if "BF16" in core.get_property("CPU", "OPTIMIZATION_CAPABILITIES") else "f32", "INFERENCE_NUM_THREADS": self.threads, "NUM_STREAMS": 1}
        net = lambda p: core.compile_model(core.read_model(str(p)), "CPU", k).create_infer_request()
        self.flow, self.tail, self.paint = net(home / "flow.onnx"), net(home / "tail.onnx"), net(self.m / "ditto_onnx/decoder.onnx")
        g = lambda n: torch.linspace(-1, 1, n)
        z, y, x = torch.meshgrid(g(16), g(64), g(64), indexing="ij")
        self.grid = torch.stack([x, y, z], -1)[None]
        self.f = torch.from_numpy(self.feature)
        self.small = torch.from_numpy(ort.InferenceSession(str(home / "small.onnx"), self.opts, providers=["CPUExecutionProvider"]).run(None, dict(feature_3d=self.feature))[0])
        self.s = torch.from_numpy(self.src)
        self.heat = self._heat(self.s)

    def _heat(self, p: torch.Tensor) -> torch.Tensor:
        return torch.exp(-50 * ((self.grid - p.view(21, 1, 1, 1, 3)) ** 2).sum(-1))

    def frame(self, p: np.ndarray) -> np.ndarray:
        """لقطة وحدة 512×512 (BGR، من 0 إلى 255)."""
        d = torch.from_numpy(p)
        g = torch.cat([self.grid, self.grid - (d - self.s).view(21, 1, 1, 1, 3)])
        near = F.grid_sample(self.small, g, align_corners=False)
        h = self._heat(d) - self.heat
        x = torch.cat([torch.cat([torch.zeros_like(h[:1]), h])[:, None], near], 1).reshape(1, 110, 16, 64, 64)
        m, o = self.flow.infer([x.numpy()]).values()
        q = (g * torch.from_numpy(m)[0][..., None]).sum(0)[None]
        w = F.grid_sample(self.f, q, align_corners=False).numpy()
        y = self.paint.infer([self.tail.infer([w, o])[0]])[0][0]
        return np.clip(y[::-1].transpose(1, 2, 0) * 255, 0, 255)

    def film(self, M: np.ndarray, quiet: np.ndarray, press: np.ndarray, upto: int, out: Path, tick=lambda p: None, seed: int = 0) -> None:
        """يرسم اللقطات ويحفظها بحجم الوجه في الفيديو."""
        n = min(len(M), upto)
        P = self.pose_all(M, _fit(quiet, len(M)), _fit(press, len(M)), seed)
        self.open()
        size = self.at["size"]
        big = lambda im: cv2.resize(im, (size, size), interpolation=cv2.INTER_CUBIC)
        real = cv2.resize(self.crop, (size, size), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
        fine = (real - big(self.frame(self.src))) * self._skin(size)
        e = np.clip(np.minimum(np.arange(size), np.arange(size)[::-1]) / (0.05 * size), 0, 1)
        e = (e * e * (3 - 2 * e)).astype(np.float32)
        e = np.minimum(e[:, None], e[None])[..., None]       # أطراف اللقطة تذوب في الصورة الثابتة
        fixed = [k for k in range(21) if k not in LIP + EYE]
        px = lambda p: ((p[fixed, :2] + 1) / 2 * size).astype(np.float32)
        for i in range(n):
            # الشبكة تعطي 512 نقطة وتنعّم المسام والشعر. نرجّع التفاصيل من الصورة الأصلية، ونحركها مع الرأس
            A = cv2.estimateAffine2D(px(self.src), px(P[i]), method=cv2.LMEDS)[0]
            y = big(self.frame(P[i])) + cv2.warpAffine(fine, A, (size, size), flags=cv2.INTER_LINEAR)
            cv2.imwrite(str(out / f"{i:05d}.jpg"), np.clip(y * e + real * (1 - e), 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 94])
            if i % 10 == 9 or i + 1 == n:
                tick((i + 1) / n)

    def _skin(self, size: int) -> np.ndarray:
        """وين نرجّع التفاصيل: كل الصورة ما عدا العيون والفم، لأنها تتغير."""
        m = np.ones((size, size), np.float32)
        for x, y, a, b in self.at["moving"]:
            cv2.ellipse(m, (int(x * size), int(y * size)), (int(a * size), int(b * size)), 0, 0, 360, 0, -1)
        return cv2.GaussianBlur(m, (0, 0), size / 60)[..., None]


def _fit(v: np.ndarray, n: int) -> np.ndarray:
    return np.concatenate([v, np.repeat(v[-1:], max(0, n - len(v)))])[:n]


def _cut(warp: Path, home: Path) -> None:
    """يقسم شبكة الحركة عند grid_sample، ويحوّل آخر طبقة ثلاثية الأبعاد فيها لثنائية تعطي نفس الأرقام وأسرع بأكثر من 5 مرات."""
    from onnx import helper, numpy_helper as nh
    from onnx.utils import extract_model

    first = next(n for n in onnx.load(str(warp), load_external_data=False).graph.node if n.op_type == "GridSample")
    extract_model(str(warp), str(home / "small.onnx"), ["feature_3d"], [first.input[0]])
    extract_model(str(warp), str(home / "tail.onnx"), ["/GridSample_output_0", N + "Sigmoid_output_0"], ["out"])
    extract_model(str(warp), str(home / "flow.onnx"), [N + "Reshape_10_output_0"], [N + "Softmax_output_0", N + "Sigmoid_output_0"])
    m = onnx.load(str(home / "flow.onnx"))
    g = m.graph
    i, c = next((i, n) for i, n in enumerate(g.node) if n.output[0] == N + "mask/Conv_output_0")
    P = {t.name: t for t in g.initializer}
    W, b = nh.to_array(P[c.input[1]]), nh.to_array(P[c.input[2]])
    o, k = W.shape[:2]
    Z = np.zeros((o * 16, k * 16, 7, 7), np.float32)
    for e in range(16):
        for d in range(max(0, e - 3), min(16, e + 4)):
            Z[e::16, d::16] = W[:, :, d - e + 3]
    g.initializer.extend([nh.from_array(Z, "flat_w"), nh.from_array(np.repeat(b, 16), "flat_b"), nh.from_array(np.array([1, k * 16, 64, 64], np.int64), "flat_in"), nh.from_array(np.array([1, o, 16, 64, 64], np.int64), "flat_out")])
    g.initializer.remove(P[c.input[1]])
    g.node.remove(c)
    for j, n in enumerate([helper.make_node("Reshape", [c.input[0], "flat_in"], ["flat_x"]), helper.make_node("Conv", ["flat_x", "flat_w", "flat_b"], ["flat_y"], kernel_shape=[7, 7], pads=[3] * 4), helper.make_node("Reshape", ["flat_y", "flat_out"], [c.output[0]])]):
        g.node.insert(i + j, n)
    onnx.save(m, str(home / "flow.onnx"))
