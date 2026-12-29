"""صوت الكوتش: نموذج عربي وإنجليزي يشتغل على المعالج، بدون نت بعد أول تنزيل. الترخيص OpenRAIL-M: لازم نوضح إن الصوت آلي."""

from __future__ import annotations

import os
import threading

import numpy as np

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


def speak(text: str, voice: str | None = None, lang: str = "ar") -> np.ndarray:
    """صوت أحادي بين -1 و1 على 44100."""
    e = _load()
    w, _ = e.synthesize(text, voice_style=e.get_voice_style(voice or os.environ.get("PADEL_VOICE") or VOICE), total_steps=10, speed=1.0, lang=lang)
    x = np.asarray(w, np.float32).reshape(-1)
    loud = np.flatnonzero(np.abs(x) > 0.01)
    return x[max(0, loud[0] - 1500): loud[-1] + 3000] if len(loud) else x
