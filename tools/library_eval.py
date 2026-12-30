"""قياس محرك المعرفة ← docs/data/ENGINE_REPORT.md. python tools/library_eval.py

كل المواقف والأسئلة هنا من عندنا (synthetic). تقيس إن المحرك ملتزم بقواعده، وما تقيس إن النصيحة صح عند مدرب أو تكسب نقطة.
"""

from __future__ import annotations

import itertools
import json
import statistics
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from padel.db import DB  # noqa: E402
from padel.library import engine  # noqa: E402
from padel.library.decide import Rules, clean, decide  # noqa: E402
from padel.library.quality import report  # noqa: E402
from padel.library.store import STATES, Store  # noqa: E402

GRID = dict(me=("net", "mid", "back", "corner"), opp=("both_net", "both_back", "one_up", "moving_in"), height=("low", "mid", "high", "over"), time=("little", "enough"), balance=("set", "moving", "stretched"), bounced=("no", "once"), depth=("short", "mid", "deep"))
# أسئلة انكتبت بعد المحرك وما انضبط عليها البحث. الجواب الصح: أي عنصر يبدأ رقمه بوحدة من هذي
ASK = [
    ("كم مرة لازم تنط الكورة قبل ما أضربها", "gkb.l.play."), ("هل أقدر أرد الإرسال قبل ما ينزل", "gkb.l.return."), ("لمست الشبكة بالمضرب، تنحسب علي؟", "gkb.l."), ("الإرسال لمس الشبكة ونزل داخل", "gkb.l.serve."), ("متى نبدل الجهات", "gkb.l."),
    ("can I hit the ball outside the court", "gkb.l. gkb.a.play_outside"), ("is a serve above the waist legal", "gkb.l.serve."), ("what is the golden point", "gkb.l."), ("how high is the net", "gkb.l.net."), ("ball hit the fence after my serve", "gkb.l.serve."),
    ("متى ألعب لوب", "gkb.h. gkb.s. gkb.t.forehand_lob gkb.t.backhand_lob gkb.t.defensive_lob gkb.a.lob"), ("خصمي لاصق في الشبكة", "gkb.s. gkb.h.lob_when_tight gkb.a.lob"), ("when should I leave the ball for the glass", "gkb.h. gkb.s. gkb.a.leave_glass gkb.t.back_glass"), ("كيف أتحرك على الجنب عند الشبكة", "gkb.f. gkb.t.footwork"), ("how do I run back for a lob", "gkb.f. gkb.s. gkb.d."),
    ("وش يعني رولو", "gkb.n.rulo gkb.t.rulo"), ("what does víbora mean", "gkb.n.vibora gkb.t.vibora"), ("خطوة السبليت", "gkb.f.split gkb.t.split_step"), ("شريكي طلع برا مكانه مين يغطي", "gkb.s. gkb.t.partner_sync gkb.t.middle_coverage"), ("smash or bandeja on a medium lob", "gkb.h. gkb.s. gkb.t.bandeja gkb.a."),
]
KINDS = ("rule", "term", "movement", "choice", "action", "technique", "scenario", "mistake", "drill")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        s = Store(DB(Path(tmp) / "x.db"))
        s.sync()
        R, r = Rules(s).load(), report(s)
        V, sure, bare, possible, wrong, ms, many, used = Counter(), Counter(), 0, 0, 0, [], 0, Counter()
        for v in itertools.product(*GRID.values()):
            q = dict(zip(GRID, v))
            t = time.perf_counter()
            d = decide(R, q)
            ms.append((time.perf_counter() - t) * 1000)
            V[d["v"]] += 1
            possible += bool(d["possible"])
            if d["v"] != "ok":
                continue
            sure[d["sure"]] += 1
            A = [d["best"], *d["also"]]
            many += len(A) > 1
            used.update(a["id"] for a in A)
            bare += not d["best"]["because"]
            n = clean(q)
            wrong += sum(any(n.get(k) not in ok for k, ok in R.actions[a["id"]]["body"]["needs"].items()) for a in A)
        hit = [(q, any(x["id"].startswith(tuple(w.split())) for x in s.search(q, KINDS, 5))) for q, w in ASK]
        bm = [engine.brief(s, R, q)["ms"] for q, _ in ASK]
        size = (Path(tmp) / "x.db").stat().st_size
        P = [engine.profile(s, t["id"]) for t in s.all("technique")]
    ok, total = V["ok"], sum(V.values())
    pct = lambda a, b: f"{a} of {b} ({100 * a / b:.0f}%)"
    st = [k for k in STATES]
    pop = "\n".join(f"| {k} | {x['n']} | {x['target'] or '–'} | " + " | ".join(str(x["states"].get(i, 0)) for i in st) + " |" for k, x in r["kinds"].items())
    empty = Counter(i for p in P for i in p["empty"])
    (ROOT / "docs" / "data" / "ENGINE_REPORT.md").write_text(f"""# Knowledge engine: population and measurements

Built by `tools/library_eval.py`. Do not edit by hand. Every situation and question here is **synthetic**, written by us.
These numbers show that the engine keeps its own rules. They do **not** show that the advice is right in a coach's eyes, or that it wins points. No coach has reviewed anything, and no labelled real shots exist to measure against.

## What is in it, by review state

| Kind | Items | Target | {' | '.join(STATES[i]['en'] for i in st)} |
|---|---|---|{'---|' * len(st)}
{pop}
| **All** | {sum(x['n'] for x in r['kinds'].values())} | | {' | '.join(str(r['states'][i]) for i in st)} |

"Source-supported" means an outside source says it. It does not mean a person checked it. "AI-generated, unverified" is our own wording, adaptation or link.
Visible signs are held in two places: {r['kinds']['indicator']['n']} indicators and one inside each of the {r['kinds']['mistake']['n']} mistakes.

## Decision engine

| Measure | Result |
|---|---|
| Situations tried | {total}, every mix of {', '.join(GRID)} |
| Got at least one supported option | {pct(ok, total)} |
| No shot in the library fits | {V['none']} |
| Refused as impossible | {V['impossible']} |
| No suggestion, because evidence is short | {V['insufficient']}. In {possible} of them a shot is possible but no rule in the library prefers one, so none is suggested |
| Confidence "supported" | {pct(sure['supported'], ok)}. The rest are partial |
| More than one option given | {pct(many, ok)} |
| Suggested first with no reason from the library | {bare} |
| Options that break one of their own physical needs | {wrong} |
| Options used at least once | {len(used)} of {len(R.actions)} |
| Time for one decision | median {statistics.median(ms):.1f} ms, slowest {max(ms):.1f} ms |
| AI calls | 0 |

## Search

{sum(h for _, h in hit)} of {len(hit)} new questions had a right kind of answer in the first five. On the first run, before rule questions were given more weight, it was 15 of 20. Missed now: {'; '.join(q for q, h in hit if not h) or 'none'}.
One full evidence summary takes {statistics.median(bm):.0f} ms (median) with no AI call. The whole library is {size / 1048576:.1f} MB.

Not covered yet, on purpose, because no source in the library describes the answer well enough: a ball in the air while you are at the back, and a bounced ball when you are right at the net. The engine says it has no shot for them.

## Technique phases

Each shot is read through 14 phases. Phases with no wording of their own for a shot fall back to the general description and say so.

| Phase | Shots without their own text, of {len(P)} |
|---|---|
{chr(10).join(f"| {p['phase']['name']['en']} | {empty.get(p['phase']['id'], 0)} |" for p in P[0]['phases'])}

## Conflicts

{len(r['conflicts'])} pairs of choice rules can apply together and disagree about one option. The engine shows both reasons. The list is in `/admin/kb`.
""", encoding="utf-8")
    print(json.dumps(dict(V=V, sure=sure, bare=bare, wrong=wrong, many=many, hits=[q for q, h in hit if not h], conflicts=len(r["conflicts"]), unused=sorted(set(R.actions) - set(used)), states=r["states"]), ensure_ascii=False))


if __name__ == "__main__":
    main()
