"""دقة تحليل المقاطع مقابل وصف كتبه إنسان. python tools/clip_eval.py labels.csv مجلد_التقارير

labels.csv، سطر لكل ضربة حقيقية: clip,t,kind,faults,who,split
  clip   اسم مجلد التقرير (فيه clip.json وreport.json)، t لحظة الضربة بالثانية، kind نوعها
  faults مفاتيح الفحوص الغلط مفصولة بمسافة. اتركه فاضي إذا ما فيه، و? إذا الواصف ما قدر يحكم
  who    مين وصفها: coach أو player أو ai
  split  tuned إذا ضبطنا القواعد عليها، test إذا ما شفناها قبل. الدقة اللي تنقال للناس من test بس
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

NEAR = 0.35          # ثانية: أبعد فرق عشان نعتبرها نفس الضربة
ENOUGH = 30          # أقل من كذا ضربات ما نقول نسبة


def score(labels: list[dict], reports: dict[str, dict]) -> dict:
    """labels لتقسيمة وحدة. reports: {clip: clip.json}."""
    by, off, types, sure = defaultdict(list), [], Counter(), Counter()
    hit = false = miss = quiet = extra = lost = 0
    for x in labels:
        by[x["clip"]].append(x)
    for clip, L in by.items():
        S = list(reports[clip]["shots"])
        for x in sorted(L, key=lambda x: float(x["t"])):
            s = min(S, key=lambda s: abs(s["t"] - float(x["t"])), default=None)
            if s is None or abs(s["t"] - float(x["t"])) > NEAR:
                lost += 1
                continue
            S.remove(s)
            off.append(abs(s["t"] - float(x["t"])))
            types[x["kind"], s["kind"]] += 1
            sure[bool(s["sure"]), x["kind"] == s["kind"]] += 1
            if x["faults"].strip() == "?":
                continue
            real, C = set(x["faults"].split()), s["checks"]
            said = {k for k, c in C.items() if c["v"] == "issue"}
            hit += len(said & real)
            false += len(said - real)
            quiet += sum(k not in C or C[k]["v"] == "unknown" for k in real)       # سكتنا عنه، وقلنا ما ندري
            miss += sum(k in C and C[k]["v"] == "ok" for k in real)                # قلنا سليم وهو غلط
        extra += len(S)
    part = lambda a, b: dict(n=a, of=b, rate=round(a / b, 2) if b >= ENOUGH else None)
    kinds = sorted({k for p in types for k in p})
    return dict(shots=len(labels), found=part(len(off), len(labels)), missed_shots=lost, extra_shots=extra, contact_error_s=dict(median=round(sorted(off)[len(off) // 2], 3), worst=round(max(off), 3)) if off else None,
                type=part(sum(v for (a, b), v in types.items() if a == b), len(off)), wrong_but_certain=sure[True, False], confusion={f"{a}>{b}": v for (a, b), v in sorted(types.items())},
                per_type={k: dict(precision=part(types[k, k], sum(types[a, k] for a in kinds)), recall=part(types[k, k], sum(types[k, b] for b in kinds))) for k in kinds},
                faults=dict(precision=part(hit, hit + false), recall=part(hit, hit + quiet + miss), false_corrections=false, said_ok_but_wrong=miss, said_unknown=quiet),
                coverage=part(*(sum(sum(c["v"] != "unknown" for c in s["checks"].values()) if i == 0 else len(s["checks"]) for r in reports.values() for s in r["shots"]) for i in (0, 1))))


def main(labels: Path, folder: Path) -> dict:
    L = list(csv.DictReader(labels.read_text("utf-8-sig").splitlines()))
    out = {}
    for split in sorted({x["split"] for x in L}):
        P = [x for x in L if x["split"] == split]
        R = {c: json.loads((folder / c / "clip.json").read_text("utf-8")) for c in {x["clip"] for x in P}}
        out[split] = score(P, R) | dict(labelled_by=dict(Counter(x["who"] for x in P)), seconds=[r["seconds"] for r in R.values()])
    return out


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    r = main(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(r, ensure_ascii=False, indent=1))
    if "test" not in r:
        print("\nكل الضربات ضبطنا عليها القواعد، فهذا مو قياس دقة.")
    print(f"\nالنسبة تطلع null إذا العدد أقل من {ENOUGH}.")
