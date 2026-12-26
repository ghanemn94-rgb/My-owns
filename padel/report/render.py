"""التقرير كصفحة ويب، ونفس الصفحة تنطبع PDF."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from .. import brand
from ..coach.facts import GROUPS, fmt

HERE = Path(__file__).parent
STATIC = HERE.parents[1] / "web" / "static"


def clock(t: float) -> str:
    t = int(round(t))
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def range_plot(r: dict) -> Markup:
    """خط واحد من اليمين لليسار: نطاق المحترفين، أنت (نقطة)، هدفك (حلقة)."""
    v, lo, hi, g = r["value"], r["lo"], r["hi"], r["target"]
    if lo is None:
        return Markup("")
    if r["unit"] == "%":
        a, b = 0.0, max(60.0, min(100.0, 1.12 * max(v, hi)))
    else:
        a, b = min(v, lo), max(v, hi)
        pad = 0.18 * (b - a or 1)
        a, b = a - pad, b + pad
    x = lambda q: 390 - 380 * (min(max(q, a), b) - a) / (b - a)
    s = ['<svg class="rp" viewBox="0 0 400 24" aria-hidden="true">', '<path d="M10 12H390" class="ax"/>', f'<rect x="{x(hi):.1f}" y="6" width="{max(4, x(lo) - x(hi)):.1f}" height="12" class="band"/>',
         f'<path d="M{x(r["pro"]):.1f} 3V21" class="pro"/>']
    if g is not None:
        s.append(f'<circle cx="{x(g):.1f}" cy="12" r="6.5" class="goal"/>')
    s.append(f'<circle cx="{x(v):.1f}" cy="12" r="10" class="me"/></svg>')
    return Markup("".join(s))


def court_map(H: list[list[float]], top: float) -> Markup:
    """نص ملعب والشبكة فوق. كل متر دائرة، وكل ما كبرت وقفت هناك أكثر."""
    s = ['<svg class="hm" viewBox="-3 -6 206 209" role="img">']
    for i, row in enumerate(H):
        for j, v in enumerate(row):
            if v > 0.0005:
                s.append(f'<circle cx="{j * 20 + 10}" cy="{i * 20 + 10}" r="{max(1.0, 11 * (v / top) ** 0.5):.1f}" class="z{0 if i < 4 else 1 if i < 7 else 2}"/><rect x="{j * 20}" y="{i * 20}" width="20" height="20" data-tip="{100 * v:.1f}% من وقت اللعب"/>')
    s.append('<g class="cl"><rect x="0" y="0" width="200" height="200"/><path d="M0 139H200M100 0V139"/></g><path d="M-3 0H203" class="net"/></svg>')
    return Markup("".join(s))


def racket(lo: float, hi: float) -> Markup:
    """مضرب الكوتش بسبع صفوف فتحات: كل صف مستوى. الأبيض مستواك الأكيد، والفاتح الباقي من النطاق."""
    holes = "".join(f'<circle cx="{150 + (j - (n - 1) / 2) * 31:.0f}" cy="{66 + i * 33}" r="10.5"/>' for i, n in enumerate([4, 6, 7, 7, 7, 6, 4]) for j in range(n))
    y = lambda v: 66 + 6 * 33 + 16.5 - 33 * v
    return Markup(f'<svg class="racket" viewBox="0 0 300 430" role="img" aria-label="مستواك بين {lo:.1f} و{hi:.1f} من 7"><defs><clipPath id="hol">{holes}</clipPath></defs>'
                  '<path class="rf" d="M150 6C66 6 12 68 12 150c0 64 36 116 88 145 13 8 23 19 25 35h50c2-16 12-27 25-35 52-29 88-81 88-145C288 68 234 6 150 6Z"/><path class="rl" d="M150 22C78 22 28 76 28 150c0 60 36 108 84 134h76c48-26 84-74 84-134C272 76 222 22 150 22Z"/>'
                  f'<rect class="rg" x="129" y="326" width="42" height="98"/><g class="rh">{holes}</g>'
                  f'<g clip-path="url(#hol)"><rect class="r2" y="{y(hi):.1f}" width="300" height="{33 * (hi - lo):.1f}"/><rect class="r1" y="{y(lo):.1f}" width="300" height="{33 * lo:.1f}"/></g></svg>')


ROW = 30     # أكثر من كذا نقطة في سطر واحد ما تنشاف على الجوال


def flight(points: list[dict], row: int = ROW) -> list[list[dict]]:
    """مسار الكرة: كل نطة نقطة لعبتها، وعلوها عدد ضرباتها، ومكان نزولها نتيجتها. يرجع النقاط أسطر."""
    top = max((p["n"] for p in points), default=0) or 1
    P = [dict(p, i=i, h=round(26 + 74 * p["n"] / top, 1), cls="won" if p["won"] else "lost" if p["won"] is False else "unk") for i, p in enumerate(points, 1)]
    k = max(1, -(-len(P) // row))
    m = -(-len(P) // k) or 1
    return [P[a:a + m] for a in range(0, len(P), m)]


def holes(v: float | None) -> Markup:
    """قيمة من 7 على شكل سبع فتحات."""
    return Markup('<span class="holes" aria-hidden="true">' + "".join(f'<i style="--f:{100 * min(1, max(0, (v or 0) - i)):.0f}%"></i>' for i in range(7)) + "</span>")


def bar(v: float, top: float) -> Markup:
    return Markup(f'<span class="bar"><i style="width:{100 * min(1, max(0.02, v / top)):.1f}%"></i></span>')


SKILLS = {      # المهارة: كيف حسبناها، ومجموعة الضربات اللي تخصها
    "consistency": ("من أخطائك السهلة مقابل عدد ضرباتك.", None), "decision": ("من الضربات اللي كان لها حل أفضل.", None), "glass": ("من جودة ضرباتك بعد الزجاج.", "glass"),
    "net": ("من جودة الفولي.", "volley"), "overhead": ("من جودة ضرباتك فوق الراس.", "overhead"), "lob": ("من جودة اللوب.", "lob")}


def skill(r: dict, key: str) -> dict:
    how, g = SKILLS[key]
    q = (r["groups"] or {}).get(g)
    return dict(how=how, group=q, strokes=[s for s in r["text"]["strokes"] if g and s["kind"] in GROUPS[g][1]])


def many(n: int, one: str, two: str, few: str) -> str:
    """'ضربتين'، '5 ضربات'، '16 ضربة'."""
    return f"{one} وحدة" if n == 1 else two if n == 2 else f"{n} {few if 3 <= n % 100 <= 10 else one}"


def env(extra: list[Path] = ()) -> Environment:
    e = Environment(loader=FileSystemLoader([str(HERE), str(STATIC), *map(str, extra)]), autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
    e.globals.update(fmt=fmt, range_plot=range_plot, court_map=court_map, bar=bar, clock=clock, racket=racket, holes=holes, skill=skill, many=many, flight=flight, brand=brand)
    return e


def html(report: dict, pdf: bool = False, base: str = "", media: str = "", e: Environment | None = None, **ctx) -> str:
    top = max([max(map(max, h)) for h in (report["heatmap"], report["pro_heatmap"]) if h] or [1])
    ctx = dict(at=lambda t: t, clip_url=lambda c: f"{media}/clip/{c}") | ctx
    return (e or env()).get_template("report.html").render(r=report, pdf=pdf, base=base, media=media, heat_top=top, **ctx)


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
