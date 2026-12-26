"""الاستوديو: صوت الكوتش السعودي ووجهه الحقيقي.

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

HERE = Path(__file__).parent
HOME = Path(os.environ.get("PADEL_STUDIO", str(config.MODELS_DIR / "studio")))
VOICES = ("a", "b", "c")
VOICE = "a"


class StudioError(Exception):
    """الاستوديو ما قدر يكمل."""


def python() -> Path:
    return HOME / ("env/Scripts/python.exe" if os.name == "nt" else "env/bin/python")


def ready() -> bool:
    return (HOME / "ready").exists() and python().exists()


def setup(say=print) -> None:
    """بيئة جديدة، ومكتباتها، ونماذجها. تنعاد بأمان لو انقطعت."""
    HOME.mkdir(parents=True, exist_ok=True)
    if not python().exists():
        say("نجهز البيئة")
        subprocess.run([sys.executable, "-m", "venv", str(HOME / "env")], check=True)
    say("ننزّل المكتبات")
    subprocess.run([str(python()), "-m", "pip", "install", "-q", "-r", str(HERE / "requirements.txt")], check=True)
    say("ننزّل النماذج، تقريبًا 6.7 قيقا")
    work(dict(do="get"))
    (HOME / "ready").touch()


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


def say(texts: list[str], tick=lambda p: None, voice: str | None = None) -> tuple[list[np.ndarray], int]:
    """صوت كل نص، والتردد."""
    who = voice or os.environ.get("PADEL_VOICE") or VOICE
    with tempfile.TemporaryDirectory() as d:
        work(dict(do="say", texts=texts, voice=who if who in VOICES else VOICE, out=d), tick)
        return [np.load(f"{d}/{i:03d}.npy") for i in range(len(texts))], 24000


def face(x16: np.ndarray, quiet: list[bool], press: list[float], upto: int, out: Path, tick=lambda p: None) -> dict:
    """يرسم وجه الكوتش لكل لقطة في out/00000.jpg. يرجع مكان الوجه في صورة الكوتش."""
    np.save(out / "x.npy", np.asarray(x16, np.float32))
    work(dict(do="face", quiet=[bool(q) for q in quiet], press=[float(q) for q in press], upto=upto, out=str(out)), tick)
    return json.loads((HERE / "face.json").read_text())
