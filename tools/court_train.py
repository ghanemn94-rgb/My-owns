"""يدرب نموذج خطوط الملعب من الصور المرسومة (court_draw.py) ويحفظه ONNX. النموذج والكود لنا، بدون أوزان جاهزة من أحد.

  python tools/court_train.py <مجلد الصور> <مجلد النموذج> [دقايق]      # يكمل من آخر حفظ
  python tools/court_train.py <مجلد الصور> <مجلد النموذج> export padel/court_lines.onnx

التدريب يحتاج tensorflow-cpu وonnx (Apache 2.0) في بيئة لحالها. التطبيق نفسه ما يحتاج إلا onnxruntime.
"""

from __future__ import annotations

import functools
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
WIDTHS = (16, 32, 64, 112, 160)
HELD = 2            # آخر ملفين ما نتدرب عليها


def net():
    import keras
    from keras import layers as K

    def conv(x, n, s=1, k=3, d=1):
        return K.ReLU()(K.BatchNormalization(momentum=0.97)(K.Conv2D(n, k, s, "same", use_bias=False, dilation_rate=d)(x)))

    def res(x, n, d=1):
        y = conv(x, n, d=d)
        y = K.BatchNormalization(momentum=0.97)(K.Conv2D(n, 3, 1, "same", use_bias=False, dilation_rate=d)(y))
        return K.ReLU()(K.Add()([x, y]))

    i = x = keras.Input((None, None, 3))
    skip = []
    for j, n in enumerate(WIDTHS):
        x = conv(x, n, 2)
        for _ in range((0, 1, 2, 2, 0)[j]):
            x = res(x, n)
        skip.append(x)
    for d in (1, 2, 4):
        x = res(x, WIDTHS[-1], d)
    for n, s in zip(WIDTHS[-2::-1], skip[-2::-1]):
        x = K.UpSampling2D(2, interpolation="nearest")(conv(x, n, k=1))
        x = conv(K.Add()([x, s]), n)
    return keras.Model(i, K.Conv2D(10, 1)(x))


def prepare(f: Path) -> None:
    """خرائط الخطوط نحسبها مرة وحدة ونحفظها مضغوطة."""
    import court_draw as d
    cv2.setNumThreads(1)
    c = f.with_suffix(".lab10.npy")
    if not c.exists():
        size = d.SIZE[::-1] if "tall" in f.name else d.SIZE
        np.save(c, np.packbits(np.stack([d.truth(q, size) for q in np.load(f, allow_pickle=True)["q"]]) > 96, axis=2))


@functools.lru_cache(200)
def load(f: Path):
    return list(np.load(f, allow_pickle=True)["x"]), np.load(f.with_suffix(".lab10.npy"), mmap_mode="r")


def images(X: list, i) -> np.ndarray:
    return np.stack([cv2.imdecode(np.frombuffer(X[j], np.uint8), 1) for j in i])


def loss(y, p):
    import tensorflow as tf
    y = tf.cast(y, tf.float32)
    b = tf.nn.sigmoid_cross_entropy_with_logits(y, p)
    s = tf.sigmoid(p)
    w = tf.constant([6.0] * 8 + [1.0, 6.0])
    ce = tf.reduce_mean(b * (1 + (w - 1) * y) * tf.abs(y - s) ** 1.0) * 4
    i, u = tf.reduce_sum(y * s, (1, 2)), tf.reduce_sum(y + s, (1, 2))
    seen = tf.cast(tf.reduce_sum(y, (1, 2)) > 5, tf.float32)
    dice = tf.reduce_sum(seen * (1 - (2 * i + 1) / (u + 1))) / (tf.reduce_sum(seen) + 1)
    return ce + dice


