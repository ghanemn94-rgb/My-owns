"""يبني مجلد الرابط الخاص: الإطار وشاشة الإرسال، ومعها التقارير.

python tools/link/build.py <المجلد>                                          الإطار بس
python tools/link/build.py <المجلد> --add <المباراة> --title "مقطعك 1"       يضيف تقرير ويصير الأول
"""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from padel import brand, config                       # noqa: E402
from padel.profile import INJURIES                    # noqa: E402
from padel.report.export import SHARED, export        # noqa: E402
from padel.report.render import STATIC                # noqa: E402
from padel.storage import MatchFiles                  # noqa: E402


def build(dst: Path, add: str = "", title: str = "", note: str = "") -> None:
    from jinja2 import Environment, FileSystemLoader, select_autoescape

    dst.mkdir(parents=True, exist_ok=True)
    e = Environment(loader=FileSystemLoader(str(HERE)), autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
    (dst / "index.html").write_text(e.get_template("index.html").render(brand=brand, injuries=INJURIES), encoding="utf-8")
    for n in ("link.css", "link.js"):
        shutil.copyfile(HERE / n, dst / n)
    for n in (*SHARED, "brand/film.webp"):
        a, b = STATIC / n, dst / "static" / n
        b.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(a, b, dirs_exist_ok=True) if a.is_dir() else shutil.copyfile(a, b)
    p = dst / "reports.json"
    R = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    if add:
        rid = re.sub(r"[^a-z0-9]", "", add.lower())[:12]
        export(MatchFiles(config.DEFAULT_OWNER, add), dst / "r" / rid, static="../../static", note=note)
        R = [dict(id=rid, title=title or "تقريرك")] + [r for r in R if r["id"] != rid]
    p.write_text(json.dumps(R, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("folder", type=Path)
    a.add_argument("--add", default="")
    a.add_argument("--title", default="")
    a.add_argument("--note", default="")
    x = a.parse_args()
    build(x.folder, x.add, x.title, x.note)
