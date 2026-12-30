"""أصوات الكوتش: القائمة، والمزودين، والصوت المختار، وصفحة المقارنة.

كل مزود دالة وحدة ترجع (صوت، تردد). نضيف مزود جديد بسطر في CATALOG ودالة في HOW، بدون ما نلمس باقي التطبيق.
الاختيار ينحفظ في voice.json في مجلد البيانات، فالتغيير من الصفحة مو من الكود.
Azure وElevenLabs وOpenAI مكتوبين من توثيقهم وما انجربوا للحين، لأن ما عندنا مفتاح. وما يشتغل أي واحد منهم إلا إذا صاحب التطبيق حط مفتاحه.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np

from . import config

SCRIPT = "شوف هنا، يوم خصمك ضرب الكورة، كنت للحين مندفع قدام. حاول تخفف اندفاعك وتجهز مضربك بدري. خذ خطوات صغيرة، وخل جسمك متوازن قبل ما تضرب الكورة. الحين شف الفرق."
TERMS = "بانديخا، فيبورا، سماش، سبليت ستيب، فولي باك هاند، لوب، باخادا."
MOST = 1200             # حروف للطلب الواحد عند المزود المدفوع، عشان ما تطلع فاتورة بالغلط
HOW_TO_SAY = {"ar": "Speak as a warm Saudi padel coach in his thirties, natural Najdi-leaning Saudi Arabic, calm pace, short pauses between sentences.", "en": "Speak as a warm padel coach, calm pace."}

# usd: تقدير لكل دقيقة كلام. المحلي صفر دولار، وتكلفته وقت المعالج بس. rights: yes تجاري، check راجع خطتك، no ممنوع
V = lambda id, provider, voice, name, licence, rights, usd, key="", link="", kind="": dict(id=id, provider=provider, voice=voice, name=name, licence=licence, rights=rights, usd=usd, key=key, link=link, kind=kind)
CATALOG = [
    V("coach-a", "studio", "a", "الاستوديو ١", "Apache-2.0", "yes", 0, link="https://huggingface.co/openbmb/VoxCPM2"),
    V("coach-b", "studio", "b", "الاستوديو ٢", "Apache-2.0", "yes", 0, link="https://huggingface.co/openbmb/VoxCPM2"),
    V("coach-c", "studio", "c", "الاستوديو ٣", "Apache-2.0", "yes", 0, link="https://huggingface.co/openbmb/VoxCPM2"),
    V("coach-d", "studio", "d", "ثلاثيني واثق", "Apache-2.0", "yes", 0, link="https://huggingface.co/openbmb/VoxCPM2"),
    V("coach-e", "studio", "e", "الاستوديو ٥", "Apache-2.0", "yes", 0, link="https://huggingface.co/openbmb/VoxCPM2"),
    V("coach-f", "studio", "f", "الاستوديو ٦، نجدي", "Apache-2.0", "yes", 0, link="https://huggingface.co/Wittify/Fasee7-Najdi-Small"),
    V("light-1", "supertonic", "M1", "الخفيف ١", "OpenRAIL-M", "yes", 0, link="https://huggingface.co/Supertone/supertonic-3"),
    V("light-4", "supertonic", "M4", "الخفيف ٤", "OpenRAIL-M", "yes", 0, link="https://huggingface.co/Supertone/supertonic-3"),
    V("mine", "studio", "me", "صوتك أنت", "صوتك", "yes", 0),
    V("azure-hamed", "azure", "ar-SA-HamedNeural", "Azure حامد", "Azure", "check", 0.012, "AZURE_SPEECH_KEY", "https://learn.microsoft.com/azure/ai-services/speech-service/language-support"),
    V("eleven", "elevenlabs", "", "ElevenLabs", "حسب الخطة", "check", 0.15, "ELEVENLABS_API_KEY", "https://elevenlabs.io/docs"),
    V("openai", "openai", "ash", "OpenAI", "OpenAI", "check", 0.015, "OPENAI_API_KEY", "https://developers.openai.com/api/docs/guides/text-to-speech"),
]
BY = {v["id"]: v for v in CATALOG}
DEFAULT = "coach-d"         # اختيار صاحب التطبيق 2026-12-30: «ثلاثيني واثق»
LIGHT = "light-1"            # لو الاستوديو مو مجهز على الجهاز

# كيف تنقال المصطلحات. النص المكتوب للاعب ما يتغير، هذا للنطق بس
SOUND = {"بانديخا": "بَانْدِيخَا", "بانديخات": "بَانْدِيخَات", "فيبورا": "فِيبُورَا", "فيبورات": "فِيبُورَات", "سماش": "سْمَاش", "سماشات": "سْمَاشَات", "لوب": "لُوب", "لوبات": "لُوبَات", "تشيكيتا": "تْشِيكِيتَا",
         "باخادا": "بَاخَادَا", "فولي": "فُولِي", "كونتيننتال": "كُونْتِنِنْتَال", "سلايس": "سْلَايْس", "سبليت": "سْبْلِيت", "ستيب": "سْتِيب", "باك هاند": "بَاكْ هَانْد", "فورهاند": "فُورْهَانْد", "قانتشو": "قَانْتْشُو"}
# نفس الشي لكل مزود لحاله: كتابة ثانية تضبط عنده بس. ينزاد عليها من pronounce.json في مجلد البيانات بدون كود
OWN: dict[str, dict[str, str]] = {"azure": {}, "elevenlabs": {}, "openai": {}, "supertonic": {}, "studio": {"مندفع": "مُنْدَفِع", "للحين": "لِلْحِين", "بدري": "بَدْرِي"}}      # بدون تشكيل كان يقول «من دفع»
# صوت الاستوديو يعرف الإنجليزي: الكلمة الإنجليزية تنكتب له بحروفها وينطقها صح. جربناها بالعربي وكان يقول «fully» بدل volley
ENGLISH = {"سماش": "smash", "سماشات": "smashes", "لوب": "lob", "لوبات": "lobs", "فولي": "volley", "سبليت": "split", "ستيب": "step", "سبليت ستيب": "split step", "باك هاند": "backhand", "باكهاند": "backhand", "فورهاند": "forehand", "فور هاند": "forehand",
           "فولي باك هاند": "volley backhand", "فولي فورهاند": "volley forehand", "كونتيننتال": "continental", "سلايس": "slice", "توب سبين": "topspin", "درايف": "drive"}


def _extra() -> dict:
    p = config.DATA_DIR / "pronounce.json"
    try:
        x = json.loads(p.read_text(encoding="utf-8"))
        return x if isinstance(x, dict) else {}
    except (OSError, ValueError):
        return {}


def _swap(text: str, words: dict[str, str]) -> str:
    """كلمة كاملة بس، ومعها أي سابقة مثل ال والواو والباء. الأطول أول."""
    from .studio import swap

    return swap(text, words)


def sound(text: str, provider: str = "") -> str:
    """نفس الكلام بنطق مضبوط للمصطلحات، ومعه أي سابقة مثل ال والواو والباء."""
    if provider == "studio":
        return text         # الاستوديو يبدل الكلمات بنفسه بعد ما يقسم الجمل، لأن فحص الوضوح يحتاج النص العربي
    return _swap(text, words(provider))


def words(provider: str = "") -> dict[str, str]:
    """كل الكلمات اللي تنكتب للصوت بشكل ثاني."""
    x = _extra()
    return SOUND | OWN.get(provider, {}) | (ENGLISH if provider == "studio" else {}) | {k: v for k, v in x.items() if isinstance(v, str)} | {k: v for k, v in (x.get(provider) or {}).items() if isinstance(v, str)}


def ssml(text: str, voice: str, rate: str = "-4%", pitch: str = "-2%") -> str:
    """نص Azure: سكتة قصيرة عند الفاصلة، وأطول بين الجمل، وسرعة أهدى شوي."""
    t = escape(text)
    t = re.sub(r"[،,]\s*", '،<break time="160ms"/> ', t)
    t = re.sub(r"([.!؟])\s+", r'\1<break time="380ms"/> ', t)
    return f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="ar-SA"><voice name="{escape(voice)}"><prosody rate="{rate}" pitch="{pitch}">{t}</prosody></voice></speak>'


def _post(url: str, body: bytes, head: dict) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, body, head), timeout=60) as r:
        return r.read()


def _pcm(raw: bytes) -> np.ndarray:
    return np.frombuffer(raw, "<i2").astype(np.float32) / 32768


def _key(v: dict, text: str) -> str:
    k = os.environ.get(v["key"], "")
    if not k:
        raise RuntimeError(f"{v['provider']} is not set up")
    if len(text) > MOST:
        raise ValueError("text too long for a paid voice")
    return k


def _azure(v: dict, text: str, lang: str) -> tuple[np.ndarray, int]:
    key, region = _key(v, text), os.environ.get("AZURE_SPEECH_REGION", "")
    if not re.fullmatch(r"[a-z0-9]+", region):
        raise RuntimeError("AZURE_SPEECH_REGION is not set")
    return _pcm(_post(f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1", ssml(text, v["voice"]).encode(), {"Ocp-Apim-Subscription-Key": key, "Content-Type": "application/ssml+xml", "X-Microsoft-OutputFormat": "raw-48khz-16bit-mono-pcm", "User-Agent": "tts"})), 48000


def _eleven(v: dict, text: str, lang: str) -> tuple[np.ndarray, int]:
    key, voice = _key(v, text), os.environ.get("ELEVENLABS_VOICE") or os.environ.get("PADEL_VOICE", "")
    if not re.fullmatch(r"[A-Za-z0-9]+", voice):
        raise RuntimeError("ELEVENLABS_VOICE must hold the voice id")
    return _pcm(_post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=pcm_24000", json.dumps(dict(text=text, model_id="eleven_multilingual_v2")).encode(), {"Content-Type": "application/json", "xi-api-key": key})), 24000


def _openai(v: dict, text: str, lang: str) -> tuple[np.ndarray, int]:
    key = _key(v, text)
    body = dict(model="gpt-4o-mini-tts", voice=v["voice"], input=text, instructions=HOW_TO_SAY[lang], response_format="pcm")
    return _pcm(_post("https://api.openai.com/v1/audio/speech", json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})), 24000


def _studio(v: dict, text: str, lang: str) -> tuple[np.ndarray, int]:
    from . import studio

    if not studio.ready():
        raise RuntimeError("run: padel studio")
    x, r = studio.say([text], voice=v["voice"], words=words("studio") if lang == "ar" else None)
    return x[0], r


def _light(v: dict, text: str, lang: str) -> tuple[np.ndarray, int]:
    from . import voice

    return voice.light(text, v["voice"], lang), voice.RATE


HOW = {"azure": _azure, "elevenlabs": _eleven, "openai": _openai, "studio": _studio, "supertonic": _light}


def ready(v: dict) -> bool:
    """يقدر يشتغل الحين على هالجهاز؟"""
    if v["key"]:
        return bool(os.environ.get(v["key"]))
    if v["provider"] == "studio":
        from . import studio

        return studio.ready() and (v["voice"] != "me" or studio.mine().exists()) and (v["voice"] not in studio.NAJDI or studio.najdi())
    return True


def _file() -> Path:
    return config.DATA_DIR / "voice.json"


def chosen() -> str:
    """الصوت المختار من الصفحة. إذا ما يقدر يشتغل على هالجهاز نرجع للأساسي بدل ما يطلع الفيلم ساكت."""
    try:
        i = json.loads(_file().read_text(encoding="utf-8")).get("voice", "")
    except (OSError, ValueError, AttributeError):
        i = ""
    return next(x for x in (i, DEFAULT, LIGHT) if x in BY and ready(BY[x]))


def choose(i: str) -> None:
    if i not in BY:
        raise KeyError(i)
    if not ready(BY[i]):
        raise RuntimeError("not ready")
    _file().parent.mkdir(parents=True, exist_ok=True)
    t = _file().with_suffix(".tmp")
    t.write_text(json.dumps(dict(voice=i, at=time.time())), encoding="utf-8")
    t.replace(_file())


def say(text: str, lang: str = "ar", i: str | None = None) -> tuple[np.ndarray, int]:
    v = BY[i or chosen()]
    return HOW[v["provider"]](v, sound(text, v["provider"]) if lang == "ar" else text, lang)


# عينات المقارنة
def samples() -> Path:
    return config.DATA_DIR / "voices"


def measured() -> dict[str, dict]:
    out = {}
    for p in samples().glob("*.json"):
        try:
            out[p.stem] = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
    return out


def audition(i: str) -> dict:
    """يولد عينة الصوت بنفس النص للكل، ويقيس الوقت اللي أخذته فعلاً."""
    from .clip import sound as S
    import soundfile as sf

    v, D = BY[i], samples()
    D.mkdir(parents=True, exist_ok=True)
    m = dict(at=time.time())
    for n, text in (("script", SCRIPT), ("terms", TERMS)):
        t = time.time()
        x, r = say(text, "ar", v["id"])
        m[n] = dict(took=round(time.time() - t, 1), seconds=round(len(x) / r, 1))
        sf.write(D / f"{i}-{n}.wav", S.polish(x, r), S.RATE)
    (D / f"{i}.json").write_text(json.dumps(m), encoding="utf-8")
    return m
