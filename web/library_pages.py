"""صفحات المكتبة للاعب، والحصة الجاهزة، ولوحة الإدارة."""

from __future__ import annotations

import json
import os
import threading
import time
from urllib.parse import quote

from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

from padel import dna, knowledge as K
from padel.library import CATS, KINDS, RELS, STATE as SITUATION, coach, plan, quality
from padel.library.decide import KEYS, Rules, decide
from padel.library.store import EVIDENCE, STATES, STATUS, Store, state

from .i18n import t

CAT = {
    "ground": dict(ar="الضربات الأرضية", en="Groundstrokes"), "volley": dict(ar="الفولي", en="Volley"), "smash": dict(ar="السماش", en="Smash"), "bandeja": dict(ar="البانديخا", en="Bandeja"), "vibora": dict(ar="الفيبورا", en="Vibora"),
    "overhead": dict(ar="ضربات عالية ثانية", en="Other overheads"), "lob": dict(ar="اللوب", en="Lob"), "glass": dict(ar="الزجاج والزوايا", en="Glass and corners"), "transition": dict(ar="من ورا للشبكة", en="From back to net"),
    "serve": dict(ar="الإرسال", en="Serve"), "return": dict(ar="رد الإرسال", en="Return"), "movement": dict(ar="الحركة", en="Movement"), "position": dict(ar="المكان والشريك", en="Position and partner"), "fitness": dict(ar="اللياقة", en="Fitness"), "general": dict(ar="عام", en="General"),
    "rules": dict(ar="القوانين الرسمية", en="Official rules"), "court": dict(ar="مناطق الملعب", en="Court zones"), "terms": dict(ar="أسماء الضربات", en="Shot names"),
}
KIND = {
    "technique": dict(ar="الضربات", en="Shots"), "mistake": dict(ar="الأخطاء", en="Mistakes"), "cause": dict(ar="الأسباب", en="Causes"), "correction": dict(ar="التصحيحات", en="Corrections"), "drill": dict(ar="التمارين", en="Drills"), "scenario": dict(ar="المواقف", en="Situations"),
    "metric": dict(ar="القياسات", en="Measures"), "study": dict(ar="الدراسات", en="Studies"), "video": dict(ar="الفيديوهات", en="Videos"), "plan": dict(ar="قوالب التدريب", en="Session templates"), "dataset": dict(ar="البيانات", en="Datasets"),
    "rule": dict(ar="القوانين", en="Rules"), "term": dict(ar="الأسماء", en="Names"), "movement": dict(ar="الحركات", en="Movements"), "indicator": dict(ar="علامات التكنيك", en="Technique signs"), "action": dict(ar="خيارات اللعب", en="Playing options"), "choice": dict(ar="قواعد الاختيار", en="Choice rules"), "zone": dict(ar="مناطق الملعب", en="Court zones"), "phase": dict(ar="مراحل الضربة", en="Shot phases"),
}
STATE = {"draft": dict(ar="مسودة", en="Draft"), "unreviewed": dict(ar="ما انراجع", en="Not reviewed"), "coach_reviewed": dict(ar="راجعه مدرب", en="Coach-reviewed"), "approved": dict(ar="معتمد", en="Approved"), "rejected": dict(ar="مرفوض", en="Rejected"), "deprecated": dict(ar="قديم وموقف", en="Deprecated")}
REL = {
    "requires": dict(ar="يحتاج قبله", en="Needs first"), "alternative": dict(ar="بديل", en="Alternative"), "affects": dict(ar="يخص ضربة", en="Affects"), "caused_by": dict(ar="سببه", en="Caused by"), "fixed_by": dict(ar="تصحيحه", en="Fixed by"), "practised_by": dict(ar="تمرينه", en="Practised by"),
    "trains": dict(ar="يدرب", en="Trains"), "measured_by": dict(ar="نقيسه بـ", en="Measured by"), "involves": dict(ar="فيه ضربة", en="Involves"), "exposes": dict(ar="يكشف غلط", en="Exposes"), "shown_in": dict(ar="فيديو", en="Shown in"), "informs": dict(ar="تخص", en="Informs"),
    "exception_to": dict(ar="استثناء من", en="Exception to"), "forbids": dict(ar="يمنع", en="Forbids"), "part_of": dict(ar="من عائلة", en="Part of"), "means": dict(ar="يعني ضربة", en="Means"), "supports": dict(ar="يخدم ضربة", en="Supports"), "spoiled_by": dict(ar="يخربه", en="Spoiled by"), "shows": dict(ar="علامة في ضربة", en="A sign in"), "reveals": dict(ar="يكشف غلط", en="Reveals"),
    "uses": dict(ar="تكنيكها", en="Technique"), "needs": dict(ar="حركتها", en="Movement"), "prefers": dict(ar="يفضل", en="Prefers"), "avoids": dict(ar="يتجنب", en="Avoids"), "based_on": dict(ar="مبني على", en="Based on"), "suggests": dict(ar="يقترح", en="Suggests"), "contradicts": dict(ar="يتعارض مع", en="Contradicts"), "covered_by": dict(ar="حركته", en="Movement"),
}
PHASE = {  # حقول الضربة بالترتيب اللي يقراه اللاعب
    "prep": dict(ar="التجهيز", en="Prepare"), "preparation": dict(ar="التجهيز", en="Prepare"), "feet": dict(ar="رجولك", en="Feet"), "body": dict(ar="جسمك", en="Body"), "grip": dict(ar="المسكة", en="Grip"), "racket": dict(ar="المضرب", en="Racket"), "contact": dict(ar="لحظة الضربة", en="Contact"),
    "follow": dict(ar="النهاية", en="Finish"), "follow_through": dict(ar="النهاية", en="Finish"), "recover": dict(ar="الرجوع", en="Recover"), "recovery": dict(ar="الرجوع", en="Recover"), "target": dict(ar="الهدف", en="Target"), "flight": dict(ar="مسار الكورة", en="Ball path"),
}
SHOWN = ("ground", "volley", "smash", "bandeja", "vibora", "overhead", "lob", "glass", "transition", "serve", "return", "movement", "position", "rules", "terms")
SEEN = ("technique", "mistake", "drill", "scenario", "action", "choice", "movement", "rule", "term", "study", "video")
MAX_FILE = 8 << 20


