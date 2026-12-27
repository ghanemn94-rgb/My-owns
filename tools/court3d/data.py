"""من PadelTracker100 إلى ملفات صغيرة يقراها الباقي: النقاط والأجسام والكرة، وترتيب لقطات مباراة النموذج."""

import json
import sys
from pathlib import Path

import numpy as np

CLIPS = dict(
    c01=(0, 17.93), c02=(175.3, 206.6), c04=(67.23, 72.73), c05=(141.7, 147.2), c06=(158.57, 164.07), c07=(57.83, 63.33)
)  # أوقات مقاطع التقرير في مباراة النموذج
DEAD, RALLIES = 180, 9  # لقطات الوقت الميت بعد كل نقطة، وعدد النقاط


def main(labels: Path) -> None:
    from padel.benchmark import pt100
    from padel.tracks import fill_gaps

    from place import HOME

    for k, n in zip("FM", pt100.MATCHES):
        m = pt100.load(labels, n)
        tr, H = m["tracks"], np.array(json.loads((labels / f"{n}_homography.json").read_text())["homography"][0]["H"])
        R = [dict(a=int(a), b=int(b), hits=[(int(f), int(p), str(s[0])) for s, (p, f, _) in zip(r, pt100.hitters(m, r))]) for a, b, r in pt100.rallies(m)]
        np.savez(
            HOME / f"w/{k}.npz", kps=tr.kps.astype(np.float32), fill=fill_gaps(tr.kps[..., :2], 20).astype(np.float32), xy=tr.xy, h=tr.height_px, ball=m["ball"], H=H
        )
        (HOME / f"w/{k}.json").write_text(json.dumps(R))
        if k == "F":  # نفس ترتيب tools/synth.py. اللقطة السالبة وقت ميت
            plan = [f for r in R[:RALLIES] for f in [*range(max(0, r["a"] - 15), r["b"]), *[-1] * DEAD]]
            (HOME / "w/demo.json").write_text(json.dumps(dict(plan=plan)))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
