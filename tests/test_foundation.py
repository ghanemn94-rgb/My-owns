import hashlib
import subprocess
from pathlib import Path

import pytest
from pydantic import ValidationError

from padel.coach import demo
from padel.db import DB
from padel.profile import MATCH_QUESTIONS, PLAYER_QUESTIONS, MatchContext, Profile
from padel.storage import MatchFiles

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".wav", ".m4a", ".aac", ".mp3", ".ogg", ".opus", ".flac", ".npy", ".npz", ".safetensors", ".pt", ".db", ".sqlite", ".csv", ".jpg", ".jpeg", ".png", ".onnx"}


def _git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout


def test_no_private_files_tracked():
    tracked = _git("ls-files").split()
    ours = {f"web/static/brand/icon-{k}.png" for k in ("180", "192", "512", "512-mask")}       # أيقونات التطبيق نفسه، مو ملفات لاعبين
    ours |= {"padel/studio/voices.npz", "padel/studio/motion.npz"}      # أصوات مصنوعة وحركة وجه مصنوع
    ours |= {f"web/static/moves/{m}.mp4" for m in [*demo.COURT.values(), *demo.READY, *(f"{k}-l" for k in demo.READY)]}      # لقطات "المفروض": مرسومة، وبأسمائها بس
    assert not [f for f in tracked if (Path(f).suffix.lower() in PRIVATE and f not in ours) or f.startswith("data/")]


def test_shipped_voices_are_the_made_up_ones():
    """الأصوات المرفوعة هي المصنوعة بس. صوت شخص حقيقي مكانه مجلد البيانات على جهازه."""
    assert hashlib.sha256((ROOT / "padel/studio/voices.npz").read_bytes()).hexdigest() == "fccf4b218906e3cd23b450f18c7dbc93a7e4166aa45674382e51a08e66099add"


def test_private_files_are_ignored():
    names = ["data/padel.db", "data/voice.npz", "match.mp4", "web/static/moves/me.mp4", "x/IMG_1.MOV".lower(), "watch.csv", ".env"]
    names += [f"voice.{k}" for k in ("wav", "m4a", "aac", "mp3", "ogg", "opus", "flac", "npy", "npz", "safetensors", "pt")]      # صوت الكوتش وأي شيء مأخوذ منه
    assert _git("check-ignore", *names).split() == names


def test_only_three_required_questions():
    req = {q["key"] for q in PLAYER_QUESTIONS if q.get("required")}
    assert req == {"name", "side", "hand"}
    Profile(name="ن", side="left", hand="right")
    with pytest.raises(ValidationError):
        Profile(name="ن", side="left")


def test_questions_match_models():
    assert {q["key"] for q in PLAYER_QUESTIONS} == set(Profile.model_fields)
    assert {q["key"] for q in MATCH_QUESTIONS} | {"consent"} == set(MatchContext.model_fields)


def test_owner_isolation_and_full_delete():
    db = DB()
    p = db.add_player("a", {"name": "سري-جدا"})
    m = db.add_match("a", p, {})
    f = MatchFiles("a", m, db.path.parent).ensure()
    f.path("original.mp4").write_bytes(b"x")
    db.add_correction("a", m, "e1", "shot", "fh", "bh")
    assert db.match("b", m) is None and not db.delete_match("b", m) and f.dir.exists()
    assert db.delete_player("a", p)
    assert not f.dir.exists() and db.match("a", m) is None and db.corrections("a", m) == []
    left = b"".join(x.read_bytes() for x in db.path.parent.glob("padel.db*"))
    assert "سري-جدا".encode() not in left and b"\\u0633\\u0631\\u064a" not in left


def test_paths_cannot_escape():
    with pytest.raises(ValueError):
        MatchFiles("a", "../x")
    with pytest.raises(ValueError):
        MatchFiles("a", "x").path("../../etc/passwd")
