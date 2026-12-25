"""المحلل يشوف صور كل نقطة ويحكم عليها. اختيار النقاط والتكلفة بالكود."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from ..players import Window
from ..storage import MatchFiles
from .claude import Budget, Claude, CoachError, OverBudget, image_tokens
from .images import rally_images, to_block
from .schema import RallyReview

RUBRIC = Path(__file__).with_name("rubric.md").read_text(encoding="utf-8")
REPORT_RESERVE = 1.0   # نحفظ مبلغ للتقرير النهائي
MAX_TOKENS = 5000


def choose(rallies: list[dict], limit: int = 90) -> list[dict]:
    """نقاط موزعة على المباراة كلها، مع أفضلية للي ضربت فيها أكثر أو أنهيتها."""
    ok = [r for r in rallies if r.get("me") is not None and r["me_conf"] >= 0.6 and any(s["player"] == r["me"] for s in r["shots"])]
    if len(ok) <= limit:
        return ok
    score = lambda r: sum(s["player"] == r["me"] for s in r["shots"]) + 2 * (r["shots"][-1]["player"] == r["me"]) + r["conf"]
    out, n = [], len(ok) / limit
    for i in range(limit):
        out.append(max(ok[int(i * n):max(int((i + 1) * n), int(i * n) + 1)], key=score))
    return out


def one(files: MatchFiles, rally: dict, who: str, size: tuple[int, int], claude: Claude) -> dict | None:
    r = dict(rally, shots=_cap(rally))
    tr = Window.load(files.path(f"rallies/{rally['id']}.npz")).tracks
    ims, ids = rally_images(files.path("video.mp4"), r, tr, size)
    if not ids:
        return None
    body: list[dict] = [{"type": "text", "text": f"{who}\nنقطة رقمها {rally['id']}. هو في الجهة {'البعيدة عن' if rally['end'] == 'far' else 'القريبة من'} الكاميرا. "
                         f"قيّم الضربات من #1 إلى #{len(ids)}، وبعدها نتيجة النقطة."}]
    tok = len(RUBRIC) // 2 + 1800
    for cap, im in ims:
        body += [{"type": "text", "text": cap}, to_block(im)]
        tok += image_tokens(im.shape[1], im.shape[0]) + 40
    a = claude.ask(RUBRIC, body, RallyReview, MAX_TOKENS, "medium", tok)
    d = a.model_dump()
    seen, shots = set(), []
    for s in d["shots"]:
        if 1 <= s["n"] <= len(ids) and s["n"] not in seen:
            seen.add(s["n"])
            s["quality"] = min(5, max(1, s["quality"]))
            shots.append(dict(s, id=ids[s["n"] - 1]))
    d["shots"] = shots
    h = d.pop("highlight_shot")
    d["highlight_id"] = ids[h - 1] if 1 <= h <= len(ids) else None
    return d


def _cap(r: dict, n: int = 8) -> list[dict]:
    mine = [s for s in r["shots"] if s["player"] == r["me"]]
    drop = {s["id"] for s in mine[:-n]}
    return [s for s in r["shots"] if s["id"] not in drop]


def review_all(files: MatchFiles, analysis: dict, who: str, claude: Claude, tick: Callable[[float], None]) -> tuple[dict, list[str]]:
    """يرجع (المراجعات، ملاحظات). يحفظ بعد كل نقطة، فلو انقطع يكمل بدون ما يدفع مرتين."""
    done: dict = files.read_json("reviews.json", {})
    sig = lambda r: f"{r['t0']:.1f}/{r['me']}/{len(r['shots'])}"
    now = {r["id"]: sig(r) for r in analysis["rallies"]}
    done = {k: v for k, v in done.items() if now.get(k) == v.get("sig")}   # لو تغير مكانك أو النقطة، نراجعها من جديد
    todo = [r for r in choose(analysis["rallies"]) if r["id"] not in done]
    b: Budget = claude.budget
    limit, b.limit = b.limit, max(0.0, b.limit - REPORT_RESERVE)
    failed, stopped, fatal = 0, False, None
    try:
        with ThreadPoolExecutor(4) as ex:
            fs = [(r["id"], ex.submit(one, files, r, who, tuple(analysis["size"]), claude)) for r in todo]
            for i, (rid, f) in enumerate(fs):
                if f.cancelled():
                    continue
                try:
                    v = f.result()
                    if v:
                        done[rid] = dict(v, sig=now[rid])
                        files.write_json("reviews.json", done)
                except OverBudget:
                    stopped = True
                except CoachError as e:
                    failed += fatal is None
                    if any(w in str(e) for w in ("مفتاح", "رصيد", "المفتاح")):
                        fatal = fatal or e
                        for _, q in fs[i + 1:]:      # ما نبدأ غيرها. واللي بدت ونجحت مدفوعة، فناخذها
                            q.cancel()
                try:
                    tick((i + 1) / len(fs))
                except BaseException:      # المباراة انحذفت: ما ندفع على الباقي
                    ex.shutdown(wait=False, cancel_futures=True)
                    raise
    finally:
        b.limit = limit
    notes = []
    if fatal:
        if not done:
            raise fatal
        notes.append(f"{fatal} راجعنا {len(done)} نقطة بس.")
    if stopped:
        notes.append("وقفنا مراجعة النقاط عند سقف التكلفة، فبعض النقاط ما انراجعت.")
    if failed:
        notes.append(f"{failed} نقاط ما قدر المحلل يراجعها.")
    return dict(sorted(done.items())), notes


def digest(reviews: dict, limit: int = 140) -> str:
    """ملخص مضغوط للمراجعات يدخل في طلب التقرير."""
    rows = []
    for rid, r in reviews.items():
        rows.append(json.dumps(dict(id=rid, win=r["winner"], by=r["ended_by"], how=r["how"], sure=r["outcome_sure"], c=r["comment"]), ensure_ascii=False))
        for s in r["shots"]:
            if s["kind"] != "not_a_shot" and s["sure"] != "low" and (s["quality"] != 3 or s["cause"] != "none" or s["better"] != "none"):
                rows.append("  " + json.dumps(dict(id=s["id"], k=s["kind"], q=s["quality"], cause=s["cause"], better=s["better"], c=s["note"]), ensure_ascii=False))
    return "\n".join(rows[:limit * 4])
