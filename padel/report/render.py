"""التقرير كصفحة ويب، ونفس الصفحة تنطبع PDF."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from ..coach.facts import fmt

HERE = Path(__file__).parent
STATIC = HERE.parents[1] / "web" / "static"
RAMP = ["#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced", "#257de0", "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"]


def clock(t: float) -> str:
    t = int(round(t))
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def range_plot(r: dict) -> Markup:
    """خط واحد: نطاق المحترفين (رمادي)، أنت (نقطة زرقا)، هدفك (حلقة)."""
    v, lo, hi, g = r["value"], r["lo"], r["hi"], r["target"]
    if lo is None:
        return Markup("")
    if r["unit"] == "%":
        a, b = 0.0, max(60.0, min(100.0, 1.12 * max(v, hi)))
    else:
        a, b = min(v, lo), max(v, hi)
        pad = 0.18 * (b - a or 1)
        a, b = a - pad, b + pad
    x = lambda q: 8 + 284 * (min(max(q, a), b) - a) / (b - a)
    s = ['<svg class="rp" viewBox="0 0 300 26" role="img" aria-hidden="true">', '<line x1="8" x2="292" y1="13" y2="13" class="ax"/>',
         f'<rect x="{x(lo):.1f}" y="8" width="{max(4, x(hi) - x(lo)):.1f}" height="10" rx="4" class="band"/>',
         f'<line x1="{x(r["pro"]):.1f}" x2="{x(r["pro"]):.1f}" y1="6" y2="20" class="pro"/>']
    if g is not None:
        s.append(f'<circle cx="{x(g):.1f}" cy="13" r="5.5" class="goal"/>')
    s.append(f'<circle cx="{x(v):.1f}" cy="13" r="6" class="me"/></svg>')
    return Markup("".join(s))


def court_map(H: list[list[float]], top: float) -> Markup:
    """نص ملعب والشبكة فوق. اللون نسبة وقتك في كل متر مربع."""
    s = ['<svg class="hm" viewBox="-3 -6 206 212" role="img">']
    for i, row in enumerate(H):
        for j, v in enumerate(row):
            if v > 0.0005:
                c = RAMP[min(len(RAMP) - 1, int(v / top * len(RAMP)))]
                s.append(f'<rect x="{j * 20 + 0.7:.1f}" y="{i * 20 + 0.7:.1f}" width="18.6" height="18.6" rx="2" fill="{c}" data-tip="{100 * v:.1f}% من وقت اللعب"/>')
    s.append('<g class="cl"><rect x="0" y="0" width="200" height="200" rx="1"/><line x1="0" x2="200" y1="139" y2="139"/><line x1="100" x2="100" y1="0" y2="139"/></g>'
             '<line x1="-3" x2="203" y1="0" y2="0" class="net"/></svg>')
    return Markup("".join(s))


def bar(v: float, top: float) -> Markup:
    return Markup(f'<span class="bar"><i style="width:{100 * min(1, max(0.02, v / top)):.1f}%"></i></span>')


def env(extra: list[Path] = ()) -> Environment:
    e = Environment(loader=FileSystemLoader([str(HERE), str(STATIC), *map(str, extra)]), autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
    e.globals.update(fmt=fmt, range_plot=range_plot, court_map=court_map, bar=bar, clock=clock)
    return e


def html(report: dict, pdf: bool = False, base: str = "", media: str = "", e: Environment | None = None, **ctx) -> str:
    top = max([max(map(max, h)) for h in (report["heatmap"], report["pro_heatmap"]) if h] or [1])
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
