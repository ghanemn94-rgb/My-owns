"""هندسة صوت الأفلام: كلام واضح بعلو ثابت، وصوت الملعب ينزل وقت الكلام ويرجع بعده. كله ffmpeg على جهازنا.

الهدف ‎-16 LUFS للفيلم كامل، وأعلى قمة تحت ‎-1.5 dBTP. ما نسرع الكلام عشان يدخل في وقت محدد، الصورة هي اللي تنتظره.
"""

from __future__ import annotations

import json
import re
import subprocess

import numpy as np
from scipy.signal import resample_poly

RATE = 48000
LUFS, PEAK = -16.0, -1.5
PAUSE = 0.32                # أطول سكتة داخل الجملة. الطويلة نقصرها ونخلي نفس طبيعي
# تحت 70 هرتز هدير. 250 هرتز كتمة. 3400 وضوح الحروف. بعدها السين الحادة، وضغط خفيف ما يقتل النبرة
VOICE = "highpass=f=70,equalizer=f=250:t=q:w=1.1:g=-1.8,equalizer=f=3400:t=q:w=1.2:g=1.8,deesser=i=0.25:m=0.4:f=0.5,acompressor=threshold=-20dB:ratio=2.4:attack=8:release=140:makeup=1.5,alimiter=limit=0.84:level=false"
DUCK = "sidechaincompress=threshold=0.02:ratio=9:attack=60:release=420:makeup=1"


def _ff(args: list[str], *X: np.ndarray, rate: int = RATE) -> np.ndarray:
    """يشغل ffmpeg على صوت من الذاكرة ويرجع صوت أحادي. أول صوت من الأنبوب، والباقي مدموج معه كقنوات."""
    n = max(len(x) for x in X)
    raw = np.stack([np.pad(x, (0, n - len(x))) for x in X], 1).astype("<f4").tobytes()
    lay = "mono" if len(X) == 1 else "stereo"
    p = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(rate), "-ac", str(len(X)), "-channel_layout", lay, "-i", "-", *args, "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"], input=raw, capture_output=True, check=True)
    return np.frombuffer(p.stdout, "<f4").copy()


def loud(x: np.ndarray, rate: int = RATE) -> dict:
    """العلو والقمة مثل ما يقيسهم المعيار (EBU R128)."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "-", "-af", f"loudnorm=I={LUFS}:TP={PEAK}:LRA=11:print_format=json", "-f", "null", "-"], input=x.astype("<f4").tobytes(), capture_output=True, check=True)
    return json.loads(re.findall(r"\{[^{}]+\}", p.stderr.decode())[-1])


def level(x: np.ndarray, rate: int = RATE, lufs: float = LUFS) -> np.ndarray:
    """رفعة وحدة للكل، فالفرق بين العالي والهادي يبقى طبيعي. وبعدها حارس للقمم."""
    m = float(loud(x, rate)["input_i"])
    if not np.isfinite(m):
        return x
    y = x
    for _ in range(3):              # الحارس ياخذ شوي من العلو، فنرفع ونحرس مرة ثانية. الحارس هو الأخير دايم
        y = y * 10 ** ((lufs - m) / 20)
        y = _ff(["-af", f"aresample=192000,alimiter=limit={10 ** ((PEAK - 0.1) / 20):.4f}:attack=3:release=60:level=false,aresample={rate}"], y, rate=rate)
        m = float(loud(y, rate)["input_i"])
        if abs(lufs - m) < 0.15:
            break
    return y


def tidy(x: np.ndarray, rate: int = RATE, most: float = PAUSE) -> np.ndarray:
    """يشيل السكوت من الطرفين، ويقصر السكتات الطويلة، ويخلي باقيها."""
    w = rate // 100
    e = np.convolve(np.abs(x), np.ones(w) / w, "same")
    on = e > 0.012 * max(e.max() / 0.3, 0.3)
    k = np.flatnonzero(on)
    if not len(k):
        return x
    a, b = max(0, k[0] - int(0.03 * rate)), min(len(x), k[-1] + int(0.09 * rate))
    x, on = x[a:b], on[a:b]
    cut = np.flatnonzero(np.diff(np.r_[on[0], on, on[-1]].astype(int)))
    out, i, room, fade = [], 0, int(most * rate), int(0.008 * rate)
    for j in [*cut, len(x)]:
        q = x[i:j]
        if j > i and not on[i] and len(q) > room:
            h, t = q[:room // 2].copy(), q[-room // 2:].copy()
            h[-fade:] *= np.linspace(1, 0, fade)
            t[:fade] *= np.linspace(0, 1, fade)
            q = np.r_[h, t]
        out.append(q)
        i = j
    return np.concatenate(out)


def polish(x: np.ndarray, rate: int) -> np.ndarray:
    """كلام خام من أي مزود -> كلام جاهز للفيلم، على 48000."""
    if rate != RATE:
        g = np.gcd(rate, RATE)
        x = resample_poly(x, RATE // g, rate // g).astype(np.float32)
    return level(_ff(["-af", VOICE], tidy(x)))


def mix(voice: np.ndarray, court: np.ndarray | None = None, court_db: float = -4.0) -> np.ndarray:
    """الكلام مع صوت الملعب. الملعب ينزل لحاله وقت الكلام (ducking)، وصوت الضربة يبقى في السكتات."""
    if court is None or not np.abs(court).max() > 1e-4:
        return level(voice)
    f = f"[0:a]channelsplit=channel_layout=stereo[v][c];[v]asplit[v1][v2];[c]volume={court_db}dB[c1];[c1][v2]{DUCK}[d];[v1][d]amix=inputs=2:normalize=0[o]"
    return level(_ff(["-filter_complex", f, "-map", "[o]"], voice, court))
