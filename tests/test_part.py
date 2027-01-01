"""جزء من فيديو طويل: الجوال يرسل الفهرس والدقايق المطلوبة بس."""
import struct
import subprocess

import numpy as np
import pytest
from test_web import ctx, match, player, sent  # noqa: F401

from padel import mp4part, pipeline
from padel.ingest import probe
from padel.storage import MatchFiles


def film(p, *extra):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=15:duration=60", "-f", "lavfi", "-i", "sine=440:duration=60", "-c:v", "libx264", "-preset", "ultrafast",
                    "-g", "15", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", *extra, str(p)], check=True)
    return p.read_bytes()


def index(b):
    at = 0
    while b[at + 4:at + 8] != b"moov":
        at += struct.unpack(">I", b[at:at + 4])[0]
    return at, b[at:at + struct.unpack(">I", b[at:at + 4])[0]]


def still(p, t):
    return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(p), "-frames:v", "1", "-vf", "scale=64:36,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout, np.uint8).astype(int)


@pytest.mark.parametrize("name,extra", [("a.mov", ()), ("b.mp4", ("-movflags", "+faststart"))])
def test_only_the_chosen_minutes_are_sent(ctx, tmp_path, name, extra):
    c, db, _ = ctx
    src = tmp_path / name
    b = film(src, *extra)
    at, moov = index(b)
    mid = match(c, player(c))
    f = MatchFiles("local", mid, tmp_path)
    assert c.post(f"/m/{mid}/index?size={len(b)}&at={at}", content=moov).json()["seconds"] == pytest.approx(60, abs=0.2)
    pick = lambda: c.post(f"/m/{mid}/part?start=30&length=12").json()
    P = pick()
    assert P["cut"] == [30.0, 42.0] and P["total"] < 0.5 * len(b) and len(P["todo"]) == -(-P["total"] // P["piece"])
    flat = b"".join(b[x:y] for x, y in P["ranges"])
    put = lambda i: c.put(f"/m/{mid}/piece?i={i}", content=flat[i * P["piece"]:(i + 1) * P["piece"]])
    n = len(P["todo"])
    assert n > 1 and put(n - 1).json() == {"done": False}
    r = c.post(f"/m/{mid}/index?size={len(b)}&at={at}", content=moov).json()       # فتح الصفحة واختار نفس الملف ونفس الجزء
    assert r["saved"] == round(100 / n) and r["cut"] == [30.0, 42.0] and pick()["todo"] == list(range(n - 1))
    f.path("upload.part").unlink()                                  # انمسح الناقص: يبدأ من أوله، وما يكمل على فراغ
    assert put(0).json() == {"again": True} and pick()["todo"] == list(range(n))
    assert [put(i).json()["done"] for i in range(n)] == [False] * (n - 1) + [True]
    assert db.next_job()["stage"] == "prepare"
    pipeline.prepare(f, f.path("original"))
    out = f.path("video.mp4")
    assert probe(out).duration == pytest.approx(12, abs=0.2) and f.read_json("view.json")["duration"] == 12
    for t in (0.0, 5.0, 11.0):
        assert np.abs(still(out, t) - still(src, 30 + t)).mean() < 4 < np.abs(still(out, t) - still(src, 33 + t)).mean()


def test_changing_to_the_whole_file_starts_clean(ctx, tmp_path):
    c, _, _ = ctx
    b = film(tmp_path / "a.mov")
    at, moov = index(b)
    mid = match(c, player(c))
    c.post(f"/m/{mid}/index?size={len(b)}&at={at}", content=moov)
    P = c.post(f"/m/{mid}/part?start=5&length=40").json()
    c.put(f"/m/{mid}/piece?i=0", content=b"".join(b[x:y] for x, y in P["ranges"])[:P["piece"]])
    assert sent(c, mid, b)["done"]
    assert MatchFiles("local", mid, tmp_path).path("original").read_bytes() == b


def test_a_broken_index_falls_back_to_the_whole_file(ctx, tmp_path):
    c, _, _ = ctx
    _, moov = index(film(tmp_path / "a.mov"))
    mid = match(c, player(c))
    for bad in (b"", b"x" * 400, moov[:-50], moov[:300] + b"\xff" * (len(moov) - 300)):
        assert c.post(f"/m/{mid}/index?size=99999999&at=40", content=bad).status_code == 422
    assert c.post(f"/m/{mid}/part?start=0&length=600").status_code == 409
    with pytest.raises(mp4part.NoIndex):
        mp4part.tracks(moov[:200])
