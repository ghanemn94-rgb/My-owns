"""الاستوديو: صوت الكوتش ووجهه الحقيقي. الصوت صوتك أنت إذا حفظته (padel studio --voice)، وإلا صوت مصنوع.

نماذجه كبيرة وتطلب نسخ مكتبات غير اللي في التطبيق، فتشتغل في بيئة لحالها ونكلمها كبرنامج ثاني. الأمر `padel studio` يجهزها مرة وحدة.
بدونها يشتغل فيديو الكوتش بالصوت والوجه البسيطين.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from .. import config
from . import tone
from .swap import swap  # noqa: F401

HERE = Path(__file__).parent
HOME = Path(os.environ.get("PADEL_STUDIO", str(config.MODELS_DIR / "studio")))
VOICES = ("a", "b", "c", "d", "e", "f")
NAJDI = {"f": "d"}      # f هو صوت d بعد تعديل اللهجة النجدية (Fasee7)
VOICE = "a"
RATE = 48000
READY = "ready-3"       # يتغير مع تغير النماذج، فاللي مجهز قبل يكمل الناقص بنفس الأمر
PACE = 1.05             # أسرع شوي من النموذج، بدون ما تتغير النبرة
SHORT, LONG = 5, 60     # طول تسجيل صوتك، ثواني


class StudioError(Exception):
    """الاستوديو ما قدر يكمل."""


def python() -> Path:
    return HOME / ("env/Scripts/python.exe" if os.name == "nt" else "env/bin/python")


def ready() -> bool:
    return (HOME / READY).exists() and python().exists()


def najdi() -> bool:
    """تعديل اللهجة ينزل مع التجهيز. اللي جهز قبله يشتغل عنده الباقي، وهذا يحتاج `padel studio` مرة ثانية."""
    return (HOME / "najdi" / "lora_weights.safetensors").exists()


def mine() -> Path:
    """صوت صاحب الجهاز. يبقى في مجلد البيانات، وما ينرفع أبدًا."""
    return config.DATA_DIR / "voice.npz"


def setup(say=print) -> None:
    """بيئة جديدة، ومكتباتها، ونماذجها. تنعاد بأمان لو انقطعت."""
    HOME.mkdir(parents=True, exist_ok=True)
    if not python().exists():
        say("نجهز البيئة")
        subprocess.run([sys.executable, "-m", "venv", str(HOME / "env")], check=True)
    say("ننزّل المكتبات")
    subprocess.run([str(python()), "-m", "pip", "install", "-q", "--no-warn-conflicts", "-r", str(HERE / "requirements.txt")], check=True)
    subprocess.run([str(python()), "-m", "pip", "install", "-q", "--no-deps", "voxcpm==2.0.3", "resemble-enhance==0.0.1"], check=True)
    say("ننزّل النماذج، تقريبًا 9.1 قيقا")
    work(dict(do="get"))
    (HOME / READY).touch()


def work(job: dict, tick=lambda p: None) -> None:
    """يشغل شغلة وحدة في بيئة الاستوديو. tick يستقبل النسبة، وإذا رمى خطأ نوقف الشغلة."""
    with tempfile.TemporaryFile() as err:
        p = subprocess.Popen([str(python()), str(HERE / "worker.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True, encoding="utf-8",
                             env=os.environ | dict(HF_HUB_OFFLINE=str(int(job["do"] != "get")), HF_HUB_DISABLE_XET="1", HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_PROGRESS_BARS="1", TOKENIZERS_PARALLELISM="false"))
        try:
            p.stdin.write(json.dumps(job | dict(home=str(HOME))))
            p.stdin.close()
            for line in p.stdout:
                tick(float(line))
            if p.wait():
                err.seek(0)
                raise StudioError(err.read().decode("utf-8", "replace")[-1500:])
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            p.stdout.close()


def _sound(src: Path | None, x: np.ndarray | None = None, *f: str, rate: int = RATE) -> np.ndarray:
    """صوت أحادي من ملف (صوت أو فيديو)، أو من عينات، بعد فلتر ffmpeg."""
    way = ["-i", str(src), "-vn"] if src else ["-f", "f32le", "-ar", str(RATE), "-ac", "1", "-i", "-"]
    p = subprocess.run(["ffmpeg", "-v", "error", *way, "-ac", "1", *f, "-ar", str(rate), "-f", "f32le", "-"], input=None if x is None else x.astype(np.float32).tobytes(), capture_output=True)
    if p.returncode or not p.stdout:
        raise StudioError("الملف ما فيه صوت نقدر نقراه.")
    return np.frombuffer(p.stdout, np.float32)


def learn(src: Path, text: str = "") -> None:
    """يحفظ صوتك من تسجيل، بعد ما ننظفه من ضجة المكان (clean.py). text: الكلام اللي في التسجيل كلمة كلمة، ومعه يطلع الشبه أقوى."""
    from ..talkvideo import tight

    x = _sound(src, None, "-af", "highpass=f=60")
    if not SHORT <= len(x) / RATE <= LONG:
        raise StudioError(f"نبي تسجيل بين {SHORT} و{LONG} ثانية، وهذا {len(x) / RATE:.0f}.")
    x = tight(x, RATE)
    e = np.abs(x)
    if len(x) < SHORT * RATE * 0.6 or e.max() < 0.02:
        raise StudioError("التسجيل فيه سكوت أكثر من الكلام. سجل في مكان هادي وقرّب الجوال.")
    mine().parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=mine().parent) as d:
        np.save(f"{d}/x.npy", tone.even(x))
        work(dict(do="learn", x=f"{d}/x.npy", text=text, out=f"{d}/voice.npz"))
        Path(f"{d}/voice.npz").replace(mine())


def say(texts: list[str], tick=lambda p: None, voice: str | None = None, words: dict[str, str] | None = None) -> tuple[list[np.ndarray], int]:
    """صوت كل نص، والتردد. كلها بنغمة وحدة وعلو واحد. صوتك المحفوظ أول، إلا إذا انطلب واحد من الأصوات المصنوعة بالاسم."""
    who = voice or os.environ.get("PADEL_VOICE") or ""
    own = who not in VOICES and mine().exists()
    with tempfile.TemporaryDirectory() as d:
        who = "me" if own else who if who in VOICES else VOICE
        work(dict(do="say", texts=texts, voice=NAJDI.get(who, who), najdi=who in NAJDI, words=words or {}, file=str(mine() if own else HERE / "voices.npz"), out=d), tick)
        X = [np.load(f"{d}/{i:03d}.npy") for i in range(len(texts))]
        return tone.match([_sound(None, x, "-af", f"asetrate={RATE * r:.0f},aresample={RATE},atempo={PACE / r:.5f}") for x, r in zip(X, tone.bend(X, RATE))], RATE), RATE


def face(x16: np.ndarray, quiet: list[bool], press: list[float], upto: int, out: Path, tick=lambda p: None) -> dict:
    """يرسم وجه الكوتش لكل لقطة في out/00000.jpg. يرجع مكان الوجه في صورة الكوتش."""
    np.save(out / "x.npy", np.asarray(x16, np.float32))
    work(dict(do="face", quiet=[bool(q) for q in quiet], press=[float(q) for q in press], upto=upto, out=str(out)), tick)
    return json.loads((HERE / "face.json").read_text())