def train(data: Path, to: Path, minutes: float) -> None:
    import keras
    import tensorflow as tf
    to.mkdir(parents=True, exist_ok=True)
    end, log = time.time() + minutes * 60, to / "log.txt"
    m = net()
    step = tf.Variable(0, dtype=tf.int64)
    opt = keras.optimizers.AdamW(1e-3, weight_decay=1e-4, clipnorm=1.0)
    opt.build(m.trainable_variables)
    ck = tf.train.Checkpoint(m=m, opt=opt, step=step)
    man = tf.train.CheckpointManager(ck, str(to / "ck"), 2)
    if man.latest_checkpoint is None and (to / "from.npz").exists():        # نكمل من نموذج خرائطه أقل
        old, new = np.load(to / "from.npz"), []
        for i, v in enumerate(m.get_weights()):
            o = old[f"w{i}"]
            if o.shape != v.shape:
                v[..., : o.shape[-1]] = o
                o = v
            new.append(o)
        m.set_weights(new)
        step.assign(int(old["step"]))
    ck.restore(man.latest_checkpoint)
    total = int((to / "total.txt").read_text()) if (to / "total.txt").exists() else 9000
    g = np.random.default_rng(int(step.numpy()) + 1)

    @tf.function(reduce_retracing=True)
    def go(x, y):
        with tf.GradientTape() as t:
            l = loss(y, m(tf.cast(x, tf.float32) / 127.5 - 1, training=True))
        opt.apply_gradients(zip(t.gradient(l, m.trainable_variables), m.trainable_variables))
        return l

    files = sorted(data.glob("*_*.npz"))
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(prepare, files))
    held, files = [f for f in files if "wide" in f.name][-HELD:], files
    files = [f for f in files if f not in held]
    # الرسومات الأصعب وزنها أكبر: 30000 لحام الأرضية وأسفل الشبكة، و50000 الجوال المنخفض
    p = np.array([5.0 if (n := f.stem.split("_")[1]) >= "0050000" else 3.0 if n >= "0030000" else 1.0 for f in files])
    p /= p.sum()
    L, t0, n0, B = [], time.time(), int(step.numpy()), 12
    saved = time.time()
    while time.time() < end and int(step.numpy()) < total:
        f = files[g.choice(len(files), p=p)]
        X, Y = load(f)
        for _ in range(6):
            i = np.sort(g.choice(len(X), B, replace=False))
            x, y = images(X, i), None
            y = unpack(Y[i], x.shape[2] // 2)
            flip = g.random(B) < 0.5
            x[flip], y[flip] = x[flip, :, ::-1], y[flip, :, ::-1][..., [0, 1, 2, 3, 4, 6, 5, 7, 8, 9]]
            s = int(step.numpy())
            opt.learning_rate.assign(2e-3 * min(1, (s + 1) / 300) * (0.5 + 0.5 * np.cos(np.pi * min(1, s / total))) + 2e-5)
            L.append(float(go(tf.constant(x), tf.constant(y))))
            step.assign_add(1)
        if len(L) >= 120:
            with log.open("a") as o:
                o.write(f"{int(step.numpy())} loss {np.mean(L):.4f}  {(int(step.numpy()) - n0) * B / (time.time() - t0):.1f} img/s\n")
            L = []
        if time.time() - saved > 240:
            man.save()
            saved = time.time()
    man.save()
    e = [float(loss(tf.constant(unpack(Y[i:i + 10], 256)), m(tf.cast(images(X, range(i, i + 10)), tf.float32) / 127.5 - 1, training=False))) for X, Y in map(load, held) for i in range(0, 200, 10)]
    with log.open("a") as o:
        o.write(f"{int(step.numpy())} HELD {np.mean(e):.4f}\n")


def unpack(Y: np.ndarray, w: int) -> np.ndarray:
    """packbits كان على محور العرض."""
    return np.unpackbits(Y, axis=2)[:, :, :w]


def export(to: Path, out: Path) -> None:
    import keras  # noqa: F401
    import onnx
    import onnxruntime as ort
    import tensorflow as tf
    from onnx import TensorProto, helper, numpy_helper
    m = net()
    ck = tf.train.Checkpoint(m=m)
    ck.restore(tf.train.latest_checkpoint(str(to / "ck"))).expect_partial()
    N, I, name = [], [], {}
    c = lambda n, v: (I.append(numpy_helper.from_array(np.asarray(v), n)), n)[1]
    N.append(helper.make_node("Transpose", ["image"], ["t0"], perm=[0, 3, 1, 2]))
    N += [helper.make_node("Cast", ["t0"], ["t1"], to=TensorProto.FLOAT), helper.make_node("Div", ["t1", c("half", np.float32(127.5))], ["t2"]), helper.make_node("Sub", ["t2", c("one", np.float32(1))], ["x0"])]
    for l in m.layers:
        o, kind = l.name, type(l).__name__
        name[l.output.name] = o
        src = [name[t.name] for t in (l.input if isinstance(l.input, list) else [l.input])] if kind != "InputLayer" else []
        if kind == "InputLayer":
            name[l.output.name] = "x0"
        elif kind == "Conv2D":
            w = l.get_weights()
            s, d, k = l.strides[0], l.dilation_rate[0], l.kernel_size[0]
            e = (k - 1) * d
            pad = [e // 2, e // 2, e - e // 2, e - e // 2] if s == 1 else [(e - 1) // 2] * 2 + [e - 1 - (e - 1) // 2] * 2       # نفس حشو same في Keras
            N.append(helper.make_node("Conv", [src[0], c(o + ".w", w[0].transpose(3, 2, 0, 1)), *([c(o + ".b", w[1])] if len(w) > 1 else [])], [o], strides=[s, s], dilations=[d, d], pads=pad))
        elif kind == "BatchNormalization":
            w = l.get_weights()
            N.append(helper.make_node("BatchNormalization", [src[0]] + [c(f"{o}.{i}", v) for i, v in enumerate(w)], [o], epsilon=l.epsilon))
        elif kind == "ReLU":
            N.append(helper.make_node("Relu", src, [o]))
        elif kind == "Add":
            N.append(helper.make_node("Add", src, [o]))
        elif kind == "UpSampling2D":
            N.append(helper.make_node("Resize", [src[0], "", c(o + ".s", np.array([1, 1, 2, 2], np.float32))], [o], mode="nearest", coordinate_transformation_mode="asymmetric", nearest_mode="floor"))
        else:
            raise ValueError(kind)
    N += [helper.make_node("Sigmoid", [o], ["lines"])]
    G = helper.make_graph(N, "court_lines", [helper.make_tensor_value_info("image", TensorProto.UINT8, [None, None, None, 3])], [helper.make_tensor_value_info("lines", TensorProto.FLOAT, [None, 10, None, None])], I)
    M = helper.make_model(G, opset_imports=[helper.make_opsetid("", 17)], ir_version=9)
    M.metadata_props.add(key="about", value="Grow padel court lines. Trained from scratch on computer-drawn courts only.")
    onnx.checker.check_model(M)
    onnx.save(M, str(out))
    x = np.random.default_rng(0).integers(0, 255, (1, 288, 512, 3), np.uint8)
    a = ort.InferenceSession(str(out), providers=["CPUExecutionProvider"]).run(None, {"image": x})[0]
    b = tf.sigmoid(m(x.astype(np.float32) / 127.5 - 1, training=False)).numpy().transpose(0, 3, 1, 2)
    print("فرق التصدير", float(np.abs(a - b).max()), "حجم", round(out.stat().st_size / 1e6, 2), "MB", "أوزان", m.count_params())


if __name__ == "__main__":
    a = sys.argv
    export(Path(a[2]), Path(a[4])) if len(a) > 4 and a[3] == "export" else train(Path(a[1]), Path(a[2]), float(a[3]) if len(a) > 3 else 30)
