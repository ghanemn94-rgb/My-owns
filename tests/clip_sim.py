"""مقطع صناعي نعرف حقيقته: الوقت مكتوب مربعات في الصورة، والمحلل الوهمي يقراه ويرسم المفاصل من معادلة."""

import subprocess

import cv2
import numpy as np

from padel.tracks import I

W, H, FPS, HITS = 360, 640, 30, (2.0, 4.5, 7.0)
TALL = 300.0


def video(path, bad: bool, seconds: float = 9.0, sound: bool = True):
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-f", "mp4", str(path)], stdin=subprocess.PIPE)
    rng = np.random.default_rng(1)
    back = cv2.GaussianBlur(rng.integers(60, 200, (H, W, 3), np.uint8), (5, 5), 0)
    for i in range(int(seconds * FPS)):
        im = back.copy()
        cv2.rectangle(im, (150, 230), (210, 560), (40, 60, 200), -1)
        for b in range(10):
            on = (i >> b) & 1 if b < 9 else bad
            cv2.rectangle(im, (b * 16, 0), (b * 16 + 15, 15), (255,) * 3 if on else (0,) * 3, -1)
        ff.stdin.write(im.tobytes())
    ff.stdin.close()
    assert ff.wait() == 0
    return path


def bits(im):
    s = im.shape[1] / W
    v = [im[int(8 * s), int((b * 16 + 8) * s)].mean() > 128 for b in range(10)]
    return sum(x << b for b, x in enumerate(v[:9])) / FPS, v[9]


def skeleton(t: float, bad: bool) -> np.ndarray:
    """سماش يمين. bad: اليد الثانية تحت والكتوف مواجهة. السليم: يرفعها ويلف."""
    d = t - min(HITS, key=lambda h: abs(h - t))
    ease = lambda a, b: float(np.clip((d - a) / (b - a), 0, 1))
    prep = ease(-1.1, -0.7) * (1 - ease(0.1, 0.5))
    side = 0.25 if not bad else 1.0
    half = 45 * (1 - (1 - side) * prep)
    k = np.zeros((17, 3))
    k[:, 2] = 0.9
    cx, top = 180.0, 250.0
    P = {"nose": (cx, top), "left_eye": (cx - 5, top - 5), "right_eye": (cx + 5, top - 5), "left_ear": (cx - 10, top), "right_ear": (cx + 10, top), "left_shoulder": (cx - half, top + 50), "right_shoulder": (cx + half, top + 50),
         "left_hip": (cx - 25, top + 150), "right_hip": (cx + 25, top + 150), "left_knee": (cx - 28, top + 220), "right_knee": (cx + 28, top + 220), "left_ankle": (cx - 30, top + 290), "right_ankle": (cx + 30, top + 290)}
    up = ease(-0.15, 0.0) * (1 - ease(0.05, 0.35))          # يد المضرب تطلع بسرعة وتنزل
    ready = 0 if bad else 45 * prep         # السليم يرفع المضرب بدري
    P["right_wrist"] = (cx + 60 - 40 * up, top + 105 - ready - (175 - ready) * up)
    P["right_elbow"] = (cx + 55, top + 85 - 20 * bool(ready) - 60 * up)
    P["left_wrist"] = (cx - 55, top + (120 if bad else 120 - 150 * prep))
    P["left_elbow"] = (cx - 50, top + (90 if bad else 90 - 60 * prep))
    for n, q in P.items():
        k[I[n], :2] = q
    return k


class SimVision:
    def detect(self, im):
        s = im.shape[1] / W
        return np.array([[120, 160, 250, 560]], float) * s

    def pose(self, im, boxes):
        t, bad = bits(im)
        s = im.shape[1] / W
        k = skeleton(t, bad)
        k[:, :2] *= s
        return np.repeat(k[None], len(boxes), 0)
