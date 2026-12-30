"""صوت الكوتش في الأفلام. المزودين والاختيار في voices.py، وهنا الصوت الخفيف (supertonic) اللي يشتغل على أي معالج بدون نت بعد أول تنزيل.

ترخيصه OpenRAIL-M: لازم نوضح إن الصوت آلي. PADEL_VOICE_PROVIDER القديم للحين يشتغل: openai أو elevenlabs.
"""

from __future__ import annotations

import os
import threading

import numpy as np
from scipy.signal import resample_poly

RATE = 44100
VOICE = "M4"
_lock, _engine = threading.Lock(), None


def _load():
    global _engine
    with _lock:
        if _engine is None:
            os.environ.setdefault("HF_HUB_DISABLE_XET", "1")       # تنزيل عادي، يشتغل خلف شبكات أكثر
            os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
            from supertonic import TTS

            _engine = TTS(model="supertonic-3")
    return _engine


def light(text: str, voice: str | None = None, lang: str = "ar") -> np.ndarray:
    e = _load()
    w, _ = e.synthesize(text, voice_style=e.get_voice_style(voice or VOICE), total_steps=10, speed=1.0, lang=lang)
    x = np.asarray(w, np.float32).reshape(-1)
    loud = np.flatnonzero(np.abs(x) > 0.01)
    return x[max(0, loud[0] - 1500): loud[-1] + 3000] if len(loud) else x


def speak(text: str, voice: str | None = None, lang: str = "ar") -> np.ndarray:
    """صوت أحادي بين -1 و1 على 44100. voice: اسم صوت خفيف (M1..M5, F1..F5)، وبدونه الصوت المختار من صفحة الأصوات."""
    from . import voices

    old = os.environ.get("PADEL_VOICE_PROVIDER") or ""
    if old in ("openai", "elevenlabs"):
        x, r = voices.say(text, lang, {"openai": "openai", "elevenlabs": "eleven"}[old])
    elif old not in ("", "local"):
        raise RuntimeError(f"voice provider {old} is not set up")
    elif voice or os.environ.get("PADEL_VOICE", "")[:1] in ("M", "F"):
        return light(voices.sound(text, "supertonic") if lang == "ar" else text, voice or os.environ["PADEL_VOICE"], lang)
    else:
        x, r = voices.say(text, lang)
    g = np.gcd(r, RATE)
    return x if r == RATE else resample_poly(x, RATE // g, r // g).astype(np.float32)
