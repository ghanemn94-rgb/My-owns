"""أوامر التشغيل: padel serve و padel studio و padel export و padel evaluate"""

from __future__ import annotations

import argparse
import subprocess
import warnings
from pathlib import Path


def serve(x: argparse.Namespace) -> None:
    import uvicorn

    from web.app import create_app, safe_host

    safe_host(x.host)
    print(f"التطبيق شغال على http://{x.host}:{x.port}")
    uvicorn.run(create_app(), host=x.host, port=x.port, log_level="warning")


def evaluate(x: argparse.Namespace) -> None:
    from . import config, pipeline
    from . import evaluate as E
    from .db import DB
    from .storage import MatchFiles

    db = DB()
    m = db.match(config.DEFAULT_OWNER, x.match)
    if not m or not m["setup"]:
        raise SystemExit("المباراة غير موجودة أو ما تحللت.")
    p = db.player(config.DEFAULT_OWNER, m["player_id"])["profile"]
    f, L = MatchFiles(config.DEFAULT_OWNER, x.match, db.path.parent), E.load_labels(x.labels)
    keep = f.path("analysis.json").read_bytes()
    try:
        cols = {"بدون ساعة": E.score(pipeline.analyze(f, p, m["context"], m["setup"]), L, f)}
        s = f.read_json("sensor_sync.json")
        if s:
            cols["مع الساعة"] = E.score(pipeline.analyze(f, p, m["context"], m["setup"], sensor=s), L, f)
    finally:
        f.path("analysis.json").write_bytes(keep)
    print(E.table(cols))


def export(x: argparse.Namespace) -> None:
    from . import config
    from .report.export import export as write
    from .storage import MatchFiles

    try:
        print(f"التقرير في {write(MatchFiles(config.DEFAULT_OWNER, x.match), x.folder, note=x.note)}")
    except ValueError as e:
        raise SystemExit(str(e))


def studio(a: argparse.Namespace) -> None:
    from . import studio as S

    if a.voice and not a.voice.is_file():
        raise SystemExit(f"ما لقينا الملف: {a.voice}")
    try:
        if not (a.voice and S.ready()):
            S.setup()
    except (S.StudioError, OSError, subprocess.CalledProcessError) as e:
        raise SystemExit(f"الاستوديو ما تجهز. شغل الأمر مرة ثانية ويكمل من وين وقف.\n{e}")
    if a.voice:
        try:
            S.learn(a.voice, a.text)
        except (S.StudioError, OSError) as e:
            raise SystemExit(f"صوتك ما انحفظ. {e}")
        print(f"انحفظ صوتك على جهازك بس: {S.mine()}\nتبي ترجع للصوت المصنوع؟ احذف هالملف.")
    print("جاهز. فيديو الكوتش الجاي " + ("بصوتك والوجه الحقيقي." if S.mine().exists() else "بالصوت الجديد والوجه الحقيقي."))


def main() -> None:
    a = argparse.ArgumentParser(prog="padel", description="محلل مباريات البادل")
    s = a.add_subparsers(dest="cmd", required=True)
    v = s.add_parser("serve", help="يشغل التطبيق")
    v.add_argument("--host", default="127.0.0.1")
    v.add_argument("--port", type=int, default=8000)
    v.set_defaults(fn=serve)
    e = s.add_parser("evaluate", help="يقيس الدقة على مقطع معلّم، بالساعة وبدونها")
    e.add_argument("match")
    e.add_argument("labels", type=Path)
    e.set_defaults(fn=evaluate)
    o = s.add_parser("export", help="يطلع التقرير كمجلد ينفتح بدون سيرفر")
    o.add_argument("match")
    o.add_argument("folder", type=Path)
    o.add_argument("--note", default="", help="سطر يطلع فوق التقرير")
    o.set_defaults(fn=export)
    t = s.add_parser("studio", help="يجهز صوت الكوتش ووجهه الحقيقي، مرة وحدة")
    t.add_argument("--voice", type=Path, help="تسجيل صوتك أنت (أو أحد وافق): صوت أو فيديو، 5 إلى 60 ثانية. ينحفظ على جهازك بس، والكوتش يتكلم به")
    t.add_argument("--text", default="", help="الكلام اللي في التسجيل كلمة كلمة. معه يطلع الشبه أقوى")
    t.set_defaults(fn=studio)
    x = a.parse_args()
    warnings.filterwarnings("ignore", "Mean of empty slice|All-NaN|Degrees of freedom")   # لاعب مو ظاهر في لقطات، والكود يتعامل معها
    x.fn(x)


if __name__ == "__main__":
    main()