def admins() -> set[str]:
    return {x.strip().lower() for x in os.environ.get("PADEL_ADMIN", "").split(",") if x.strip()}


def weak_of(D: dict) -> list[str]:
    """أغلاطه المتكررة أول، وبعدها اللي ظهرت مرة."""
    out = []
    for r in D["weak"] + D["early"]:
        m = r["mistake"] or (K.mistake_for(r["shot"], r["key"]) or {}).get("id")
        if m and m not in out:
            out.append(m)
    return out


def add(app: FastAPI, lib: Store, page, person, clips_of, many_users: bool, rules: Rules) -> None:
    words = dict(CAT=CAT, KIND=KIND, STATE=STATE, REL=REL, PHASE=PHASE, STATES=STATES, state=state, label=coach.label)

    # اللاعب
    @app.get("/library")
    def library_page(q: str = "", c: str = ""):
        q = q.strip()[:200]
        if q:
            return page("library.html", **words, q=q, c="", found=lib.search(q, SEEN, 24), shown=SHOWN)
        if c:
            if c not in SHOWN:
                raise HTTPException(404, "القسم غير موجود")
            return page("library.html", **words, q="", c=c, found=None, shown=SHOWN, groups=[("term", [x for x in lib.all("term") if x["body"]["dim"] == "stroke"])] if c == "terms" else [(k, x) for k in ("technique", "movement", "mistake", "drill", "action", "scenario", "rule", "study") if (x := lib.all(k, c))])
        return page("library.html", **words, q="", c="", found=None, shown=SHOWN, groups=None)

    @app.get("/library/{iid}")
    def item_page(iid: str):
        x = lib.get(iid)
        if not x or x["kind"] in ("plan", "dataset"):
            raise HTTPException(404, "ما لقينا هالصفحة في المكتبة")
        if x["kind"] == "correction":      # التصحيح ينقرا مع غلطه
            m = lib.near(iid, "fixed_by", back=True)
            if m:
                return RedirectResponse(f"/library/{m[0]['id']}", 303)
        n = lambda r, back=False, most=12: lib.near(iid, r, back, most)
        k = x["kind"]
        near: dict = {}
        if k == "technique":
            near = dict(needs=n("requires"), other=n("alternative"), mistakes=n("affects", True), drills=n("trains", True), scenarios=n("involves", True), studies=n("informs", True), videos=n("shown_in"), signs=n("shows", True), moves=n("supports", True))
        elif k == "mistake":
            fix = n("fixed_by")
            shots = n("affects")
            near = dict(shots=shots, causes=n("caused_by"), fix=fix[0] if fix else None, drills=[d for f in fix for d in lib.near(f["id"], "practised_by")], metric=n("measured_by"), scenarios=n("exposes", True), videos=[v for s in shots[:1] for v in lib.near(s["id"], "shown_in", limit=3)])
        elif k == "drill":
            near = dict(shots=n("trains"), metric=n("measured_by"))
        elif k == "scenario":
            near = dict(shots=n("involves"), mistakes=n("exposes"))
        elif k == "study":
            near = dict(shots=n("informs"))
        elif k == "video":
            near = dict(shots=n("shown_in", True))
        elif k == "cause":
            near = dict(mistakes=n("caused_by", True))
        elif k == "metric":
            near = dict(mistakes=n("measured_by", True))
        elif k == "rule":
            near = dict(exceptions=n("exception_to", True), of=n("exception_to"))
        elif k == "term":
            near = dict(shots=n("means"), of=n("part_of"), parts=n("part_of", True, 80))
        elif k == "movement":
            near = dict(shots=n("supports"), other=n("alternative"), mistakes=n("spoiled_by"))
        elif k == "action":
            near = dict(shots=n("uses"), moves=n("needs"), good=n("prefers", True), bad=n("avoids", True), scenarios=n("suggests", True))
        elif k == "choice":
            near = dict(good=n("prefers"), bad=n("avoids"), of=n("based_on"))
        elif k == "indicator":
            near = dict(shots=n("shows"), mistakes=n("reveals"))
        elif k == "phase":
            near = dict(moves=n("covered_by"))
        return page("library_item.html", **words, x=x, near=near, K=K)

    @app.get("/players/{pid}/session")
    def session_page(pid: str, size: str = "s30", shot: str = ""):
        p = person(pid)
        tpl = {x["id"].removeprefix("gkb.p."): x for x in lib.all("plan")}
        T = [x for x in lib.all("technique")]
        if size not in tpl or shot and shot not in {x["id"] for x in T}:
            raise HTTPException(422, "راجع اختياراتك")
        weak = [] if shot else weak_of(dna.build(clips_of(pid)))
        days = tpl[size]["body"].get("days")
        one = None if days else plan.session(lib, p["profile"], weak, "gkb.p." + size, shot or None)
        many = plan.block(lib, p["profile"], weak, "gkb.p." + size, shot or None) if days else None
        return page("session.html", **words, p=p, tpl=tpl, size=size, shot=shot, T=T, weak=[m for i in weak[:2] if (m := lib.get(i))], one=one, many=many, PART=plan.PART, K=K)

    # الإدارة: صاحب النسخة الشخصية، أو البريد المكتوب في PADEL_ADMIN
    def boss(req: Request) -> str:
        if not many_users:
            return "owner"
        u = req.state.user
        if not u or u["email"].lower() not in admins():
            raise HTTPException(404, "الصفحة غير موجودة")
        return u["id"]

    busy = threading.Lock()
    memo: dict = {}

    def stats() -> dict:
        """التقرير ياخذ أقل من ثانيتين، فنحفظه لين يتغير شي."""
        with lib.db._conn() as c:
            key = tuple(c.execute("SELECT (SELECT COUNT(*) FROM kb_item),(SELECT MAX(updated_at) FROM kb_item),(SELECT COUNT(*) FROM kb_link),(SELECT MAX(checked_at) FROM kb_source),(SELECT COUNT(*) FROM kb_revision),(SELECT COUNT(*) FROM kb_import)").fetchone())
        if memo.get("key") != key:
            memo.update(key=key, r=quality.report(lib))
        return memo["r"]

    def fixes(req: Request) -> list[dict]:
        """وش يصحح المستخدم من نتائج التحليل، بالعدد بس. من حسابه هو، لأن كل استعلام عندنا مربوط بصاحبه."""
        with lib.db._conn() as c:
            return [dict(r) for r in c.execute("SELECT field, old, new, COUNT(*) n FROM correction WHERE owner_id=? GROUP BY field, old, new ORDER BY n DESC LIMIT 30", (boss(req),))]

    @app.get("/admin/kb/try")
    def admin_try(req: Request):
        """يجرب القواعد على موقف، ويشوف كل ضربة ليش انقبلت أو انرفضت."""
        boss(req)
        s = {k: v for k, v in req.query_params.items() if k in SITUATION and v in SITUATION[k]}
        return page("admin_try.html", **words, S=SITUATION, KEYS=KEYS, s=s, d=decide(rules, s) if s else None)

    @app.get("/admin/kb")
    def admin_page(req: Request, kind: str = "", category: str = "", status: str = "", evidence: str = "", q: str = "", page_n: int = 0, said: str = ""):
        boss(req)
        n = max(0, min(page_n, 1000))
        rows, total = lib.rows(kind, category, status, q.strip()[:100], evidence, 40, n * 40)
        return page("admin_kb.html", **words, R=stats(), rows=rows, total=total, n=n, f=dict(kind=kind, category=category, status=status, evidence=evidence, q=q), EVIDENCE=EVIDENCE, STATUS=STATUS, KINDS=KINDS, CATS=CATS, LICENCE=quality.LICENCE, fixes=fixes(req), said=said[:300])

    @app.get("/admin/kb/item")
    def admin_item(req: Request, id: str = "", kind: str = "mistake", old: str = ""):
        boss(req)
        x = lib.get(id, hidden=True) if id else None
        if id and not x:
            raise HTTPException(404, "العنصر غير موجود")
        if not x and kind not in KINDS:
            raise HTTPException(422, "نوع غير معروف")
        return page("admin_item.html", **words, x=x, kind=x["kind"] if x else kind, body=json.dumps(x["body"] if x else BLANK.get(kind, {}), ensure_ascii=False, indent=2), links=lib.links_of(id) if x else [], past=lib.history(id) if x else [], old=old, diff=lib.compare(id, old) if x and old else [], CATS=CATS, errors=[],
                    rels=sorted({r for a, r, _ in RELS if x and a == x["kind"]}))

    @app.post("/admin/kb/item")
    def admin_save(req: Request, id: str = Form(...), kind: str = Form(...), category: str = Form(...), level: str = Form(""), name_ar: str = Form(...), name_en: str = Form(...), body: str = Form(..., max_length=60_000), sources: str = Form("")):
        who = boss(req)
        x = dict(id=id.strip(), kind=kind, category=category, level=level or None, name=dict(ar=name_ar.strip(), en=name_en.strip()), sources=sources.split())
        try:
            x["body"] = json.loads(body)
        except ValueError:
            x["body"] = None
        if bad := lib.save(x, who):
            old = lib.get(x["id"], hidden=True)
            return page("admin_item.html", 422, **words, x=old and dict(old, name=x["name"], category=category, level=x["level"]), kind=kind if kind in KINDS else "mistake", body=body, links=[], past=[], CATS=CATS, errors=bad, rels=[], typed=x)
        return RedirectResponse(f"/admin/kb/item?id={quote(x['id'])}", 303)

    @app.post("/admin/kb/review")
    def admin_review(req: Request, id: str = Form(...), status: str = Form(...), who: str = Form("", max_length=80), note: str = Form("", max_length=500)):
        if not lib.review(id, status, boss(req), who, note):
            raise HTTPException(422, "للاعتماد اكتب اسم الشخص اللي راجعه.")
        return RedirectResponse(f"/admin/kb/item?id={quote(id)}", 303)

    @app.post("/admin/kb/rollback")
    def admin_rollback(req: Request, id: str = Form(...), revision: str = Form(...)):
        if not lib.rollback(id, revision, boss(req)):
            raise HTTPException(422, "هالنسخة غير موجودة.")
        return RedirectResponse(f"/admin/kb/item?id={quote(id)}", 303)

    @app.post("/admin/kb/link")
    def admin_link(req: Request, a: str = Form(...), rel: str = Form(...), b: str = Form(...), on: str = Form("1")):
        if not lib.link(a, rel, b.strip(), on == "1", boss(req)):
            raise HTTPException(422, "الربط غير مسموح بين هالنوعين، أو الرقم غلط.")
        return RedirectResponse(f"/admin/kb/item?id={quote(a)}", 303)

    @app.get("/admin/kb/export")
    def admin_export(req: Request, kind: str = ""):
        boss(req)
        if req.query_params.get("as") == "csv":
            return Response(lib.dump_csv(kind if kind in KINDS else ""), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="padel-library{"-" + kind if kind in KINDS else ""}.csv"'})
        return Response(json.dumps(lib.dump(), ensure_ascii=False, indent=1), media_type="application/json", headers={"Content-Disposition": 'attachment; filename="padel-library.json"'})

    @app.post("/admin/kb/import")
    async def admin_import(req: Request, file: UploadFile):
        who = boss(req)
        raw = await file.read(MAX_FILE + 1)
        if len(raw) > MAX_FILE:
            raise HTTPException(413, "الملف أكبر من 8 ميقا.")
        try:
            n = await run_in_threadpool(lib.load, raw, file.filename or "file.json", who)
        except (ValueError, KeyError, TypeError, AttributeError):
            raise HTTPException(422, "ما قدرنا نقرأ الملف. استخدم نفس شكل ملف التصدير.")
        s = t(f"دخل {n['added']} كمسودة. موجود من قبل {n['same']}. مختلف عن اللي عندنا {n['differs']} وما غيرناه. مرفوض {n['invalid']}.", f"{n['added']} added as drafts. {n['same']} already here. {n['differs']} differ from ours and were left alone. {n['invalid']} refused.")
        return RedirectResponse("/admin/kb?said=" + quote(s), 303)

    @app.post("/admin/kb/check")
    def admin_check(req: Request):
        boss(req)
        if not busy.acquire(blocking=False):
            raise HTTPException(409, "الفحص شغال.")
        try:
            n = quality.check_urls(lib, 25, 0.5)
        finally:
            busy.release()
        s = t(f"فحصنا 25 رابط: شغال {n.get('ok', 0)}، مقفل على الفحص الآلي {n.get('blocked', 0)}، خربان {n.get('broken', 0)}، ما وصلنا له {n.get('unreachable', 0)}.", f"25 links checked: {n.get('ok', 0)} fine, {n.get('blocked', 0)} closed to automatic checks, {n.get('broken', 0)} broken, {n.get('unreachable', 0)} not reached.")
        return RedirectResponse("/admin/kb?said=" + quote(s), 303)


_two = lambda: dict(en="", ar="")
BLANK = {
    "mistake": dict(phase="feet", indicator=dict(text=_two(), camera=["behind_court"], needs=["pose"], do_not_judge_when=_two()), indicators=[]), "correction": dict(fix=_two(), cue=_two(), alternative=_two()), "cause": dict(check=_two()),
    "drill": dict(players=2, duration_min=10, dosage=_two(), dosage_basis="suggested_starting_point", place="court", load=1, hurts=[], equipment=[], objective=_two(), steps=[_two()], common_mistakes=[_two()], success_criteria=_two()),
    "scenario": dict(options=[dict(id="1", recommended=True, name=_two(), why=_two(), trade_off=_two()), dict(id="2", recommended=False, name=_two(), why=_two(), trade_off=_two())]),
    "technique": dict(desc=_two(), goal=_two(), use=[_two()], avoid=[_two()], prep=_two(), feet=_two(), contact=_two(), recover=_two()), "study": dict(doi="", who="pro", sample=_two(), found=_two(), limits=_two()),
    "video": dict(url="", creator="", platform="YouTube", licence="", cls="D", use="link", watched=False),
    "rule": dict(group="play", ref="", scope="universal", seen="excerpt", text=_two(), when={}, edition="", url=""), "term": dict(dim="stroke", es="", spoken=[], **{"def": _two()}), "movement": dict(goal=_two(), trigger=_two(), start=_two(), way=_two(), seq=[_two()], timing=_two(), wrong=_two(), never=_two(), cue=_two(), app="no", motion=None),
    "action": dict(needs=dict(phase=["rally"], bounced=["once"]), risk="low", net="gives", goal=_two(), aim=_two(), after=_two()), "choice": dict(when=dict(me=["back"]), weight="normal", why=_two(), unless=_two()), "indicator": dict(see=_two(), phase="contact", method=dict(app="no", video="partly", how=_two(), limit=_two()), camera=["behind_court"]), "zone": dict(text=_two(), basis="ours", x=[0, 10], y=[10, 20]),
}
