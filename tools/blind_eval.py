"""اختبار على مقاطع ما شافها النظام. python tools/blind_eval.py run مجلد_المقاطع مجلد_العمل
ثم: python tools/blind_eval.py score answers.csv مجلد_العمل

run: يحلل كل مقطع باسم محايد (clip-01 …) وما ياخذ إلا مكان اللاعب ويده. ما يقرأ الإجابات أبدًا، ويرفض يشتغل إذا كانت مع المقاطع.
  المجلد فيه الفيديوهات وملف taps.csv: file,t,x,y,hand,net   (وين اللاعب في الصورة من 0 إلى 1، ويده، وnet: up أو down)
score: يقارن بعد ما خلص التحليل. answers.csv سطر لكل ضربة، كتبه مدرب ما شاف جوابنا:
  file,t,kind,fault,option,glass,split,readable,who,case
  fault   مفتاح السبب (no_stop late_racket one_reach choice no_time) أو none، وoption الخيارات المقبولة مفصولة بمسافة، وglass: yes أو no (هل كان ينفع)
  split: yes أو no أو ?، وreadable: yes أو no (هل يقدر إنسان يحكم من المقطع)، وcase من CASES
اللي ما كتبه المدرب يطلع null. وما نقول نسبة إذا العدد أقل من 10.
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

NEED = 10
CASES = ("correct_technique", "wrong_technique", "good_choice_bad_execution", "bad_choice_good_execution", "footwork", "overhead", "volley", "glass_defence", "shallow_ball", "ambiguous")
VIDEO = (".mp4", ".mov", ".m4v")


def rows(p: Path) -> list[dict]:
    return list(csv.DictReader(p.read_text("utf-8-sig").splitlines()))


def run(src: Path, work: Path) -> dict:
    from padel import config
    config.DATA_DIR = work
    from padel.clip import run as R
    from padel.storage import MatchFiles
    if any("answer" in p.name.lower() or "label" in p.name.lower() for p in src.iterdir()):
        raise SystemExit("شل ملف الإجابات من مجلد المقاطع. التحليل لازم يكون أعمى.")
    names = {}
    work.mkdir(parents=True, exist_ok=True)
    for i, x in enumerate(rows(src / "taps.csv"), 1):
        name = f"clip-{i:02d}"
        f = MatchFiles("blind", name)
        shutil.rmtree(f.dir, ignore_errors=True)
        f.ensure()
        tmp = work / f"{name}{Path(x['file']).suffix}"              # الاسم الأصلي ما يوصل للتحليل
        shutil.copy(src / x["file"], tmp)
        t0 = time.time()
        try:
            R.prepare(f, tmp)
            R.analyze(f, dict(name="لاعب", hand=x["hand"], side="left", lang="ar"), dict(kind="clip", shot="auto", net=x["net"]), dict(taps=[dict(t=float(x["t"]), x=float(x["x"]), y=float(x["y"]))]))
            names[x["file"]] = dict(clip=name, seconds=round(time.time() - t0, 1), error="")
        except Exception as e:  # noqa: BLE001 - نسجله ونكمل الباقي
            names[x["file"]] = dict(clip=name, seconds=round(time.time() - t0, 1), error=str(e)[:200])
    (work / "names.json").write_text(json.dumps(names, ensure_ascii=False, indent=1), "utf-8")
    return names


def part(a: int, b: int) -> dict:
    return dict(n=a, of=b, rate=round(a / b, 2) if b >= NEED else None)


def score(A: list[dict], reports: dict[str, dict], names: dict[str, dict]) -> dict:
    """A الإجابات، وreports: {file: clip.json}."""
    kind, fault, option, glass, split, quiet, off = ([] for _ in range(7))
    false = impossible = unsupported = said = lost = clean = 0
    for x in A:
        r = reports.get(x["file"])
        s = min(r["shots"], key=lambda s: abs(s["t"] - float(x["t"])), default=None) if r else None
        if s is None or abs(s["t"] - float(x["t"])) > 0.35:
            lost += 1
            continue
        off.append(abs(s["t"] - float(x["t"])))
        q = s.get("read") or {}
        o, c, m = (q.get(k) or {} for k in ("options", "cause", "moves"))
        if x.get("kind"):
            kind.append(s["kind"] == x["kind"])
        known = c.get("v") in ("found", "none")
        if x.get("readable") == "no":
            quiet.append(not known)                 # الصح هنا إننا نسكت
        if x.get("fault") and known:
            fault.append((c.get("first") or "none") == x["fault"])
            if x["fault"] == "none":
                clean += 1
                false += c.get("v") == "found"
        if o.get("best"):
            said += 1
            impossible += o["all"][o["best"]]["ease"] not in ("easy", "hurry")
            unsupported += not any(k["type"] == f"option.{o['best']}" and k["status"] == "ok" for k in q.get("claims") or [])
            if x.get("option"):
                option.append(o["best"] in x["option"].split())
        if x.get("glass") in ("yes", "no") and o.get("glass", {}).get("v") not in (None, "insufficient"):
            glass.append((o["glass"]["v"] == "supported") == (x["glass"] == "yes"))
        if x.get("split") in ("yes", "no") and m.get("split") in ("yes", "no"):
            split.append(m["split"] == x["split"])
    yes = lambda L: part(sum(L), len(L))
    have = {x.get("case") for x in A}
    return dict(shots=len(A), found=part(len(off), len(A)), missed=lost, contact_error_s=round(sorted(off)[len(off) // 2], 3) if off else None, shot_type=yes(kind), cause_agrees_with_coach=yes(fault), option_agrees_with_coach=yes(option), glass_agrees=yes(glass), split_step_agrees=yes(split),
                false_corrections=part(false, clean), impossible_recommendations=part(impossible, said), unsupported_recommendations=part(unsupported, said), quiet_when_it_should_be=yes(quiet), seconds=[v["seconds"] for v in names.values()], paid_usd=0.0,
                missing_cases=[c for c in CASES if c not in have], judged_by=sorted({x.get("who") or "?" for x in A}), enough=len({x["file"] for x in A}) >= NEED)


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in ("run", "score"):
        sys.exit(__doc__)
    a, b = Path(sys.argv[2]), Path(sys.argv[3])
    if sys.argv[1] == "run":
        print(json.dumps(run(a, b), ensure_ascii=False, indent=1))
    else:
        N = json.loads((b / "names.json").read_text("utf-8"))
        P = {k: next(b.rglob(f"{v['clip']}/clip.json"), None) for k, v in N.items()}
        print(json.dumps(score(rows(a), {k: json.loads(p.read_text("utf-8")) for k, p in P.items() if p}, N), ensure_ascii=False, indent=1))
