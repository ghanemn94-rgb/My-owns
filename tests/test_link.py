"""التقرير بدون سيرفر، والرابط الخاص، والمراجعة اليدوية."""

import base64
import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from fake_claude import FakeClaude
from test_web import ctx, done  # noqa: F401

from padel.coach.schema import RallyReview
from padel.ingest import frame_at, probe
from padel.report.export import _film, export
from padel.report.render import chromium
from padel.talkvideo import Tab

ROOT = Path(__file__).parents[1]


def tool(path: str):
    s = importlib.util.spec_from_file_location(Path(path).stem, ROOT / path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def local_files(folder: Path) -> set[str]:
    h = (folder / "index.html").read_text(encoding="utf-8")
    return {u for u in re.findall(r'(?:src|srcset|href|poster|data-src|data-v|data-video)="([^"#]+)"', h) if not u.startswith(("http", "data:"))}


def chat_data(page: str) -> dict:
    return json.loads(re.search(r'id="cdata">(.*?)</script>', page, re.S)[1])


def refs_names(refs: set[str]) -> set[str]:
    return {u.split("?")[0].split("/")[-1] for u in refs}


def test_exported_report_needs_no_server(done, tmp_path):
    *_, f, _ = done
    out = tmp_path / "out"
    page = export(f, out, note="نموذج ببيانات تجريبية").read_text(encoding="utf-8")
    refs = local_files(out)
    assert refs and all(not u.startswith("/") and (out / u.split("?")[0]).is_file() for u in refs), refs
    assert "نموذج ببيانات تجريبية" in page and "clips/c01.mp4" in page
    assert "chat.js" in refs_names(refs) and 'class="askc" data-chat hidden' in page
    assert "قواعد ما تنكسر" in chat_data(page)["rules"]
    for gone in ("/share", "/report.pdf", "<form method", 'action="', f.dir.name):      # أزرار تحتاج السيرفر، ورقم المباراة
        assert gone not in page, gone


@pytest.mark.skipif(not chromium(), reason="يحتاج متصفح")
def test_report_never_slides_sideways(done, tmp_path):
    """صورة الكوتش أعرض من الجوال، ولازم الصفحة تبقى على مقاس الشاشة."""
    *_, f, _ = done
    shutil.copyfile(f.path("video.mp4"), f.path("coach.mp4"))
    page = export(f, tmp_path / "out")
    assert "coach-tall.webp" in page.read_text(encoding="utf-8")
    (tmp_path / "go.html").write_text("<script>ready=Promise.resolve()</script>")
    tab = Tab(chromium(), (tmp_path / "go.html").as_uri(), tmp_path / "home")
    try:
        for w, h, phone in ((390, 844, True), (320, 568, True), (768, 1024, True), (1280, 800, False)):
            tab.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=phone)
            tab.call("Page.navigate", url=page.as_uri())
            tab.js("new Promise(r=>{const t=setInterval(()=>{if(document.readyState=='complete'&&document.querySelector('.hero picture img')?.naturalWidth){clearInterval(t);r(1)}},50)})", wait=True)
            assert tab.js("[innerWidth,document.documentElement.scrollWidth]", wait=True) == [w, w]
    finally:
        tab.close()


def test_big_video_keeps_only_the_moments_with_buttons(done, tmp_path):
    """فيديو أكبر من حد الرابط: نلصق لحظات الأدلة، وكل زر يفتح نفس اللحظة من الملف الجديد."""
    *_, f, _ = done
    r, video = f.read_json("report.json"), f.path("video.mp4")
    limit = video.stat().st_size - 1
    f.write_json("report.json", dict(r, points=r["points"][:2]))
    m = pytest.MonkeyPatch()
    m.setattr("padel.report.export.FULL_BPS", 1000)
    try:
        page = export(f, tmp_path / "out", limit=limit).read_text(encoding="utf-8")
    finally:
        m.undo()
    p = tmp_path / "out" / "play.mp4"
    want = [s for s in r["spans"].values() if s]
    assert p.stat().st_size <= limit and 5 < probe(p).duration < probe(video).duration
    assert not list(p.parent.glob("tmp*"))
    ts = [float(t) for t in re.findall(r'data-t[01]="([\d.]+)"', page)]
    assert ts and want and max(ts) < probe(p).duration
    m.setattr("padel.report.export.FULL_BPS", 1000)
    at = _film(video, f.read_json("report.json"), tmp_path / "again.mp4", limit)
    m.undo()
    diff = lambda t, u: float(np.abs(frame_at(video, t).astype(int) - frame_at(tmp_path / "again.mp4", u)).mean())
    for t in {round((s[0] + s[1]) / 2, 1) for s in want}:
        assert diff(t, at(t)) < 0.5 * diff(t, at(t) + 1.5), t


def test_link_lists_newest_report_first(done, tmp_path, monkeypatch):
    *_, f, _ = done
    B, out = tool("tools/link/build.py"), tmp_path / "site"
    B.build(out)
    assert json.loads((out / "reports.json").read_text()) == []
    B.build(out, add=f.dir.name, title="مقطعك 1")
    (f.dir.parent / "older0001").symlink_to(f.dir)
    B.build(out, add="older0001", title="مقطعك 2")
    B.build(out, add=f.dir.name, title="مقطعك 1 بعد التعديل")      # نفس المقطع يتحدث وما يتكرر
    R = json.loads((out / "reports.json").read_text())
    assert [x["title"] for x in R] == ["مقطعك 1 بعد التعديل", "مقطعك 2"]
    for x in R:
        d = out / "r" / x["id"]
        assert all((d / u.split("?")[0]).is_file() for u in local_files(d))
    h = (out / "index.html").read_text(encoding="utf-8")
    assert "Grow padel" in h and all((out / u.split("?")[0]).is_file() for u in local_files(out))


