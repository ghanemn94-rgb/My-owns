"""صوت الكوتش: نموذج عربي وإنجليزي يشتغل على المعالج، بدون نت بعد أول تنزيل. الترخيص OpenRAIL-M: لازم نوضح إن الصوت آلي.

PADEL_VOICE_PROVIDER=openai أو elevenlabs يبدله بصوت مدفوع. ما يشتغل إلا إذا صاحب التطبيق حط الاسم والمفتاح بنفسه.
الاثنين مكتوبين من توثيقهم وما انجربوا على اتصال حقيقي للحين، لأن ما عندنا مفتاح.
"""

from __future__ import annotations

import json
import os
import threading
import urllib.request

import numpy as np

RATE = 44100
VOICE = "M4"
MOST = 1200             # حروف للجملة الوحدة عند المزود المدفوع، عشان ما تطلع فاتورة بالغلط
HOW = {"ar": "Speak as a warm Saudi padel coach, natural Najdi-leaning Saudi Arabic, calm pace, short pauses between sentences.", "en": "Speak as a warm padel coach, calm pace."}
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


def _paid(who: str, text: str, lang: str) -> np.ndarray:
    key = os.environ.get({"openai": "OPENAI_API_KEY", "elevenlabs": "ELEVENLABS_API_KEY"}.get(who, ""), "")
    if who not in ("openai", "elevenlabs") or not key:
        raise RuntimeError(f"voice provider {who} is not set up")
    if len(text) > MOST:
        raise ValueError("text too long for a paid voice")
    if who == "openai":
        url, head = "https://api.openai.com/v1/audio/speech", {"Authorization": f"Bearer {key}"}
        body = dict(model="gpt-4o-mini-tts", voice=os.environ.get("PADEL_VOICE") or "ash", input=text, instructions=HOW[lang], response_format="pcm")
    else:
        voice = os.environ.get("PADEL_VOICE")
        if not voice:
            raise RuntimeError("PADEL_VOICE must hold the ElevenLabs voice id")
        url, head = f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=pcm_24000", {"xi-api-key": key}
        body = dict(text=text, model_id="eleven_multilingual_v2")
    q = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **head})
    with urllib.request.urlopen(q, timeout=60) as r:
        x = np.frombuffer(r.read(), "<i2").astype(np.float32) / 32768
    n = int(len(x) * RATE / 24000)          # الاثنين يرجعون 24000
    return np.interp(np.arange(n) * 24000 / RATE, np.arange(len(x)), x).astype(np.float32)


def speak(text: str, voice: str | None = None, lang: str = "ar") -> np.ndarray:
    """صوت أحادي بين -1 و1 على 44100."""
    who = os.environ.get("PADEL_VOICE_PROVIDER") or "local"
    if who != "local":
        return _paid(who, text, lang)
    e = _load()
    w, _ = e.synthesize(text, voice_style=e.get_voice_style(voice or os.environ.get("PADEL_VOICE") or VOICE), total_steps=10, speed=1.0, lang=lang)
    x = np.asarray(w, np.float32).reshape(-1)
    loud = np.flatnonzero(np.abs(x) > 0.01)
    return x[max(0, loud[0] - 1500): loud[-1] + 3000] if len(loud) else x
