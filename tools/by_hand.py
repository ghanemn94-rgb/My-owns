"""تحليل مقطع بدون مفتاح Claude API: الكود يقيس ويطلع الصور، والمراجع يكتب ردوده في ملفات بنفس شكل ردود المحلل.

python tools/by_hand.py start <فيديو أو رابط Drive> --side right --hand right [--name ..] [--injury knee,back]
    يجهز الفيديو ويحفظ لقطات عليها مسطرة في hand/frames.jpg عشان نحدد اللاعب والملعب. يطبع رقم المقطع.
python tools/by_hand.py track <رقم> --tap وقت,x,y [--tap ..] [--court far_left=x,y ..]
    يحلل ويحفظ أسئلة كل نقطة وصورها في hand/<النقطة>.txt و hand/<النقطة>-N.jpg. بدون --court ما فيه تحليل تمركز.
python tools/by_hand.py write <رقم>
    يقرأ hand/<النقطة>.json بشكل RallyReview، وبعدها hand/report.json بشكل ReportText، ويكتب التقرير وفيديو الكوتش.
"""

import argparse
import base64
import json
import re
import secrets
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2                                                        # noqa: E402
import numpy as np                                                # noqa: E402
from pydantic import ValidationError                              # noqa: E402

from padel import config, ingest, pipeline, talkvideo             # noqa: E402
from padel.coach import review, run                               # noqa: E402
from padel.coach.claude import Budget, CoachError                 # noqa: E402
from padel.coach.schema import RallyReview                        # noqa: E402
from padel.profile import MatchContext, Profile                   # noqa: E402
from padel.storage import MatchFiles                              # noqa: E402


class Missing(Exception):
    """رد ناقص أو شكله غلط. نوقف وما نكمل بتقرير ناقص."""


class Hand:
    """يحل محل Claude: يحفظ السؤال وصوره، ويرجع الرد من ملف JSON. asking = نجمع الأسئلة بس."""

    def __init__(self, folder: Path, asking: bool = False):
        self.folder, self.asking, self.budget, self.tries = folder, asking, Budget(1e9), 0

    def ask(self, system, content, schema, *a, **k):
        text = "\n".join(c["text"] for c in content if c["type"] == "text")
        name = re.search(r"نقطة رقمها (\w+)", text).group(1) if schema is RallyReview else "report"
        p = self.folder / f"{name}.json"
        self.tries += name == "report"
        if name == "report" and self.tries > 1:      # الطلب الثاني معناه إن الفحص لقى أخطاء في النص
            raise Missing(f"صلّح {p}:\n" + text.split("محاولتك السابقة فيها أخطاء.")[1].split("المحاولة السابقة:")[0])
        (self.folder / f"{name}.txt").write_text(f"{system}\n\n{text}\n\nالشكل المطلوب:\n{json.dumps(schema.model_json_schema(), ensure_ascii=False)}", encoding="utf-8")
        for i, c in enumerate(c for c in content if c["type"] == "image"):
            (self.folder / f"{name}-{i + 1}.jpg").write_bytes(base64.b64decode(c["source"]["data"]))
        if self.asking:
            raise CoachError("ننتظر المراجعة")
        if not p.exists():
            raise Missing(f"ناقص {p}. السؤال في {name}.txt")
        try:
            return schema.model_validate_json(p.read_text(encoding="utf-8"))
        except ValidationError as e:
            raise Missing(f"شكل {p.name} غلط: {e}") from e


def _files(mid: str) -> MatchFiles:
    f = MatchFiles(config.DEFAULT_OWNER, mid)
    if not f.has("ask.json"):
        raise SystemExit(f"ما لقينا المقطع {mid} في {config.DATA_DIR}")
    return f


def _tick():
    last = [0.0]

    def tick(stage: str, p: float) -> None:
        if time.time() - last[0] > 10:
            last[0] = time.time()
            print(f"  {stage} {p:.0%}", flush=True)
    return tick