FAKE = """window.LOG=[];window.ROWS={};window.CB={};window.claude={use:async n=>n==='assets'?{upload:async b=>(LOG.push(['upload',b.type]),{id:'a1',sizeBytes:b.size}),delete:async i=>LOG.push(['delete',i])}:n==='db'?{
collection:c=>({add:async d=>{(ROWS[c]??=[]).push(d);CB[c]?.()},onSnapshot:f=>{CB[c]=()=>f({docs:(ROWS[c]||[]).map((d,i)=>({id:'d'+i,data:()=>d}))});CB[c]()}}),
doc:p=>({delete:async()=>{const[c]=p.split('/');ROWS[c]=[];CB[c]()}})}:null}"""


@pytest.mark.skipif(not chromium(), reason="يحتاج متصفح")
def test_coach_voice_is_sent_apart_from_clips_and_can_be_deleted(tmp_path):
    tool("tools/link/build.py").build(tmp_path / "site")
    for n, sec in (("long", 14), ("short", 4)):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=red:s=64x64:r=5:d={sec}", "-c:v", "libx264", "-movflags", "+faststart", str(tmp_path / f"{n}.mp4")], check=True)
    (tmp_path / "go.html").write_text("<script>ready=Promise.resolve()</script>")
    tab = Tab(chromium(), (tmp_path / "go.html").as_uri(), tmp_path / "home")
    wait = lambda c: tab.js(f"new Promise((r,x)=>{{let n=0;const t=setInterval(()=>{{if({c}){{clearInterval(t);r(1)}}else if(++n>200){{clearInterval(t);x(Error(document.body.innerText))}}}},50)}})", wait=True)

    def send(name):
        b = base64.b64encode((tmp_path / f"{name}.mp4").read_bytes()).decode()
        tab.js(f"(()=>{{const d=new DataTransfer();d.items.add(new File([Uint8Array.from(atob('{b}'),c=>c.charCodeAt(0))],'me.mp4',{{type:'video/mp4'}}));const i=document.querySelector('#vcam');i.files=d.files;i.onchange();if(vsee.hidden||vok.hidden)throw Error('no preview');vok.click();return 1}})()", wait=True)
        wait("!vok.disabled")
        return tab.js("vmsg.textContent", wait=True)

    try:
        tab.call("Page.enable")
        tab.call("Page.addScriptToEvaluateOnNewDocument", source=FAKE)
        tab.call("Page.navigate", url=(tmp_path / "site" / "index.html").as_uri() + "#voice")
        wait("window.CB?.voice&&!voice.hidden")
        assert tab.js("[vok.hidden,document.querySelector('#vcam').getAttribute('capture')]", wait=True) == [True, "user"]
        assert "قصير" in send("short") and tab.js("LOG.length", wait=True) == 0
        assert "أرسلت" in send("long") and tab.js("[LOG,ROWS.clips||0,ROWS.voice[0].asset,vmine.hidden,document.querySelector('#mine').hidden,vsee.hidden]", wait=True) == [[["upload", "video/mp4"]], 0, "a1", False, True, True]
        tab.js("(vlist.querySelector('.x').click(),1)", wait=True)          # ضغطة وحدة ما تحذف
        assert tab.js("ROWS.voice.length", wait=True) == 1
        tab.js("(vlist.querySelector('.x').click(),1)", wait=True)
        wait("vmine.hidden")
        assert tab.js("LOG[1]", wait=True) == ["delete", "a1"]
    finally:
        tab.close()


def test_review_by_hand_refuses_to_guess(done, monkeypatch):
    """ناقص رد = ما فيه تقرير. وكل الردود موجودة = تقرير كامل بدون أي اتصال."""
    from argparse import Namespace as NS

    *_, f, _ = done
    H, hand = tool("tools/by_hand.py"), f.path("hand")
    hand.mkdir()
    f.write_json("ask.json", dict(name="تجربة", side="left", hand="right", injuries=["knee"]))
    f.path("reviews.json").unlink()
    x = NS(match=f.dir.name, no_video=True)
    with pytest.raises(SystemExit, match="ناقص"):
        H.write(x)

    A, fake = f.read_json("analysis.json"), FakeClaude()
    try:
        H.review.review_all(f, A, "", H.Hand(hand, asking=True), lambda p: None)
    except H.CoachError:
        pass
    asks = sorted(hand.glob("r[0-9]*.txt"))
    assert len(asks) == 6 and all(p.with_name(p.stem + "-1.jpg").is_file() for p in asks)
    for p in asks:
        ans = fake.ask("", [dict(type="text", text=p.read_text(encoding="utf-8"))], RallyReview)
        p.with_suffix(".json").write_text(ans.model_dump_json(), encoding="utf-8")
    with pytest.raises(SystemExit, match="report.json"):
        H.write(x)
    text = fake.ask("", [dict(type="text", text=(hand / "report.txt").read_text(encoding="utf-8"))], None)
    bad = text.model_copy(update=dict(headline="كسبت 14 نقطة"))
    (hand / "report.json").write_text(bad.model_dump_json(), encoding="utf-8")
    with pytest.raises(SystemExit, match="صلّح"):      # رقم ما حسبه الكود
        H.write(x)
    (hand / "report.json").write_text(text.model_dump_json(), encoding="utf-8")
    H.write(x)
    r = f.read_json("report.json")
    assert r["ai"] and r["text"]["headline"] == text.headline and r["clips"] and not r["notes"]
