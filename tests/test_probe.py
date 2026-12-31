"""قراءة معلومات الفيديو بدون ffprobe تطلع نفس قراءته."""

import subprocess

import pytest

from padel import ingest


@pytest.mark.parametrize("args,turn", [(["-f", "lavfi", "-i", "testsrc=s=640x360:r=25:d=2", "-f", "lavfi", "-i", "sine=d=2"], ""), (["-f", "lavfi", "-i", "testsrc=s=320x240:r=30000/1001:d=2"], "90")])
def test_same_answer_without_ffprobe(tmp_path, args, turn):
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    subprocess.run(["ffmpeg", "-v", "error", *args, "-pix_fmt", "yuv420p", str(a)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", *(["-display_rotation", turn] if turn else []), "-i", str(a), "-c", "copy", str(b)], check=True)
    x, y = ingest.probe(b), ingest._probe_plain(b)
    assert (x.width, x.height, x.has_audio, x.codec, x.vfr) == (y.width, y.height, y.has_audio, y.codec, y.vfr)
    assert abs(x.fps - y.fps) < 0.01 and abs(x.duration - y.duration) < 0.02 and (not turn or x.height > x.width)


def test_not_a_video_says_so(tmp_path):
    (tmp_path / "x.mp4").write_text("not a video")
    with pytest.raises(ingest.BadVideo):
        ingest._probe_plain(tmp_path / "x.mp4")
