"""التقرير كصفحة ويب، ونفس الصفحة تنطبع PDF."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from .. import brand
from ..lang import LANG, both, deep, num, t
from ..coach import level
from ..coach.facts import GROUPS, fmt

HERE = Path(__file__).parent
STATIC = HERE.parents[1] / "web" / "static"

MONTHS = "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر".split()


def day(x: str | float) -> str:
    """24 ديسمبر 2026، من وقت أو من تاريخ مكتوب 2026-12-24"""
    if LANG.get() == "en":
        return time.strftime("%-d %b %Y", time.strptime(x[:10], "%Y-%m-%d") if isinstance(x, str) else time.localtime(x))
    y, m, d = map(int, (x if isinstance(x, str) else time.strftime("%Y-%m-%d", time.localtime(x))).split("-")[:3])
    return f"{d} {MONTHS[m - 1]} {y}"


def clock(t: float) -> str:
    t = int(round(t))
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def range_plot(r: dict) -> Markup:
    """خط واحد باتجاه القراءة: نطاق المحترفين، أنت (نقطة)، هدفك (حلقة)."""
    v, lo, hi, g = r["value"], r["lo"], r["hi"], r["target"]
    if lo is None:
        return Markup("")
    if r["unit"] == "%":
        a, b = 0.0, max(60.0, min(100.0, 1.12 * max(v, hi)))
    else:
        a, b = min(v, lo), max(v, hi)
        pad = 0.18 * (b - a or 1)
        a, b = a - pad, b + pad
    far = 380 if LANG.get() == "ar" else 0       # الأكبر يسار بالعربي، ويمين بالإنجليزي
    x = lambda q: 10 + abs(far - 380 * (min(max(q, a), b) - a) / (b - a))
    s = ['<svg class="rp" viewBox="0 0 400 24" aria-hidden="true">', '<path d="M10 12H390" class="ax"/>', f'<rect x="{min(x(hi), x(lo)):.1f}" y="6" width="{max(4, abs(x(lo) - x(hi))):.1f}" height="12" class="band"/>',
         f'<path d="M{x(r["pro"]):.1f} 3V21" class="pro"/>']
    if g is not None:
        s.append(f'<circle cx="{x(g):.1f}" cy="12" r="7" class="goal"/>')
    s.append(f'<circle cx="{x(v):.1f}" cy="12" r="10" class="me"/></svg>')
    return Markup("".join(s))


def court_map(H: list[list[float]], top: float) -> Markup:
    """نص ملعب والشبكة فوق. كل متر دائرة، وكل ما كبرت وقفت هناك أكثر."""
    s = ['<svg class="hm" viewBox="-3 -6 206 209" role="img">']
    for i, row in enumerate(H):
        for j, v in enumerate(row):
            if v > 0.0005:
                s.append(f'<circle cx="{j * 20 + 10}" cy="{i * 20 + 10}" r="{max(1.0, 11 * (v / top) ** 0.5):.1f}" class="z{0 if i < 4 else 1 if i < 7 else 2}"/><rect x="{j * 20}" y="{i * 20}" width="20" height="20" data-tip="{100 * v:.1f}% {t("من وقت اللعب")}"/>')
    s.append('<g class="cl"><rect x="0" y="0" width="200" height="200"/><path d="M0 139H200M100 0V139"/></g><path d="M-3 0H203" class="net"/></svg>')
    return Markup("".join(s))


ROW = 30     # أكثر من كذا نقطة في سطر واحد ما تنشاف على الجوال


def flight(points: list[dict], row: int = ROW) -> list[list[dict]]:
    """مسار الكرة: كل نطة نقطة لعبتها، وعلوها عدد ضرباتها، ومكان نزولها نتيجتها. يرجع النقاط أسطر."""
    top = max((p["n"] for p in points), default=0) or 1
    P = [dict(p, i=i, h=round(26 + 74 * p["n"] / top, 1), cls="won" if p["won"] else "lost" if p["won"] is False else "unk") for i, p in enumerate(points, 1)]
    k = max(1, -(-len(P) // row))
    m = -(-len(P) // k) or 1
    return [P[a:a + m] for a in range(0, len(P), m)]


def bar(v: float, top: float) -> Markup:
    return Markup(f'<span class="bar"><i style="width:{100 * min(1, max(0.02, v / top)):.1f}%"></i></span>')


SKILLS = {      # المهارة: كيف حسبناها، ومجموعة الضربات اللي تخصها
    "consistency": ("نشوفها من أخطائك السهلة مقابل عدد ضرباتك.", None), "decision": ("نشوفه من الضربات اللي كان لها حل أفضل.", None), "glass": ("نشوفه من ضرباتك بعد الزجاج.", "glass"),
    "net": ("نشوفها من الفولي.", "volley"), "overhead": ("نشوفها من ضرباتك فوق الراس.", "overhead"), "lob": ("نشوفه من اللوب.", "lob")}


def skill(r: dict, key: str) -> dict:
    how, g = SKILLS[key]
    q = (r["groups"] or {}).get(g)
    return dict(how=how, group=q, strokes=[s for s in r["text"]["strokes"] if g and s["kind"] in GROUPS[g][1]])


def env(extra: list[Path] = ()) -> Environment:
    e = Environment(loader=FileSystemLoader([str(HERE), str(STATIC), *map(str, extra)]), autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
    e.globals.update(fmt=fmt, range_plot=range_plot, court_map=court_map, bar=bar, clock=clock, day=day, skill=skill, shown=level.shown, lvtext=level.text, flight=flight, brand=brand, t=t, both=both, lang=LANG.get, count=num)
    return e


def html(report: dict, pdf: bool = False, base: str = "", media: str = "", e: Environment | None = None, **ctx) -> str:
    top = max([max(map(max, h)) for h in (report["heatmap"], report["pro_heatmap"]) if h] or [1])
    ctx = dict(at=lambda t: t, clip_url=lambda c: f"{media}/clip/{c}", poster=lambda c: "") | ctx
    return (e or env()).get_template("report.html").render(r=deep(report), pdf=pdf, base=base, media=media, heat_top=top, **ctx)


def chromium() -> str | None:
    for c in (os.environ.get("PADEL_CHROMIUM"), "/opt/pw-browsers/chromium", "chromium", "google-chrome", "chromium-browser"):
        if c and (p := shutil.which(c)):
            return p
    return None


def pdf(report: dict, dst: Path) -> Path:
    exe = chromium()
    if not exe:
        raise RuntimeError("ما لقينا متصفح يطلع PDF على هذا الجهاز. افتح التقرير واطبعه من المتصفح.")
    page = html(report, pdf=True, base=STATIC.as_uri())
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "r.html"
        src.write_text(page, encoding="utf-8")
        subprocess.run([exe, "--headless", "--no-sandbox", "--disable-gpu", f"--user-data-dir={d}/u", "--allow-file-access-from-files", "--no-pdf-header-footer",
                        f"--print-to-pdf={d}/r.pdf", src.as_uri()], check=True, capture_output=True, timeout=90)
        shutil.move(f"{d}/r.pdf", dst)
    return dst