def ruler(im: np.ndarray, t: float) -> np.ndarray:
    """نسب من 0 إلى 1 على الأطراف، عشان نقرأ مكان اللاعب من الصورة."""
    h, w = im.shape[:2]
    im = im.copy()
    for i in range(1, 10):
        x, y = w * i // 10, h * i // 10
        cv2.line(im, (x, 0), (x, h), (255, 255, 255), 1)
        cv2.line(im, (0, y), (w, y), (255, 255, 255), 1)
        for s, at in ((f".{i}", (x + 4, 24)), (f".{i}", (4, y - 4))):
            cv2.putText(im, s, at, cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
            cv2.putText(im, s, at, cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    cv2.putText(im, f"t={t:.1f}", (w // 2 - 60, h - 14), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 6)
    cv2.putText(im, f"t={t:.1f}", (w // 2 - 60, h - 14), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
    return im


def start(x: argparse.Namespace) -> None:
    who = Profile(name=x.name, side=x.side, hand=x.hand, injuries=[i for i in x.injury.split(",") if i])
    f = MatchFiles(config.DEFAULT_OWNER, secrets.token_hex(8)).ensure()
    src = Path(x.video)
    if x.video.startswith("http"):
        from web.jobs import fetch_drive

        src = f.path("source.bin")
        fetch_drive(x.video, src, lambda p: None)
    if not src.exists():
        raise SystemExit(f"ما لقينا {src}")
    q = pipeline.prepare(f, src, _tick())
    f.write_json("ask.json", who.model_dump())
    f.path("hand").mkdir(exist_ok=True)
    v = f.path("video.mp4")
    ts = [round(t, 1) for t in np.linspace(0.3, max(0.4, q["duration"] - 0.4), 6)]
    ims = [ruler(cv2.resize(ingest.frame_at(v, t), (960, round(960 * q["size"][1] / q["size"][0]))), t) for t in ts]
    cv2.imwrite(str(f.path("hand/frames.jpg")), np.concatenate([np.concatenate(ims[i:i + 2], 1) for i in (0, 2, 4)], 0))
    print(json.dumps({k: q[k] for k in ("duration", "size", "fixed", "court", "court_conf", "notes")}, ensure_ascii=False))
    print(f"رقم المقطع: {f.dir.name}\nاللقطات: {f.path('hand/frames.jpg')}")


def track(x: argparse.Namespace) -> None:
    f = _files(x.match)
    w, h = f.read_json("view.json")["size"]
    pts = {k: [float(v) * s for v, s in zip(p.split(","), (w, h))] for k, p in (c.split("=") for c in x.court)}
    taps = [dict(zip("txy", map(float, t.split(",")))) for t in x.tap]
    who = f.read_json("ask.json")
    A = pipeline.analyze(f, who, MatchContext().model_dump(), dict(court_points=pts, no_court=not pts, taps=taps), tick=_tick())
    for p in f.path("hand").glob("r*"):      # أسئلة تحليل سابق. الردود اللي نقطتها باقية ما تنمسح
        if p.suffix != ".json" and p.name[:6] != "report":
            p.unlink()
    f.path("reviews.json").unlink(missing_ok=True)
    try:
        review.review_all(f, A, run.who_text(who, A), Hand(f.path("hand"), asking=True), lambda p: None)
    except CoachError:
        pass
    print(f"فئة التصوير {A['grade']}، نقاط {len(A['rallies'])}، ضرباتك {A['my_shots']}، نتأكد منها {len(A['ask'])}، وقت التحليل {A['seconds']} ث")
    for r in A["rallies"]:
        n = sum(s["player"] == r["me"] for s in r["shots"])
        print(f"  {r['id']}  {r['t0']:.1f}–{r['t1']:.1f} ث  ضربات {len(r['shots'])}، منها لك {n}، ثقة {r['me_conf']:.2f}")
    print(f"الأسئلة في {f.path('hand')}")


def write(x: argparse.Namespace) -> None:
    f = _files(x.match)
    f.path("reviews.json").unlink(missing_ok=True)      # ردودك في الملفات هي المرجع، ولو عدلتها ناخذ الجديد
    try:
        r = run.coach(f, f.read_json("ask.json"), MatchContext().model_dump(), client=Hand(f.path("hand")), tick=_tick())
    except Missing as e:
        raise SystemExit(str(e))
    print(f"التقرير جاهز: {r['text']['headline']}\nالمقاطع {len(r['clips'])}، الملاحظات {r['notes']}")
    if not x.no_video:
        print("الفيديو:", talkvideo.make(f, r, lambda p: None))


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = a.add_subparsers(dest="cmd", required=True)
    p = s.add_parser("start")
    p.add_argument("video")
    p.add_argument("--side", required=True, choices=["right", "left"])
    p.add_argument("--hand", required=True, choices=["right", "left"])
    p.add_argument("--name", default="أنت")
    p.add_argument("--injury", default="")
    p.set_defaults(fn=start)
    p = s.add_parser("track")
    p.add_argument("match")
    p.add_argument("--tap", action="append", required=True)
    p.add_argument("--court", action="append", default=[])
    p.set_defaults(fn=track)
    p = s.add_parser("write")
    p.add_argument("match")
    p.add_argument("--no-video", action="store_true")
    p.set_defaults(fn=write)
    x = a.parse_args()
    x.fn(x)


if __name__ == "__main__":
    main()
